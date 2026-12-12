"""资源规则引擎：按“方案”对搜索到的资源做排除、必须满足、加减分、置顶，再按排序键排序，并给出每条资源的得分来由。

方案（scheme）是纯数据，可在插件页面编辑、导入导出：
    {id, name, types: [电影/电视剧，空为全部], categories: [MoviePilot 二级分类，空为全部],
     rule_groups: [MoviePilot 优先级规则组名称，搜索时交给 MoviePilot 过滤并给出优先级],
     rules: [{id, name, enabled, match: all/any, conditions: [{field, op, value}], action, score}],
     order: [{key, desc}]}
"""
import re
import secrets
import time
from functools import lru_cache

# 资源属性：键 → (显示名, 类型)。类型 text 支持文本比较，number 支持数值比较，bool 只判断是否成立。
FIELDS = {
    'title': ('标题', 'text'), 'description': ('副标题', 'text'), 'site': ('站点', 'text'),
    'team': ('官组（制作组）', 'text'), 'resolution': ('分辨率', 'text'), 'source': ('片源', 'text'),
    'web_source': ('流媒体平台', 'text'), 'video': ('视频编码', 'text'), 'audio': ('音频编码', 'text'),
    'effect': ('特效（HDR/杜比视界等）', 'text'), 'edition': ('版本（片源+特效）', 'text'), 'promo': ('促销', 'text'),
    'labels': ('站点标签', 'text'), 'episodes': ('季集', 'text'),
    'size': ('体积（GB）', 'number'), 'episode_size': ('单集体积（GB）', 'number'), 'seeders': ('做种数', 'number'),
    'peers': ('下载数', 'number'), 'age': ('发布至今（小时）', 'number'), 'episode_count': ('集数', 'number'),
    'pri_order': ('MoviePilot 规则组优先级', 'number'),
    'free': ('免费', 'bool'), 'double_upload': ('上传加倍', 'bool'), 'hr': ('H&R', 'bool'),
    'full_season': ('整季（不是单集）', 'bool'),
}
OPS = {
    'text': {'contains': '包含', 'not_contains': '不包含', 'regex': '正则匹配', 'not_regex': '正则不匹配',
             'eq': '等于', 'ne': '不等于', 'in': '属于（逗号或换行分隔）', 'not_in': '不属于（逗号或换行分隔）',
             'empty': '为空', 'not_empty': '不为空'},
    'number': {'gt': '大于', 'gte': '大于等于', 'lt': '小于', 'lte': '小于等于', 'eq': '等于', 'between': '介于（如 2-10）'},
    'bool': {'is_true': '是', 'is_false': '否'},
}
ACTIONS = {'exclude': '排除', 'require': '必须满足（不满足即排除）', 'score': '加减分', 'top': '置顶'}
# 可排序的键：得分以外都是数值或是否类属性
ORDER_KEYS = {'score': '规则得分', **{k: v[0] for k, v in FIELDS.items() if v[1] in ('number', 'bool')}}

MAX_RULES = 200
MAX_CONDITIONS = 20


class RuleError(ValueError):
    """方案内容不合法。"""


def _words(value):
    """把“属于”类比较的值拆成小写词表（集合，判断是否属于时不用逐个比）。"""
    if isinstance(value, (list, tuple)):
        return frozenset(str(p).strip().casefold() for p in value if str(p).strip())
    return _split_words(str(value or ''))


@lru_cache(maxsize=512)
def _split_words(text):
    """按换行、逗号、顿号、分号拆分并转小写；同一个值在排序时会被每条资源反复用到，缓存起来。"""
    return frozenset(p.strip().casefold() for p in re.split(r'[\n,，、;；]+', text) if p.strip())


REGEX_MAX = 200
# “量词套量词”，例如 (a+)+、(\w+\s?)*：遇到不匹配的长标题会回溯到天荒地老，而 Python 匹配时不释放 GIL，整个 MoviePilot 都会卡住
_NESTED = re.compile(r'\((?:[^()\\]|\\.)*[+*}](?:[^()\\]|\\.)*\)\s*[+*{]')


