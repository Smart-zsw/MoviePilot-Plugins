"""插件页面接口中不易一眼看出的问题：按原始序号下载、换方案时的重排与重搜、方案保存的整体校验、
接口返回的数据与声明的响应模型一致。"""
import time

import pytest

from app.plugins.mediarequest import models
from app.plugins.mediarequest.rules import preset
from app.plugins.mediarequest.web import WebApi, WebError

from .conftest import ADMIN, DAD, MOM, SHOW, TG, ask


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


def test_save_schemes_is_all_or_nothing(env):
    """保存多个方案时只要有一个写错，全部不保存，原方案保持不变。"""
    service, host, clock, _ = env
    before = [s['id'] for s in service.schemes()]
    broken = preset('balanced', '写错的')
    broken['rules'][0]['conditions'][0] = {'field': 'title', 'op': 'regex', 'value': '('}
    with pytest.raises(WebError) as error:
        WebApi(service).save_schemes(service.schemes() + [preset('quality'), broken], 'test')
    assert error.value.status == 422 and '正则' in error.value.message
    assert [s['id'] for s in service.schemes()] == before


def test_every_response_matches_its_declared_model(env):
    """路由声明的响应模型不接受未声明的字段：各接口在有数据、没变化、几种资源视图下返回的数据都要与模型一一对应，
    否则 MoviePilot 按模型校验时会报错。"""
    service, host, clock, _ = env
    resources = [{'title': 'A 1080p', 'resolution': '1080p', 'seeders': 9}, {'title': 'B', 'seeders': 0}]
    web, request = _searched(env, resources)
    preview = web.preview(request['id'], preset('quality'))
    service.handle_text(TG, '#求片 沙丘')  # 陌生人申请，让求片人列表里有申请中的人
    host.medias = (None, [SHOW])
    ask(service, DAD, '某剧')
    service.handle_text(ADMIN, '#拒绝 %d' % request['id'])
    service.store.renew_bind_code(time.time())
    checks = [
        (models.OverviewData, web.overview(time.time())), (models.StatsData, web.stats(time.time())),
        (models.ResourcesData, web.resources(request['id'])), (models.ResourcesData, web.resources(request['id'], 'A')),
        (models.ResourcesData, web.resources(request['id'], dropped=True)), (models.ResourcesData, web.resources(1)),
        (models.SchemesData, web.schemes([{'name': '4K', 'media_type': '', 'category': ''}])),
        (models.Scheme, web.new_preset('quality')), (models.SettingsMeta, {'data': web.settings_meta()}),
        (models.OwnerView, web.owner('rename', '老大', '', '网页')), (models.PreviewData, preview),
    ]
    first = web.overview(time.time())['data']
    checks.append((models.OverviewData, web.overview(time.time(), first['tag'])))
    checks.append((models.StatsData, web.stats(time.time(), web.stats(time.time())['data']['tag'])))
    for scheme in web.save_schemes(service.schemes(), '网页')['data']:
        checks.append((models.Scheme, {'data': scheme}))
    for model, result in checks:
        model.model_validate(result['data'])
