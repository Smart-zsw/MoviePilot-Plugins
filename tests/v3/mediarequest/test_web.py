"""插件页面接口中不易一眼看出的问题：按原始序号下载、换方案时的重排与重搜、网页订阅的季校验、方案保存的整体校验。"""
from app.plugins.mediarequest.rules import preset
from app.plugins.mediarequest.web import WebApi

from .conftest import DAD, MOM, SHOW, ask


def _searched(env, resources):
    """求片并在网页上搜索，返回 (web, request)。"""
    service, host, clock, _ = env
    host.resources = [(r, 'ctx-%d' % i) for i, r in enumerate(resources)]
    request = ask(service, MOM)
    web = WebApi(service)
    assert web.search(request['id'], '', '网页·admin')['success']
    return web, request


def test_download_uses_original_index_after_filter_and_rerank(env):
    """页面按原始序号下载：筛选、换方案重排之后仍下载到页面上点的那一条。"""
    service, host, clock, _ = env
    web, request = _searched(env, [{'title': 'A 1080p', 'resolution': '1080p', 'seeders': 9},
                                   {'title': 'B 2160p', 'resolution': '2160p', 'seeders': 1}])
    compact = preset('compact', '省空间')
    compact['id'] = 'compact'
    assert service.save_schemes(service.schemes() + [compact], 'test')[0]
    assert web.apply_scheme(request['id'], 'compact', '网页')['success']
    indexes = set(web.resources(request['id'], '2160')['data']['indexes'])  # 筛选只回序号，页面在已有列表里筛
    shown = [e for e in web.resources(request['id'])['data']['entries'] if e['index'] in indexes]
    assert [e['resource']['title'] for e in shown] == ['B 2160p']
    assert web.download(request['id'], shown[0]['index'], '网页·admin')['success']
    assert host.downloads[-1][0] == 'ctx-1'


def test_scheme_with_other_rule_groups_needs_new_search(env):
    """方案用了别的 MoviePilot 规则组时不能只重排（规则组在搜索时生效），要按新方案重新搜索。"""
    service, host, clock, _ = env
    web, request = _searched(env, [{'title': 'A', 'seeders': 1}])
    other = preset('balanced', '带规则组')
    other.update(id='grouped', rule_groups=['4K 优先'])
    service.save_schemes(service.schemes() + [other], 'test')
    assert web.apply_scheme(request['id'], 'grouped', '网页')['success']
    result = service.results[request['id']]
    assert result['scheme_id'] == 'grouped' and result['rule_groups'] == ['4K 优先']


def test_web_subscribe_validates_seasons(env):
    """整部剧在网页上订阅：没选季或选了不存在的季都不建订阅；电影不需要选季。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.library = (False, {'category': '', 'all_seasons': {'1': 10, '2': 10}, 'seasons': {}})
    request = ask(service, MOM, '某剧')
    web = WebApi(service)
    assert not web.subscribe(request['id'], [], {}, True, '网页')['success']
    assert not web.subscribe(request['id'], [7], {}, True, '网页')['success']
    assert web.subscribe(request['id'], [2, 7], {'sites': ['3', 'x'], 'quality': ' WEB-DL '}, True, '网页')['success']
    assert host.subscribed == [2]


def test_save_schemes_is_all_or_nothing(env):
    """保存多个方案时只要有一个写错，全部不保存，原方案保持不变。"""
    service, host, clock, _ = env
    before = [s['id'] for s in service.schemes()]
    broken = preset('balanced', '写错的')
    broken['rules'][0]['conditions'][0] = {'field': 'title', 'op': 'regex', 'value': '('}
    result = WebApi(service).save_schemes(service.schemes() + [preset('quality'), broken], 'test')
    assert not result['success'] and '正则' in result['message']
    assert [s['id'] for s in service.schemes()] == before


def test_reject_from_web_reaches_requester(env):
    """网页上拒绝也会把原因通知求片人。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    host.sent.clear()
    assert WebApi(service).reject(request['id'], '没资源', '网页·admin')['success']
    assert any('没资源' in t for t in host.messages_to(MOM))


def test_stats_track_decision_time_and_activity(env):
    """状态面板：首次处理时间只记一次（之后再搜不覆盖），审批人直接下载也算处理；动态按时间倒序。"""
    service, host, clock, _ = env
    web = WebApi(service)
    first = ask(service, MOM)
    clock.now += 600
    web.search(first['id'], '', '网页·admin')
    clock.now += 600
    web.search(first['id'], '', '网页·admin')  # 再搜一次不改首次处理时间
    host.medias = (None, [SHOW])
    second = ask(service, DAD, '某剧')
    clock.now += 1800
    service.on_download_added('h9', 'tmdb:2', set(), None)  # 审批人绕开插件直接下载
    data = web.stats(clock.now)['data']
    counts = {s['key']: s['count'] for s in data['stages']}
    assert counts['approved'] == 1 and counts['progress'] == 1
    assert data['window']['decide_minutes'] == 20  # (10 + 30) / 2
    assert [a['kind'] for a in data['activity']][:2] == ['linked_download', 'request']
    assert first['decided_at'] - first['created'] == 600 and second['decided_at'] - second['created'] == 1800
