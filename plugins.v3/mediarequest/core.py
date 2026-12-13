"""求片审批的纯逻辑：设置、指令解析、数据仓库、请求匹配、缺集摘要、资源展示与入库合并；不依赖 MoviePilot。"""
import re
import secrets
import threading
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass, field

from .rules import regex_problem

# 通知类型：键 → 显示名；求片人用 “#通知 开/关 显示名” 切换
NOTICE_TYPES = {
    'result': '审批结果', 'start': '开始下载', 'done': '已入库', 'sub_on': '订阅已启用',
    'sub_new': '订阅新集入库', 'sub_done': '订阅完成', 'all_in': '全库入库', 'all_sub': '新增订阅',
}
DEFAULT_NOTICES = {'result': True, 'start': True, 'done': True, 'sub_on': True, 'sub_new': True,
                   'sub_done': True, 'all_in': False, 'all_sub': False}

PENDING = 'pending'                      # 待审批
APPROVED_DOWNLOAD = 'approved_download'  # 已批准，待挑资源
DOWNLOADING = 'downloading'              # 下载中
DONE = 'done'                            # 已入库
APPROVED_SUBSCRIBE = 'approved_subscribe'  # 已批准，订阅待启用
SUBSCRIBED = 'subscribed'                # 订阅中
COMPLETED = 'completed'                  # 订阅完成
REJECTED = 'rejected'
CANCELLED = 'cancelled'
EXPIRED = 'expired'

STATUS_LABELS = {
    PENDING: '待审批', APPROVED_DOWNLOAD: '已批准·待选资源', DOWNLOADING: '下载中', DONE: '已入库',
    APPROVED_SUBSCRIBE: '已批准·订阅待启用', SUBSCRIBED: '订阅中', COMPLETED: '订阅完成',
    REJECTED: '已拒绝', CANCELLED: '已取消', EXPIRED: '已过期',
}
# 还没走完流程的请求：后来的同片请求并入这些请求，管理员可以手动结束跟踪
ACTIVE = {PENDING, APPROVED_DOWNLOAD, DOWNLOADING, APPROVED_SUBSCRIBE, SUBSCRIBED}
TODO = (PENDING, APPROVED_DOWNLOAD, APPROVED_SUBSCRIBE)   # 等管理员处理（可拒绝）
CAN_DOWNLOAD = (PENDING, APPROVED_DOWNLOAD, DOWNLOADING)  # 可以挑资源下载
CAN_SUBSCRIBE = (PENDING, APPROVED_DOWNLOAD)              # 可以建订阅
SUB_LINKABLE = TODO + (SUBSCRIBED,)                       # 可以对上订阅（建好或外部新增）的请求
SUB_OPEN = (APPROVED_SUBSCRIBE, SUBSCRIBED)               # 订阅还没结束：订阅完成或删除时据此结束请求
SUB_TRACKED = SUB_OPEN + (COMPLETED,)                     # 走订阅的请求：入库算“新集入库”
CLOSED = (REJECTED, CANCELLED, EXPIRED)                   # 已结束，不再处理任何事件
TV = '电视剧'
# 状态短名：状态面板“等你处理”等地方用
STATUS_SHORT = {**STATUS_LABELS, APPROVED_DOWNLOAD: '待挑资源', APPROVED_SUBSCRIBE: '订阅待启用'}

# 求片人记录的状态
ALLOWED = 'allowed'    # 可以求片
APPLYING = 'pending'   # 申请了求片权限，等管理员处理
BLOCKED = 'blocked'    # 被拒绝，之后的消息都不理


def is_tv(media):
    """影片是不是电视剧。"""
    return (media or {}).get('type') == TV


def is_whole_series(request):
    """请求是不是“整部剧”（电视剧且没指定季）。"""
    return is_tv(request['media']) and request.get('season') is None


def subscription_covers(request, season):
    """某个订阅（season 为它的季，电影为 None）能不能代表这条请求：某一季的订阅不能代表整部剧。"""
    return not (season is not None and is_whole_series(request))


def _season_numbers(seasons):
    """季号字典的键转成升序季号列表，不含特别篇（第 0 季）。"""
    return sorted(int(s) for s in seasons or {} if int(s) != 0)


