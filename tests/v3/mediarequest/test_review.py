"""审查修复中不易一眼看出的问题：设置规范化、失败后的状态与关联、订阅先完成后入库、整部剧口径、聊天序号映射、
绑定码锁定与解绑还原、通知开关只存差异、全库入库排除、事件重投、正则防卡死、停用前发出缓冲。"""
import pytest

from app.plugins.mediarequest.core import (APPROVED_DOWNLOAD, BIND_MISS_LIMIT, COMPLETED, DOWNLOADING, OWNER_KEY,
                                           PENDING, SUBSCRIBED, Settings)
from app.plugins.mediarequest.rules import RuleError, normalize_scheme, preset
from app.plugins.mediarequest.web import WebApi

from .conftest import ADMIN, DAD, MOM, SHOW, TG, ask, settle


def test_settings_normalize_rejects_values_that_would_be_silently_changed():
    """页面提交的天数填 0、留空或小数时直接报错，不能悄悄改成别的值（0 天过期曾被夹成 1 天）。"""
    base = {'enabled': True, 'daily_limit': 5, 'pending_limit': 10, 'expire_days': 7, 'keep_days': 90, 'page_size': 10}
    for key, value in (('expire_days', 0), ('keep_days', ''), ('page_size', 2.5)):
        with pytest.raises(ValueError):
            Settings.normalize(dict(base, **{key: value}))
    assert Settings.normalize(dict(base, expire_days='14'))['expire_days'] == 14


def test_failed_download_frees_the_request_for_manual_fix(env):
    """插件下载失败（宿主抛异常）后状态回退并记下原因；随后在 MoviePilot 里手动下载，照常推进并通知。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    web = WebApi(service)
    web.search(request['id'], '', '网页')

    def broken(context, username):
        raise RuntimeError('下载器连不上')
    host.download = broken
    web.download(request['id'], 0, '网页')
    assert request['status'] == APPROVED_DOWNLOAD and '下载器连不上' in web.request_view(request)['error']
    host.sent.clear()
    clock.now += 30  # 管理员马上去 MoviePilot 里手动下载
    service.on_download_added('h-manual', 'tmdb:1', set(), None)
    assert request['status'] == DOWNLOADING and request['hashes'] == ['h-manual']
    assert web.search(request['id'], '', '网页')['success']  # 占用已释放


def test_partial_multi_season_subscription_keeps_created_seasons(env):
    """多季订阅中途某季抛异常：已建好的季仍关联到请求，建订阅期间触发的订阅下载也能对上。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.library = (False, {'category': '', 'all_seasons': {'1': 10, '2': 10, '3': 10}, 'seasons': {}})
    request = ask(service, MOM, '某剧')
    calls = iter([201, None, 203])

    def subscribe(media, season, username, params=None, enable=False):
        sid = next(calls)
        if sid is None:  # 建第二季时，第一季的订阅已经开始下载；随后第二季识别失败
            service.on_download_added('h1', 'tmdb:2', {1}, 201)
            raise RuntimeError('识别失败')
        return sid, 'R', None
    host.subscribe = subscribe
    service.handle_text(ADMIN, '#订阅 %d 全部' % request['id'])
    assert request['sids'] == [201, 203] and request['status'] == SUBSCRIBED
    assert request['hashes'] == ['h1']


def test_subscription_completed_before_transfer_still_notifies(env):
    """MoviePilot 在提交下载时就判定订阅完成：之后的入库照样通知求片人。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    host.subscribe_result = (301, 'R', None)
    service.handle_text(ADMIN, '#订阅 %d' % request['id'])
    service.on_download_added('h3', 'tmdb:1', set(), 301)
    service.on_subscribe_finished(301)
    assert request['status'] == COMPLETED
    host.sent.clear()
    service.on_transfer('h3', 'tmdb:1', '沙丘', None, [])
    settle(service, clock)
    assert any('入库' in t for t in host.messages_to(MOM))


def test_whole_show_request_is_not_taken_over_by_one_season(env):
    """整部剧的待审请求：别处新建的单季订阅不能把它标成已批准或订阅中；求片时注明哪几季已在订阅。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.following = [2]
    request = ask(service, MOM, '某剧')
    assert '第2季已在订阅中' in host.messages_to(MOM)[-1]
    host.sent.clear()
    service.on_subscribe_added(88, 'tmdb:2', 3, 'R', '某剧 (2023)')
    assert request['status'] == PENDING and request['sids'] == []
    assert not any('已批准' in t for t in host.messages_to(MOM))


