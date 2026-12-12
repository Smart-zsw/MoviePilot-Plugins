"""资源规则引擎中不易一眼看出的语义：动作优先级、置顶与排序键、缺失值位置、方案选择、旧设置迁移与校验。"""
import pytest

from app.plugins.mediarequest.core import filter_entries
from app.plugins.mediarequest.rules import (RuleError, normalize_scheme, pick_scheme, preset, rank,
                                            resource_features)


def _scheme(rules, order=None):
    """组一个只含给定规则的方案。"""
    return normalize_scheme({'name': '测试', 'rules': rules, 'order': order or [{'key': 'score', 'desc': True}]})


def _rule(action, conditions, score=0, match='all', enabled=True):
    """一条规则。"""
    return {'name': action, 'action': action, 'score': score, 'match': match, 'enabled': enabled,
            'conditions': [{'field': f, 'op': o, 'value': v} for f, o, v in conditions]}


def _items(*resources):
    """把资源字典包成 (资源, 上下文) 列表，上下文用序号便于断言。"""
    return [(r, i) for i, r in enumerate(resources)]


def test_actions_exclude_require_top_and_score():
    """排除与“必须满足”都会去掉资源；置顶的资源排在所有未置顶的前面，即使分数更低。"""
    scheme = _scheme([
        _rule('require', [('resolution', 'regex', r'1080|2160')]),
        _rule('exclude', [('title', 'regex', r'\bDIY\b')]),
        _rule('top', [('team', 'in', 'CMCT, FRDS')]),
        _rule('score', [('free', 'is_true', '')], 50),
    ])
    kept, dropped = rank(scheme, _items(
        {'title': 'a', 'resolution': '1080p', 'team': 'X', 'free': True},
        {'title': 'b', 'resolution': '2160p', 'team': 'cmct', 'free': False},
        {'title': 'c DIY', 'resolution': '2160p', 'team': 'CMCT', 'free': True},
        {'title': 'd', 'resolution': '720p', 'team': 'FRDS', 'free': True},
    ))
    assert [e['context'] for e in kept] == [1, 0]
    assert sorted(e['context'] for e in dropped) == [2, 3]


def test_any_match_and_disabled_rule():
    """match=any 时任一条件成立即生效；停用的规则不参与。"""
    scheme = _scheme([
        _rule('score', [('source', 'regex', 'remux'), ('title', 'regex', 'remux')], 10, match='any'),
        _rule('exclude', [('seeders', 'lte', '0')], enabled=False),
    ])
    kept, dropped = rank(scheme, _items({'title': 'X.REMUX', 'source': '', 'seeders': 0},
                                        {'title': 'y', 'source': 'BluRay', 'seeders': 9}))
    assert [(e['context'], e['score']) for e in kept] == [(0, 10), (1, 0)] and not dropped


def test_order_keys_missing_values_last_both_directions():
    """同分时按排序键依次比较；缺失的数值无论升序还是降序都排在最后，完全相同时保持原顺序。"""
    items = _items({'size': 5, 'age': None}, {'size': 1, 'age': 3}, {'size': 5, 'age': 1}, {'size': None})
    asc, _ = rank(_scheme([], [{'key': 'size', 'desc': False}, {'key': 'age', 'desc': False}]), items)
    desc, _ = rank(_scheme([], [{'key': 'size', 'desc': True}, {'key': 'age', 'desc': True}]), items)
    assert [e['context'] for e in asc] == [1, 2, 0, 3]
    assert [e['context'] for e in desc] == [2, 0, 1, 3]


def test_pick_scheme_prefers_category_then_type():
    """分类匹配的方案优先于只按类型匹配的，都不匹配时用第一个。"""
    general = dict(preset('balanced', '通用'))
    tv = dict(preset('compact', '剧集'), types=['电视剧'])
    anime = dict(preset('quality', '动漫'), types=['电视剧'], categories=['日番'])
    schemes = [general, tv, anime]
    assert pick_scheme(schemes, '电视剧', '日番')['name'] == '动漫'
    assert pick_scheme(schemes, '电视剧', '国产剧')['name'] == '剧集'
    assert pick_scheme(schemes, '电影', '')['name'] == '通用'


@pytest.mark.parametrize('condition, message', [
    (('title', 'regex', '(unclosed'), '正则'),
    (('size', 'between', 'abc'), '介于'),
    (('seeders', 'gt', '很多'), '数字'),
    (('title', 'gt', '1'), '不支持'),
])
def test_invalid_rules_rejected_when_saving(condition, message):
    """保存方案时就拒绝写错的正则、区间、数字和不匹配的比较方式，不会到搜索时才出错。"""
    with pytest.raises(RuleError, match=message):
        _scheme([_rule('score', [condition], 1)])


def test_features_from_torrent():
    """从种子与识别信息提取属性：免费、上传加倍、单集体积、整季判断。"""
    class Obj:
        def __init__(self, **kw):
            self.__dict__.update(kw)
    torrent = Obj(title='t', size=10 * 1024 ** 3, seeders=3, downloadvolumefactor=0, uploadvolumefactor=2,
                  volume_factor='2X免费', pubdate=None, hit_and_run=False, labels=['官方'])
    meta = Obj(resource_pix='2160p', episode_list=[1, 2, 3, 4], season_episode='S01 E01-E04', resource_effect='DV',
               resource_type='WEB-DL')
    features = resource_features(torrent, meta, True)
    assert features['free'] and features['double_upload'] and features['episode_size'] == 2.5
    assert not features['full_season'] and features['edition'] == 'WEB-DL DV' and features['labels'] == '官方'
    assert resource_features(torrent, Obj(episode_list=[]), True)['full_season']


def test_filter_entries_regex():
    """筛选写成 /正则/ 时按正则匹配，写错的正则返回空而不是报错。"""
    entries = [{'resource': {'title': 'A 2160p'}}, {'resource': {'title': 'B 1080p', 'team': 'FRDS'}}]
    assert filter_entries(entries, '/2160|frds/') == entries
    assert filter_entries(entries, '/(/') == []
    assert filter_entries(entries, 'frds') == entries[1:]