def missing_seasons(library):
    """媒体库信息里缺的季号。"""
    return _season_numbers((library or {}).get('seasons'))


def request_seasons(request):
    """剧集的全部季号（来自求片时的媒体库信息）。"""
    return _season_numbers((request.get('library') or {}).get('all_seasons'))


def request_label(request):
    """请求的影片显示名。"""
    return media_label(request['media'], request.get('season'))


def after_subscription(was, paused):
    """请求对上一个订阅（插件自己建的或 MoviePilot 里新增的）后的新状态，以及要发给求片人的通知键。
    已在订阅中的请求保持订阅中；其余订阅暂停时为“订阅待启用”，否则为“订阅中”。"""
    status = SUBSCRIBED if was == SUBSCRIBED or not paused else APPROVED_SUBSCRIBE
    notices = ['approved_subscribe'] if was == PENDING else []  # 先搜过资源的已经收到过“已批准”
    if not paused and was != SUBSCRIBED:
        notices.append('sub_on')
    return status, notices

# 指令动词；匹配时长的优先（“拒绝用户”先于“拒绝”）
REQUESTER_VERBS = ('求片', '我的', '取消', '通知', '帮助')
APPROVER_VERBS = ('绑定审批', '待审', '下载', '选', '更多', '筛', '订阅', '拒绝用户', '拒绝', '允许')
_VERBS = sorted(REQUESTER_VERBS + APPROVER_VERBS, key=len, reverse=True)
PICK = 'pick'  # “#1” 这类纯序号：从候选影片中确认

BIND_TTL = 1800       # 管理员绑定码有效期（秒）
BIND_MISS_LIMIT = 10  # 绑定码累计猜错这么多次就作废并锁定，要管理员在页面上手动换新码
OWNER_KEY = 'owner'   # 管理员在请求与通知设置里的身份键，各渠道账号共用
SESSION_TTL = 600     # 求片人候选影片列表有效期（秒）
RESULTS_TTL = 3600    # 资源搜索结果在内存中保留的时间（秒）
QUIET_SECONDS = 120   # 同一次下载连续入库的文件，静默这么久后合并成一条通知
OWN_ACTION_SECONDS = 180  # 插件自己提交下载或建订阅时，等宿主返回最多这么久；期间对上的事件由提交处处理
ACTIVITY_LIMIT = 200      # 保留的最近动态条数
MAX_SEASON = 500          # 选季时允许的最大季号


# 设置里的整数项：名称、默认值与允许范围（默认值和范围只在这里写一份）
NUMBERS = {'daily_limit': ('每人每天求片', 5, 0, 1000), 'pending_limit': ('每人最多待审', 10, 0, 1000),
           'expire_days': ('待审过期', 7, 1, 365), 'keep_days': ('记录保留', 90, 1, 3650),
           'page_size': ('机器人每页资源', 10, 3, 30)}


def _int(value, default, low, high):
    """把表单值转成整数并限制在范围内；非法值用默认值。"""
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


@dataclass(frozen=True)
class Settings:
    """插件设置（已校验）。"""
    enabled: bool = False
    prefix: str = '#'
    stranger: str = 'apply'       # apply：陌生人可申请求片权限；ignore：忽略陌生人
    daily_limit: int = NUMBERS['daily_limit'][1]
    pending_limit: int = NUMBERS['pending_limit'][1]
    expire_days: int = NUMBERS['expire_days'][1]
    keep_days: int = NUMBERS['keep_days'][1]
    page_size: int = NUMBERS['page_size'][1]
    sync_chat: bool = True        # 管理员在一个渠道里的对话同步到其他渠道
    notices: dict = field(default_factory=lambda: dict(DEFAULT_NOTICES))

    @classmethod
    def parse(cls, config):
        """从插件配置字典解析设置。"""
        config = config or {}
        prefix = str(config.get('prefix') or '#').strip() or '#'
        if prefix.startswith('/') or not _is_symbol(prefix[0]):
            raise ValueError('指令前缀必须以标点或符号开头，且不能是 /（MoviePilot 只把这类消息交给插件）')
        notices = {key: bool(config.get('notice_%s' % key, default)) for key, default in DEFAULT_NOTICES.items()}
        return cls(
            enabled=bool(config.get('enabled')),
            prefix=prefix,
            stranger='ignore' if config.get('stranger') == 'ignore' else 'apply',
            sync_chat=bool(config.get('sync_chat', True)),
            notices=notices,
            **{key: _int(config.get(key), default, low, high) for key, (_, default, low, high) in NUMBERS.items()},
        )

    @classmethod
    def normalize(cls, config):
        """页面提交的完整配置：整数项必须是范围内的整数（否则报错），开关转成布尔值；同时按 parse 校验其他项。
        返回可以直接保存的配置。"""
        values = dict(config or {})
        for key in NUMBERS:
            values[key] = _strict_int(key, values.get(key))
        for key, value in list(values.items()):
            if key == 'enabled' or key == 'sync_chat' or key.startswith('notice_'):
                values[key] = bool(value)
        cls.parse(values)
        return values