def test_chat_pick_follows_what_was_shown_after_web_rerank(env):
    """聊天里看到列表后网页换方案重排：#选 仍下载聊天里那个序号显示的资源。"""
    service, host, clock, _ = env
    host.resources = [({'title': 'A 1080p', 'resolution': '1080p', 'seeders': 9}, 'ctx-a'),
                      ({'title': 'B 2160p', 'resolution': '2160p', 'seeders': 1}, 'ctx-b')]
    request = ask(service, MOM)
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    first_shown = service.results[request['id']]['entries'][0]['context']
    compact = preset('compact', '省空间')
    compact['id'] = 'compact'
    service.save_schemes(service.schemes() + [compact], 'test')
    WebApi(service).apply_scheme(request['id'], 'compact', '网页')
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])
    assert host.downloads[-1][0] == first_shown


def test_bind_code_locks_until_owner_renews(env):
    """猜错到上限后绑定码锁定：页面刷新不会自动生成新码，管理员收到提醒；手动换码后才能再绑定。"""
    service, host, clock, _ = env
    store = service.store
    code = store.renew_bind_code(clock())['code']
    wrong = '%06d' % ((int(code) + 1) % 1000000)
    for _ in range(BIND_MISS_LIMIT):
        service.handle_text(TG, '#绑定审批 %s' % wrong)
    service.handle_text(TG, '#绑定审批 %s' % code)  # 锁定后连正确的码也不能用
    assert store.owner_account(TG.key) is None
    assert WebApi(service).overview(clock())['data']['bind']['locked']
    assert any('绑定码已锁定' in t for t in host.to_admin())
    assert WebApi(service).renew_bind(clock())['success']
    fresh = store.bind_state(clock())['code']
    service.handle_text(TG, '#绑定审批 %s' % fresh)
    assert store.owner_account(TG.key)


def test_unbind_gives_back_the_requester_identity(env):
    """误把求片人的账号绑成管理员后解绑：他的求片人记录和名下请求都还给他。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    service.store.bind_owner(MOM, '', clock())
    assert request['requesters'] == [OWNER_KEY]
    assert WebApi(service).owner('unbind', '', MOM.key, '网页')['success']
    assert request['requesters'] == [MOM.key] and service.store.requester(MOM.key)['name'] == '妈妈'


def test_editing_requester_keeps_following_defaults(env):
    """网页上只改备注名：没单独改过的通知开关仍跟着默认值走。"""
    service, host, clock, _ = env
    web = WebApi(service)
    view = next(p for p in web.overview(clock())['data']['requesters'] if p['key'] == MOM.key)
    web.requester(MOM.key, 'update', '老妈', view['notices'], '网页')
    service.settings = Settings.parse({'enabled': True, 'notice_start': True})
    assert service.store.notices_of(MOM.key, service.settings.notices)['start'] is True


def test_all_in_broadcast_skips_only_people_already_notified(env):
    """全库入库只跳过会收到这条请求入库通知的人；关掉了“已入库”的求片人照样收全库通知。"""
    service, host, clock, _ = env
    for addr in (MOM, DAD):
        service.store.set_notice(addr.key, 'all_in', True)
    service.store.set_notice(MOM.key, 'done', False)
    request = ask(service, MOM)
    service.on_download_added('h5', 'tmdb:1', set(), None)
    host.sent.clear()
    service.on_transfer('h5', 'tmdb:1', '沙丘', None, [])
    service.on_transfer('h5', 'tmdb:1', '沙丘', None, [])  # 持久事件重投
    settle(service, clock)
    assert len(host.messages_to(MOM)) == 1 and len(host.messages_to(DAD)) == 1
    assert request['status'] == 'done'


def test_nested_quantifier_regex_is_rejected():
    """可能卡死整个进程的“量词套量词”正则：保存方案时就拒绝。"""
    scheme = preset('balanced', '坏正则')
    scheme['rules'][0]['conditions'][0] = {'field': 'title', 'op': 'regex', 'value': r'^([\w.]+)+-FRDS$'}
    with pytest.raises(RuleError):
        normalize_scheme(scheme)


def test_flush_all_sends_pending_transfer_before_stop(env):
    """停用或重载前立即发出还在合并等待中的入库通知，不随内存缓冲一起丢掉。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    service.on_download_added('h7', 'tmdb:1', set(), None)
    service.on_transfer('h7', 'tmdb:1', '沙丘', None, [])
    service.flush_all()
    assert request['status'] == 'done'