def regex_problem(pattern):
    """用户写的正则有可能让匹配卡死时返回原因，否则返回空串。"""
    if len(pattern) > REGEX_MAX:
        return '正则太长（最多 %d 个字符）' % REGEX_MAX
    if _NESTED.search(pattern):
        return '正则里有“量词套量词”（例如 (a+)+），可能让匹配卡住，请改写'
    return ''


@lru_cache(maxsize=512)
def _regex(pattern):
    """编译正则（不区分大小写），带缓存；不合法或可能卡死时抛 RuleError。"""
    problem = regex_problem(pattern)
    if problem:
        raise RuleError('%s：%s' % (problem, pattern))
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as error:
        raise RuleError('正则表达式有误：%s（%s）' % (pattern, error))


def _number(value):
    """转成浮点数；转不了时返回 None。"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _between(value):
    """解析“a-b”为 (a, b)，任一端可省略；解析不了时抛 RuleError。"""
    return _parse_between(str(value or ''))


@lru_cache(maxsize=512)
def _parse_between(text):
    """_between 的缓存实现：同一个区间值在排序时会被每条资源反复用到。"""
    match = re.fullmatch(r'\s*(-?\d+(?:\.\d+)?)?\s*[-~～至]\s*(-?\d+(?:\.\d+)?)?\s*', text)
    if not match or (match.group(1) is None and match.group(2) is None):
        raise RuleError('“介于”的值应写成“最小-最大”，例如 2-10、-5（不超过 5）、10-（至少 10）')
    low = float(match.group(1)) if match.group(1) is not None else float('-inf')
    high = float(match.group(2)) if match.group(2) is not None else float('inf')
    return low, high


_COMPARE = {'gt': lambda a, b: a > b, 'gte': lambda a, b: a >= b, 'lt': lambda a, b: a < b,
            'lte': lambda a, b: a <= b, 'eq': lambda a, b: a == b}


def check_condition(condition, resource):
    """判断一条条件是否成立。"""
    field, op, value = condition.get('field'), condition.get('op'), condition.get('value')
    kind = FIELDS[field][1]
    actual = resource.get(field)
    if kind == 'bool':
        return bool(actual) == (op == 'is_true')
    if kind == 'number':
        number = _number(actual)
        if number is None:
            return False
        if op == 'between':
            low, high = _between(value)
            return low <= number <= high
        target = _number(value)
        if target is None:
            return False
        return _COMPARE[op](number, target)
    text = str(actual or '')
    folded = text.casefold()
    if op == 'empty':
        return not text.strip()
    if op == 'not_empty':
        return bool(text.strip())
    if op in ('regex', 'not_regex'):
        found = bool(_regex(str(value or '')).search(text))
        return found if op == 'regex' else not found
    if op in ('in', 'not_in'):
        hit = folded.strip() in _words(value)
        return hit if op == 'in' else not hit
    target = str(value or '').casefold()
    if op == 'contains':
        return target in folded
    if op == 'not_contains':
        return target not in folded
    same = folded.strip() == target.strip()
    return same if op == 'eq' else not same


def rule_matches(rule, resource):
    """规则的条件是否成立：match 为 all 时全部成立，any 时任一成立；没有条件视为成立。"""
    conditions = rule.get('conditions') or []
    if not conditions:
        return True
    results = (check_condition(c, resource) for c in conditions)
    return any(results) if rule.get('match') == 'any' else all(results)


def evaluate(scheme, resource):
    """按方案评估一条资源：返回 (是否保留, 是否置顶, 得分, 来由列表)。来由为 (规则名, 效果) 列表。"""
    score, top, reasons = 0, False, []
    for rule in scheme.get('rules') or []:
        if not rule.get('enabled', True):
            continue
        action, name = rule.get('action'), rule.get('name') or '未命名规则'
        matched = rule_matches(rule, resource)
        if action == 'exclude' and matched:
            return False, False, score, reasons + [(name, '排除')]
        if action == 'require' and not matched:
            return False, False, score, reasons + [(name, '不满足，排除')]
        if action == 'score' and matched:
            points = int(rule.get('score') or 0)
            score += points
            reasons.append((name, '%+d 分' % points))
        elif action == 'top' and matched:
            top = True
            reasons.append((name, '置顶'))
    return True, top, score, reasons


def _sort_value(key, resource, score):
    """排序键的数值：得分取规则得分，是否类取 1/0，缺失的数值排在最后。"""
    if key == 'score':
        return score
    value = resource.get(key)
    if FIELDS.get(key, ('', ''))[1] == 'bool':
        return 1 if value else 0
    number = _number(value)
    return number


def rank(scheme, items):
    """按方案筛选并排序。items 为 [(资源字典, 上下文)]；返回 (保留的 [Ranked], 被排除的 [Ranked])。"""
    kept, dropped = [], []
    for index, (resource, context) in enumerate(items):
        keep, top, score, reasons = evaluate(scheme, resource)
        entry = {'index': index, 'resource': resource, 'context': context, 'top': top, 'score': score,
                 'reasons': reasons}
        (kept if keep else dropped).append(entry)
    order = [o for o in scheme.get('order') or [] if o.get('key') in ORDER_KEYS] or [{'key': 'score', 'desc': True}]

    def sort_key(entry):
        values = [0 if entry['top'] else 1]
        for item in order:
            value = _sort_value(item['key'], entry['resource'], entry['score'])
            if value is None:  # 缺失的值无论升降序都排在后面
                values += [1, 0]
            else:
                values += [0, -value if item.get('desc', True) else value]
        values.append(entry['index'])  # 完全相同时保持搜索结果原有顺序
        return values

    kept.sort(key=sort_key)
    return kept, dropped


def pick_scheme(schemes, media_type, category):
    """按影片类型与 MoviePilot 二级分类选出适用的方案：分类匹配的优先，其次类型匹配，最后用第一个方案。"""
    best, best_level = None, -1
    for scheme in schemes:
        types, categories = scheme.get('types') or [], scheme.get('categories') or []
        if types and media_type not in types:
            continue
        if categories and category not in categories:
            continue
        level = (2 if categories else 0) + (1 if types else 0)
        if level > best_level:
            best, best_level = scheme, level
    return best or (schemes[0] if schemes else default_scheme())


# ---------- 方案校验与预设 ----------

def _new_id():
    """方案或规则的随机短 ID。"""
    return secrets.token_hex(4)


def normalize_scheme(raw):
    """校验并规范一个方案；不合法时抛 RuleError（说明哪条规则哪里有误）。"""
    if not isinstance(raw, dict):
        raise RuleError('方案格式不对')
    name = str(raw.get('name') or '').strip()
    if not name:
        raise RuleError('方案需要名称')
    rules = raw.get('rules') or []
    if len(rules) > MAX_RULES:
        raise RuleError('一个方案最多 %d 条规则' % MAX_RULES)
    scheme = {'id': str(raw.get('id') or _new_id()), 'name': name[:40],
              'types': [t for t in raw.get('types') or [] if t in ('电影', '电视剧')],
              'categories': [str(c).strip() for c in raw.get('categories') or [] if str(c).strip()],
              'rule_groups': [str(g).strip() for g in raw.get('rule_groups') or [] if str(g).strip()],
              'rules': [], 'order': []}
    for number, rule in enumerate(rules, 1):
        label = '第 %d 条规则“%s”' % (number, rule.get('name') or '未命名')
        action = rule.get('action')
        if action not in ACTIONS:
            raise RuleError('%s的动作不对' % label)
        conditions = []
        for condition in (rule.get('conditions') or [])[:MAX_CONDITIONS]:
            field, op = condition.get('field'), condition.get('op')
            if field not in FIELDS or op not in OPS[FIELDS[field][1]]:
                raise RuleError('%s有不支持的条件' % label)
            value = condition.get('value')
            value = '' if value is None else str(value)
            if op in ('regex', 'not_regex'):
                _regex(value)
            elif op == 'between':
                _between(value)
            elif FIELDS[field][1] == 'number' and _number(value) is None:
                raise RuleError('%s的“%s”需要填数字' % (label, FIELDS[field][0]))
            conditions.append({'field': field, 'op': op, 'value': value})
        try:
            score = int(rule.get('score') or 0)
        except (TypeError, ValueError):
            raise RuleError('%s的分数需要是整数' % label)
        scheme['rules'].append({'id': str(rule.get('id') or _new_id()), 'name': str(rule.get('name') or '').strip()[:60],
                                'enabled': bool(rule.get('enabled', True)),
                                'match': 'any' if rule.get('match') == 'any' else 'all',
                                'conditions': conditions, 'action': action, 'score': max(-10000, min(10000, score))})
    for item in raw.get('order') or []:
        if item.get('key') in ORDER_KEYS and item['key'] not in [o['key'] for o in scheme['order']]:
            scheme['order'].append({'key': item['key'], 'desc': bool(item.get('desc', True))})
    if not scheme['order']:
        scheme['order'] = [{'key': 'score', 'desc': True}, {'key': 'seeders', 'desc': True}]
    return scheme


def _rule(name, action, conditions, score=0, match='all'):
    """预设里的一条规则。"""
    return {'id': _new_id(), 'name': name, 'enabled': True, 'match': match, 'action': action, 'score': score,
            'conditions': [{'field': f, 'op': o, 'value': v} for f, o, v in conditions]}


def _presets():
    """内置预设：键 → (名称, 规则, 排序链)。"""
    order_quality = [{'key': 'score', 'desc': True}, {'key': 'pri_order', 'desc': True}, {'key': 'size', 'desc': True},
                     {'key': 'seeders', 'desc': True}]
    return {
        'balanced': ('均衡', [
            _rule('没人做种', 'exclude', [('seeders', 'lte', '0')]),
            _rule('免费', 'score', [('free', 'is_true', '')], 10),
            _rule('4K', 'score', [('resolution', 'regex', r'2160|4k|uhd')], 6),
            _rule('1080p', 'score', [('resolution', 'regex', '1080')], 4),
            _rule('有 H&R', 'score', [('hr', 'is_true', '')], -5),
        ], [{'key': 'score', 'desc': True}, {'key': 'pri_order', 'desc': True}, {'key': 'seeders', 'desc': True}]),
        'quality': ('画质优先', [
            _rule('没人做种', 'exclude', [('seeders', 'lte', '0')]),
            _rule('原盘或 Remux', 'score', [('source', 'regex', r'remux|blu-?ray'), ('title', 'regex', r'remux|blu-?ray')],
                  20, match='any'),
            _rule('4K', 'score', [('resolution', 'regex', r'2160|4k|uhd')], 15),
            _rule('杜比视界或 HDR', 'score', [('effect', 'regex', r'dv|dolby ?vision|hdr')], 8),
            _rule('无损音轨', 'score', [('audio', 'regex', r'truehd|atmos|dts-?hd|dts-?x|flac|lpcm')], 5),
        ], order_quality),
        'compact': ('省空间', [
            _rule('没人做种', 'exclude', [('seeders', 'lte', '0')]),
            _rule('1080p', 'score', [('resolution', 'regex', '1080')], 10),
            _rule('4K 体积大', 'score', [('resolution', 'regex', r'2160|4k|uhd')], -10),
            _rule('H.265 更省空间', 'score', [('video', 'regex', r'265|hevc')], 5),
            _rule('单集超过 3GB', 'score', [('episode_size', 'gt', '3')], -5),
        ], [{'key': 'score', 'desc': True}, {'key': 'size', 'desc': False}, {'key': 'seeders', 'desc': True}]),
        'teams': ('指定官组（示例）', [
            _rule('没人做种', 'exclude', [('seeders', 'lte', '0')]),
            _rule('首选官组', 'top', [('team', 'in', 'CMCT, FRDS')]),
            _rule('次选官组', 'score', [('team', 'in', 'CHD, HDS, WiKi')], 20),
            _rule('排除合集与 DIY', 'exclude', [('title', 'regex', r'\bDIY\b|合集')]),
        ], order_quality),
    }


PRESETS = {key: label for key, (label, _, _) in _presets().items()}


def preset(key, name=None):
    """内置预设方案（每次新建，可以直接修改）。"""
    label, rules, order = _presets()[key]
    return {'id': _new_id(), 'name': name or label, 'types': [], 'categories': [], 'rule_groups': [],
            'rules': rules, 'order': order}


def default_scheme():
    """首次使用时的默认方案：均衡预设。"""
    return preset('balanced', '默认')


# ---------- 资源属性 ----------

def resource_features(torrent, meta, is_tv):
    """从 MoviePilot 的种子信息与识别元数据提取规则可用的属性（纯属性读取，便于测试替身）。"""
    get = getattr
    size = float(get(torrent, 'size', 0) or 0)
    episodes = list(get(meta, 'episode_list', None) or []) if is_tv else []
    gigabytes = size / 1024 ** 3
    down, up = get(torrent, 'downloadvolumefactor', None), get(torrent, 'uploadvolumefactor', None)
    promo = get(torrent, 'volume_factor', '') or ''
    age = None
    pubdate = get(torrent, 'pubdate', None)
    if pubdate:
        try:
            age = max(0.0, (time.time() - time.mktime(time.strptime(pubdate, '%Y-%m-%d %H:%M:%S'))) / 3600)
        except (TypeError, ValueError):
            age = None
    effect = get(meta, 'resource_effect', None) or ''
    source = get(meta, 'resource_type', None) or ''
    return {
        'title': get(torrent, 'title', '') or '', 'description': get(torrent, 'description', '') or '',
        'site': get(torrent, 'site_name', '') or '', 'team': get(meta, 'resource_team', '') or '',
        'resolution': get(meta, 'resource_pix', '') or '', 'source': source,
        'web_source': get(meta, 'web_source', '') or '', 'video': get(meta, 'video_encode', '') or '',
        'audio': get(meta, 'audio_encode', '') or '', 'effect': effect, 'edition': ' '.join(p for p in (source, effect) if p),
        'promo': '' if promo in ('普通', '未知') else promo, 'labels': ' '.join(get(torrent, 'labels', None) or []),
        'episodes': (get(meta, 'season_episode', '') or '') if is_tv else '',
        'size': round(gigabytes, 2), 'episode_size': round(gigabytes / max(1, len(episodes)), 2),
        'seeders': int(get(torrent, 'seeders', 0) or 0), 'peers': int(get(torrent, 'peers', 0) or 0),
        'age': round(age, 1) if age is not None else None, 'episode_count': len(episodes),
        'pri_order': int(get(torrent, 'pri_order', 0) or 0),
        'free': down == 0, 'double_upload': (up or 0) >= 2, 'hr': bool(get(torrent, 'hit_and_run', False)),
        'full_season': is_tv and not episodes,
        'pubdate': pubdate or '',
        # 以下只用于页面展示（与 MoviePilot 搜索结果页一致），规则不判断
        'site_id': get(torrent, 'site', None), 'page_url': get(torrent, 'page_url', '') or '',
        'down': down, 'up': up, 'freedate': get(torrent, 'freedate_diff', '') or '',
        'label_list': [str(x) for x in (get(torrent, 'labels', None) or [])],
    }