def default_config():
    """插件的默认配置字典（字段与 Settings 一致）。"""
    base = Settings()
    config = {'enabled': base.enabled, 'prefix': base.prefix, 'stranger': base.stranger, 'sync_chat': base.sync_chat}
    config.update({key: getattr(base, key) for key in NUMBERS})
    config.update({'notice_%s' % key: value for key, value in DEFAULT_NOTICES.items()})
    return config


def _strict_int(key, value):
    """页面提交的整数项：空、非整数或超出范围都报错，不悄悄换成别的值。"""
    name, _, low, high = NUMBERS[key]
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError('“%s”要填 %d～%d 的整数' % (name, low, high))
    if number != int(number) or not low <= number <= high:
        raise ValueError('“%s”要填 %d～%d 的整数' % (name, low, high))
    return int(number)


def _is_symbol(char):
    """判断字符是否为标点或符号（与 MoviePilot 交给插件的判定一致）。"""
    return unicodedata.category(char)[0] in {'P', 'S'}


def _fullwidth(text):
    """把 ASCII 符号前缀转成全角写法，例如 # → ＃。"""
    return ''.join(chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else c for c in text)


@dataclass(frozen=True)
class Command:
    """解析后的指令：动词与参数。"""
    verb: str
    args: tuple
    rest: str  # 动词后的原文（用于片名、原因等含空格的参数）


def parse_command(text, prefix='#'):
    """解析 “#动词 参数”；不是本插件指令时返回 None。前缀同时接受全角写法。"""
    text = (text or '').strip()
    for mark in dict.fromkeys((prefix, _fullwidth(prefix))):
        if text.startswith(mark):
            body = text[len(mark):].strip()
            break
    else:
        return None
    if not body:
        return None
    number = re.fullmatch(r'(\d{1,3})', body)
    if number:
        return Command(PICK, (number.group(1),), number.group(1))
    for verb in _VERBS:
        if body.startswith(verb):
            rest = body[len(verb):].strip()
            return Command(verb, tuple(rest.split()), rest)
    return None


@dataclass(frozen=True)
class Addr:
    """一个渠道用户：渠道值、通知实例名、平台用户 ID；chat 是本条消息所在的群或会话，只用于就地回复。"""
    channel: str
    source: str
    userid: str
    chat: str = field(default=None, compare=False)

    @property
    def key(self):
        """仓库中使用的唯一键。"""
        return '%s|%s|%s' % (self.channel, self.source, self.userid)

    def to_dict(self):
        """转成可持久化的字典。"""
        return {'channel': self.channel, 'source': self.source, 'userid': self.userid}

    @classmethod
    def from_dict(cls, data):
        """从持久化字典还原。"""
        return cls(str(data.get('channel') or ''), str(data.get('source') or ''), str(data.get('userid') or ''))


@dataclass(frozen=True)
class Caller:
    """发消息的人：聊天账号、他在请求与通知设置里的身份键、是不是管理员。每条消息只解析一次。"""
    addr: Addr
    key: str
    owner: bool


