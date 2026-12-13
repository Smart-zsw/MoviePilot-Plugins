"""资源规则引擎中不易一眼看出的语义：动作优先级、置顶与排序键、缺失值位置。"""
from app.plugins.mediarequest.rules import normalize_scheme, rank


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


def test_order_keys_missing_values_last_both_directions():
    """同分时按排序键依次比较；缺失的数值无论升序还是降序都排在最后，完全相同时保持原顺序。"""
    items = _items({'size': 5, 'age': None}, {'size': 1, 'age': 3}, {'size': 5, 'age': 1}, {'size': None})
    asc, _ = rank(_scheme([], [{'key': 'size', 'desc': False}, {'key': 'age', 'desc': False}]), items)
    desc, _ = rank(_scheme([], [{'key': 'size', 'desc': True}, {'key': 'age', 'desc': True}]), items)
    assert [e['context'] for e in asc] == [1, 2, 0, 3]
    assert [e['context'] for e in desc] == [2, 0, 1, 3]