def _owner_of(raw):
    """读取管理员：名字、可以在聊天里回指令的账号（每个渠道各绑一个）与他自己的通知开关。"""
    owner = raw.get('owner') or {}
    return {'name': owner.get('name') or '', 'accounts': list(owner.get('accounts') or []),
            'notices': dict(owner.get('notices') or {})}


class Store:
    """插件数据仓库：一个普通字典，复合操作在 lock 内修改后调用 commit 持久化。"""

    def __init__(self, load, save):
        """load() 返回已保存的数据或 None；save(data) 持久化整份数据。"""
        self.lock = threading.RLock()
        self._save = save
        raw = load() or {}
        self.data = {
            'owner': _owner_of(raw),
            'requesters': dict(raw.get('requesters') or {}),
            'requests': {int(k): v for k, v in (raw.get('requests') or {}).items()},
            'seq': int(raw.get('seq') or 0),
            'apply_seq': int(raw.get('apply_seq') or 0),
            'bind': dict(raw.get('bind') or {}),
            'schemes': list(raw.get('schemes') or []),
            'activity': list(raw.get('activity') or [])[-ACTIVITY_LIMIT:],
        }
        self.closed = False  # 插件停用或重载后关闭，旧实例的后台线程不能再写入
        self.rev = 0         # 数据版本：每次改动加一，页面据此判断要不要重新取
        self._batch = threading.local()

    def commit(self):
        """持久化当前数据；在 batch() 里只记下有改动，退出时统一写一次。仓库已关闭时不写（重载后由新实例负责）。"""
        self.touch()
        if self.closed:
            return
        if getattr(self._batch, 'depth', 0):
            self._batch.dirty = True
            return
        with self.lock:
            snapshot = dict(self.data)
            snapshot['requests'] = {str(k): v for k, v in self.data['requests'].items()}
            self._save(snapshot)

    @contextmanager
    def batch(self):
        """一次操作里的多次 commit 合并成退出时的一次写入（只影响当前线程）。"""
        depth = getattr(self._batch, 'depth', 0)
        self._batch.depth = depth + 1
        try:
            yield
        finally:
            self._batch.depth = depth
            if not depth and getattr(self._batch, 'dirty', False):
                self._batch.dirty = False
                self.commit()

    def touch(self):
        """数据版本加一，让页面知道要重新取；只有内存里的状态变了（例如资源搜索进度、设置）时单独调用，不写库。"""
        with self.lock:
            self.rev += 1

    # ---------- 只读快照：遍历前先拷一份，别的线程增删时不会出错 ----------
    def requests(self):
        """全部请求（列表快照）。"""
        return list(self.data['requests'].values())

    def requests_of(self, key):
        """某个身份求过的请求。"""
        return [r for r in self.requests() if key in r['requesters']]

    def requesters(self):
        """全部求片人（键与记录的快照）。"""
        return list(self.data['requesters'].items())

    def notice_keys(self):
        """可能收全库通知的身份：已允许的求片人，以及改过自己通知开关的管理员。"""
        keys = [k for k, r in self.requesters() if r['status'] == ALLOWED]
        return keys + [OWNER_KEY] if self.data['owner']['notices'] else keys

    # ---------- 请求状态 ----------
    @staticmethod
    def set_status(request, status, now):
        """只改请求状态与更新时间（调用方持有锁并随后 commit），不记处理人：入库、订阅变化、过期、撤回、
        手动结束与下载失败回退都用它。"""
        request['status'] = status
        request['updated'] = now

    def transition(self, request, status, approver, now):
        """有人处理请求（审批、下载、建订阅或 MoviePilot 里的对应操作）时改状态。离开待审批时记下首次处理时间，
        处理人只记第一个，并清掉上次失败留下的错误。"""
        if request['status'] == PENDING and status != PENDING:
            request['decided_at'] = now
        self.set_status(request, status, now)
        request['approver'] = request.get('approver') or approver
        request.pop('error', None)

    def record(self, now, kind, request, who=''):
        """记一条动态（调用方随后 commit）；request 为 None 时是与请求无关的动态。只保留最近 ACTIVITY_LIMIT 条。"""
        with self.lock:
            self.data['activity'].append({'ts': now, 'kind': kind, 'rid': request['id'] if request else None,
                                          'title': request_label(request) if request else '',
                                          'who': who})
            del self.data['activity'][:-ACTIVITY_LIMIT]

    # ---------- 管理员 ----------
    def bind_state(self, now):
        """只读：当前有效的绑定码（{code, expires}），锁定时为 {locked: True}，没有有效的码时为空字典。"""
        with self.lock:
            bind = self.data['bind']
            if bind.get('locked') or (bind.get('code') and bind.get('expires', 0) > now):
                return dict(bind)
            return {}

    def renew_bind_code(self, now):
        """生成新的管理员绑定码（也解除多次猜错后的锁定）并返回 {code, expires}。"""
        with self.lock:
            self.data['bind'] = {'code': '%06d' % secrets.randbelow(1000000), 'expires': now + BIND_TTL}
            self.commit()
            return dict(self.data['bind'])

    def consume_bind_code(self, code, now):
        """核对并作废绑定码，返回 'ok'、'wrong' 或 'locked'（这次猜错正好达到上限而锁定）。
        锁定后在管理员手动换新码之前，任何码都不对，防止被人在聊天里逐个试。调用方随后 commit。"""
        with self.lock:
            bind = self.data['bind']
            if code and bind.get('code') == code and bind.get('expires', 0) > now:
                self.data['bind'] = {}
                return 'ok'
            if bind.get('code'):
                bind['misses'] = bind.get('misses', 0) + 1
                if bind['misses'] >= BIND_MISS_LIMIT:
                    self.data['bind'] = {'locked': True}
                    return 'locked'
            return 'wrong'

    def owner_account(self, key):
        """键是管理员绑定的某个聊天账号时返回该账号记录，否则返回 None。"""
        return next((a for a in self.data['owner']['accounts'] if Addr.from_dict(a['addr']).key == key), None)

    def bind_owner(self, addr, name, now):
        """把聊天账号加入可回指令的管理员账号（已绑定的刷新时间）；name 非空时同时改管理员名字。"""
        with self.lock:
            owner = self.data['owner']
            if name:
                owner['name'] = name
            account = self.owner_account(addr.key)
            if account:
                account['bound'] = now
            else:
                account = {'addr': addr.to_dict(), 'bound': now}
                owner['accounts'].append(account)
                adopted = self._adopt(addr.key)
                if adopted:
                    account['adopted'] = adopted
            return owner

    def unbind_owner(self, key):
        """解除某个管理员账号；它绑定前作为求片人的记录和请求还给它。返回是否找到该账号。"""
        with self.lock:
            account = self.owner_account(key)
            if account is None:
                return False
            self.data['owner']['accounts'].remove(account)
            adopted = account.get('adopted') or {}
            if adopted.get('record') and key not in self.data['requesters']:
                self.data['requesters'][key] = adopted['record']
            for rid in adopted.get('rids', []):
                request = self.data['requests'].get(rid)
                if request and OWNER_KEY in request['requesters'] and key not in request['requesters']:
                    request['requesters'] = [key if k == OWNER_KEY else k for k in request['requesters']]
            return True

    def _adopt(self, key):
        """账号成为管理员账号后，把它名下的请求改记在管理员身份上，它的求片人记录（含通知开关）也并入管理员。
        返回被并入的内容（解绑时据此还原），没有可并入的返回 None。"""
        rids = []
        for request in self.requests():
            if key in request['requesters']:
                request['requesters'] = list(dict.fromkeys(OWNER_KEY if k == key else k for k in request['requesters']))
                rids.append(request['id'])
        record = self.data['requesters'].pop(key, None)
        if record and record.get('notices') and not self.data['owner']['notices']:
            self.data['owner']['notices'] = dict(record['notices'])  # 管理员还没设过通知开关时沿用他原来的
        return {'key': key, 'record': record, 'rids': rids} if record or rids else None

    def display_name(self, key):
        """求片人或管理员的显示名。"""
        if key == OWNER_KEY:
            return self.data['owner']['name'] or '管理员'
        record = self.requester(key) or {}
        return record.get('name') or record.get('code') or key.rsplit('|', 1)[-1]

    # ---------- 求片人 ----------
    def requester(self, key):
        """按键取求片人记录。"""
        return self.data['requesters'].get(key)

    def requester_by_code(self, code):
        """按申请编号（如 R3）取求片人键与记录。"""
        code = (code or '').strip().upper()
        for key, record in self.requesters():
            if record.get('code') == code:
                return key, record
        return None, None

    def add_requester(self, addr, status, now, name=''):
        """登记求片人；status 为 ALLOWED / APPLYING。返回记录。"""
        with self.lock:
            self.data['apply_seq'] += 1
            record = {'addr': addr.to_dict(), 'name': name, 'status': status, 'code': 'R%d' % self.data['apply_seq'],
                      'notices': {}, 'recent': [], 'created': now}
            self.data['requesters'][addr.key] = record
            return record

    def _own_notices(self, key):
        """某个身份自己改过的通知开关（管理员的存在管理员名下）。"""
        if key == OWNER_KEY:
            return self.data['owner']['notices']
        return (self.data['requesters'].get(key) or {}).get('notices') or {}

    def notices_of(self, key, defaults):
        """求片人或管理员的通知开关：个人设置覆盖默认值。"""
        merged = dict(defaults)
        merged.update({k: bool(v) for k, v in self._own_notices(key).items() if k in merged})
        return merged

    def set_notice(self, key, kind, value):
        """改某个身份的一个通知开关（调用方随后 commit）；没有这个求片人时返回 False。"""
        with self.lock:
            if key == OWNER_KEY:
                self.data['owner']['notices'][kind] = bool(value)
                return True
            record = self.data['requesters'].get(key)
            if record is None:
                return False
            record.setdefault('notices', {})[kind] = bool(value)
            return True

    def identify(self, addr):
        """解析发消息的人。"""
        owner = self.owner_account(addr.key) is not None
        return Caller(addr, OWNER_KEY if owner else addr.key, owner)

    # ---------- 请求 ----------
    def new_request(self, media, season, requester_key, now, status=PENDING, **extra):
        """创建请求并返回记录。"""
        with self.lock:
            self.data['seq'] += 1
            rid = self.data['seq']
            record = {'id': rid, 'media': dict(media), 'season': season, 'requesters': [requester_key],
                      'status': status, 'created': now, 'updated': now, 'approver': '', 'reason': '',
                      'hashes': [], 'sids': [], 'library': {}}
            record.update(extra)
            self.data['requests'][rid] = record
            return record

    def request(self, rid):
        """按编号取请求；编号非法时返回 None。"""
        try:
            return self.data['requests'].get(int(str(rid).lstrip('#')))
        except (TypeError, ValueError):
            return None

    def requests_with_hash(self, torrent_hash):
        """已关联到该种子的请求。"""
        return [r for r in self.requests() if torrent_hash in r.get('hashes', [])] if torrent_hash else []

    def requests_with_sid(self, sid):
        """已关联到该订阅的请求。"""
        return [r for r in self.requests() if sid in r.get('sids', [])] if sid is not None else []


def season_matches(request_season, seasons):
    """请求的季与事件涉及的季是否对得上：任一方不限定季时视为对上。"""
    return request_season is None or not seasons or request_season in seasons


def match_requests(data, media_key, seasons, statuses):
    """按影片身份和季找出处于指定状态的请求，按编号排序。"""
    if not media_key:
        return []
    found = [r for r in list(data['requests'].values())
             if r['status'] in statuses and r['media'].get('key') == media_key
             and season_matches(r.get('season'), seasons)]
    return sorted(found, key=lambda r: r['id'])


def same_request(data, media_key, season):
    """找出同一影片、同一季（季完全相同）且还没走完流程的请求，用于合并重复求片。"""
    for record in sorted(list(data['requests'].values()), key=lambda r: r['id']):
        if record['status'] in ACTIVE and record['media'].get('key') == media_key and record.get('season') == season:
            return record
    return None


def count_recent(record, now):
    """求片人最近 24 小时内的求片次数，同时清理更早的记录。"""
    recent = [t for t in record.get('recent', []) if now - t < 86400]
    record['recent'] = recent
    return len(recent)


# ---------- 资源筛选与展示 ----------

FILTER_FIELDS = ('site', 'team', 'resolution', 'source', 'effect', 'video', 'audio', 'promo', 'title', 'description')


def keyword_problem(keyword):
    """筛选关键词写成 /正则/ 且正则可能卡住时返回原因，否则返回空串。"""
    keyword = (keyword or '').strip()
    if len(keyword) > 2 and keyword.startswith('/') and keyword.endswith('/'):
        return regex_problem(keyword[1:-1])
    return ''


def filter_entries(entries, keyword):
    """按关键词筛选规则引擎排好的条目：任一常用属性包含关键词即保留；写成 /正则/ 时按正则匹配。"""
    keyword = (keyword or '').strip()
    if not keyword:
        return list(entries)
    if len(keyword) > 2 and keyword.startswith('/') and keyword.endswith('/'):
        if keyword_problem(keyword):
            return []
        try:
            pattern = re.compile(keyword[1:-1], re.IGNORECASE)
        except re.error:
            return []
        test = lambda text: bool(pattern.search(text))  # noqa: E731
    else:
        folded = keyword.casefold()
        test = lambda text: folded in text.casefold()  # noqa: E731
    return [e for e in entries if any(test(str(e['resource'].get(k) or '')) for k in FILTER_FIELDS)]


def size_text(gigabytes):
    """GB 数转成“8.2G”“650M”。"""
    gigabytes = float(gigabytes or 0)
    if gigabytes >= 1:
        return '%.1fG' % gigabytes
    return '%.0fM' % (gigabytes * 1024) if gigabytes > 0 else ''


def resource_line(index, entry):
    """一条资源的两行展示：概要（含得分）与标题。"""
    resource = entry['resource']
    parts = ['【%s】' % (resource.get('site') or '未知站点')]
    for value in (resource.get('team'), resource.get('resolution'), resource.get('effect'), resource.get('episodes'),
                  size_text(resource.get('size')), '做种 %s' % (resource.get('seeders') or 0), resource.get('promo')):
        if value:
            parts.append(str(value))
    head = '%d. %s%s' % (index, '📌' if entry.get('top') else '', ' · '.join(parts))
    if entry.get('score'):
        head += ' · %+d 分' % entry['score']
    return '%s\n    %s' % (head, resource.get('title') or '')


def number_ranges(numbers, fmt='%d'):
    """把数字压缩成区间文本，例如 1-3、5、7-8。"""
    numbers = sorted({int(n) for n in numbers})
    if not numbers:
        return ''
    ranges, start, prev = [], numbers[0], numbers[0]
    for number in numbers[1:] + [None]:
        if number is not None and number == prev + 1:
            prev = number
            continue
        ranges.append(fmt % start if start == prev else (fmt + '-' + fmt) % (start, prev))
        if number is not None:
            start = prev = number
    return '、'.join(ranges)


def library_summary(library, limit=3):
    """媒体库情况的简短摘要：已全部入库时为“已在媒体库”；缺的季不超过 limit 时逐季列出缺什么，否则只写季数与集数；
    特别篇（第0季）单独一句。"""
    if (library or {}).get('exists'):
        return '已在媒体库'
    seasons = (library or {}).get('seasons')
    if not seasons:
        return '没有'
    regular = {int(k): v for k, v in seasons.items() if int(k) != 0}
    special = seasons.get('0')
    tail = '，特别篇也没有' if special else ''
    if not regular:
        return '只缺特别篇'
    if len(regular) <= limit:
        parts = []
        for number, info in sorted(regular.items()):
            if info.get('episodes'):
                parts.append('第%d季缺 %s' % (number, number_ranges(info['episodes'], 'E%02d')))
            else:
                parts.append('第%d季全部%s' % (number, ' %d 集' % info['total'] if info.get('total') else ''))
        return '；'.join(parts) + tail
    episodes = sum(len(i['episodes']) if i.get('episodes') else (i.get('total') or 0) for i in regular.values())
    return '缺 %d 季（第%s季）%s%s' % (len(regular), number_ranges(regular), '，共 %d 集' % episodes if episodes else '',
                                    tail)


def parse_seasons(text, available):
    """解析审批人选的季：“2”“1-3”“1,3,5”“全部”“最新”。available 为可选季号；返回排好序的季号列表，解析不了时返回 []。"""
    text = (text or '').strip()
    available = sorted({int(s) for s in available if int(s) != 0})
    if not text:
        return []
    if text in ('全部', '所有', 'all'):
        return available
    if text in ('最新', 'latest'):
        return available[-1:]
    chosen = set()
    for part in re.split(r'[\s,，、]+', text.replace('第', '').replace('季', '')):
        match = re.fullmatch(r'(\d+)(?:[-~～至](\d+))?', part)
        if not match:
            return []
        low = int(match.group(1))
        high = int(match.group(2) or low)
        if max(low, high) > MAX_SEASON:  # 防止 1-99999999 这种输入生成巨大的集合
            return []
        chosen.update(range(min(low, high), max(low, high) + 1))
    return sorted(s for s in chosen if not available or s in available)


def episodes_text(season, episodes):
    """季集文本，例如 “第2季 E01-E03、E05”；电影返回空串。"""
    head = '第%s季' % season if season is not None else ''
    ranges = number_ranges((e for e in episodes or [] if isinstance(e, int) or str(e).isdigit()), 'E%02d')
    return ('%s %s' % (head, ranges)).strip()


def media_label(media, season=None):
    """影片显示名：标题 (年份) 第N季。"""
    title = media.get('title') or '未知影片'
    year = media.get('year')
    label = '%s (%s)' % (title, year) if year else title
    if season is not None:
        label += ' 第%s季' % season
    return label


# 与 MoviePilot 的 MediaInfo.detail_link 一致；键是影片身份键的来源前缀
DETAIL_LINKS = {'douban': 'https://movie.douban.com/subject/%s', 'bangumi': 'https://bgm.tv/subject/%s',
                'anilist': 'https://anilist.co/anime/%s', 'imdb': 'https://www.imdb.com/title/%s',
                'tvdb': 'https://thetvdb.com/search?query=%s'}


def media_link(media):
    """影片在来源站点的详情页。识别时 MoviePilot 给出的链接随影片存下；早先存下的影片没有，按影片身份补出同样的地址。"""
    if media.get('link'):
        return media['link']
    source, _, media_id = (media.get('key') or '').partition(':')
    if not media_id:
        return ''
    if source == 'tmdb':
        return 'https://www.themoviedb.org/%s/%s' % ('tv' if is_tv(media) else 'movie', media_id)
    return DETAIL_LINKS[source] % media_id if source in DETAIL_LINKS else ''


# ---------- 入库合并 ----------

class Batcher:
    """把同一组的连续入库事件合并：组内静默 QUIET_SECONDS 后才交出。"""

    def __init__(self):
        """初始化空的合并缓冲。"""
        self._lock = threading.Lock()
        self._groups = {}

    def add(self, key, title, season, episodes, now, exclude=()):
        """记录一次入库；同组累加集数与排除名单。"""
        with self._lock:
            group = self._groups.setdefault(key, {'title': title, 'seasons': {}, 'count': 0, 'exclude': set()})
            group['last'] = now
            group['count'] += 1
            group['exclude'].update(exclude)
            group['seasons'].setdefault(season, set()).update(int(e) for e in episodes or [])
            if title and not group['title']:
                group['title'] = title

    def due(self, now, quiet=QUIET_SECONDS):
        """取出已静默足够久的组（取出后移除）。"""
        with self._lock:
            ready = [key for key, group in self._groups.items() if now - group['last'] >= quiet]
            return [(key, self._groups.pop(key)) for key in ready]



def batch_text(group):
    """合并后的季集描述，例如 “第2季 E01-E08”；多季用分号分隔。"""
    parts = [episodes_text(season, episodes) for season, episodes in sorted(
        group['seasons'].items(), key=lambda item: (item[0] is None, item[0] or 0))]
    return '；'.join(p for p in parts if p)

