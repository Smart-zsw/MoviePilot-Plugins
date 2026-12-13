"""边界情况中不易一眼看出的问题：清理范围、整部剧与单季订阅、并发占用、结束后的事件、多季订阅的结局、
单季请求对上整部剧的订阅、搜索超时后重搜、停用时排队任务的收尾、入库后媒体库情况的更新。"""
import importlib
import sys
import threading
import time
import types
from unittest import mock

from app.plugins.mediarequest.core import (APPROVED_DOWNLOAD, APPROVED_SUBSCRIBE, CANCELLED, COMPLETED, DONE,
                                           DOWNLOADING, PENDING, SUBSCRIBED, Settings)
from app.plugins.mediarequest.service import SEARCH_TIMEOUT
from app.plugins.mediarequest.web import WebApi

from .conftest import ADMIN, DAD, MOM, SHOW, ask, settle


def test_cleanup_never_removes_unfinished_requests(env):
    """保留天数比过期天数短、或订阅一直没启用时，还没走完的请求也不能被清理掉。"""
    service, host, clock, _ = env
    service.settings = Settings.parse({'enabled': True, 'expire_days': 30, 'keep_days': 7})
    waiting = ask(service, MOM)
    host.medias = (2, [SHOW])
    paused = ask(service, MOM, '某剧 第2季')
    service.handle_text(ADMIN, '#订阅 %d' % paused['id'])
    clock.now += 10 * 86400
    service.tick()
    assert waiting['id'] in service.store.data['requests'] and paused['id'] in service.store.data['requests']
    assert paused['status'] == APPROVED_SUBSCRIBE


def test_whole_show_request_is_not_swallowed_by_one_season_subscription(env):
    """只订了某一季时求整部剧，照常交给管理员；求的那一季的订阅还暂停着时，记为订阅待启用。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.existing_sid = 77
    whole = ask(service, MOM, '某剧')
    assert whole['status'] == PENDING and whole['sids'] == []
    host.medias = (4, [SHOW])
    host.existing_state = 'S'
    season = ask(service, MOM, '某剧 第4季')
    assert season['status'] == APPROVED_SUBSCRIBE and season['sids'] == [77]
    service.on_subscribe_modified(77, 'S', 'R')
    assert season['status'] == SUBSCRIBED


def test_search_during_subscribe_leaves_request_untouched(env):
    """聊天里正在建订阅时网页上点挑资源：不改状态、不给求片人发“已批准，正在挑资源”。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    web = WebApi(service)
    seen = []

    def subscribe(media, season, username, params=None, enable=False):
        seen.append(web.search(request['id'], '', '网页')['success'])
        seen.append(request['status'])
        return 101, 'R', None
    host.subscribe = subscribe
    host.sent.clear()
    service.handle_text(ADMIN, '#订阅 %d' % request['id'])
    assert seen == [False, PENDING] and request['status'] == SUBSCRIBED
    assert len([t for t in host.messages_to(MOM) if '已批准' in t]) == 1


def test_closed_request_gets_no_transfer_notice(env):
    """网页上结束跟踪后，之前那个种子入库也不再通知求片人。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])
    service.close('网页', request)
    host.sent.clear()
    service.on_transfer('hash-a', 'tmdb:1', '沙丘', None, [])
    settle(service, clock)
    assert host.messages_to(MOM) == [] and request['status'] == CANCELLED


def test_multi_season_subscription_completes_if_any_season_completes(env):
    """整部剧多季订阅：一季完成、另一季被删，请求算完成，不算取消。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.library = (False, {'category': '', 'all_seasons': {'1': 10, '2': 10}, 'seasons': {}})
    request = ask(service, MOM, '某剧')
    sids = iter([201, 202])
    host.subscribe = lambda media, season, username, params=None, enable=False: (next(sids), 'R', None)
    service.handle_text(ADMIN, '#订阅 %d 1-2' % request['id'])
    service.on_subscribe_finished(201)
    service.on_subscribe_finished(202, deleted=True)
    assert request['status'] == COMPLETED


def test_subscription_also_links_a_separate_single_season_request(env):
    """插件给整部剧的请求建了第2季订阅：单独求第2季、还在待审批的请求也要对上这个订阅，不能一直等到过期。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.library = (False, {'category': '', 'all_seasons': {'1': 10, '2': 10}, 'seasons': {}})
    whole = ask(service, MOM, '某剧')
    host.medias = (2, [SHOW])
    single = ask(service, DAD, '某剧 第2季')
    host.subscribe_result = (101, 'R', None)
    service.handle_text(ADMIN, '#订阅 %d 2' % whole['id'])
    service.on_subscribe_added(101, 'tmdb:2', 2, 'R', '某剧 (2023)')
    assert whole['status'] == SUBSCRIBED and single['status'] == SUBSCRIBED and single['sids'] == [101]


def test_timed_out_search_can_be_retried_and_late_result_is_dropped(env):
    """宿主搜索卡住超时后可以重新搜索；卡住的那次迟到返回时不能覆盖新的结果。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    stuck = []
    host.spawn = lambda work, lane='task', on_drop=None: stuck.append(work) if lane == 'task' else work()  # 搜索一直不返回
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    clock.now += SEARCH_TIMEOUT + 1
    service.tick()
    assert service.results[request['id']]['state'] == 'error'
    del host.spawn
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    fresh = service.results[request['id']]
    assert fresh['state'] == 'done'
    stuck[0]()
    assert service.results[request['id']] is fresh


def test_stop_returns_requests_of_queued_downloads(env):
    """管理员点了下载、任务还在排队时插件停用：下载不再提交，请求退回待选资源并存盘，占用释放（之后能重新选），
    并告诉管理员这次没做。"""
    service, host, clock, saved = env
    request = ask(service, MOM)
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    host.hold = True
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])
    assert request['status'] == DOWNLOADING
    host.shutdown()
    assert host.downloads == [] and request['status'] == APPROVED_DOWNLOAD
    assert saved['data']['requests'][str(request['id'])]['status'] == APPROVED_DOWNLOAD
    assert any('没有执行' in m for m in host.messages_to(ADMIN))
    host.hold = False
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])
    assert request['status'] == DOWNLOADING and request['hashes'] == ['hash-a']


def test_resume_releases_downloads_that_never_got_a_torrent(env):
    """提交下载时 MoviePilot 重启，请求停在“下载中”却没有种子：再启动时退回待选资源；有种子的不动。"""
    service, host, clock, _ = env
    stuck = ask(service, MOM)
    host.medias = (None, [SHOW])
    fine = ask(service, DAD, '某剧')
    for request in (stuck, fine):
        service.store.set_status(request, DOWNLOADING, clock())
    fine['hashes'].append('hash-b')
    service.resume()
    assert stuck['status'] == APPROVED_DOWNLOAD and fine['status'] == DOWNLOADING


def test_arrival_refreshes_library_state(env):
    """请求上的媒体库情况是求片时查的：入库后要重新查，页面上不能还写着“没有”。早先版本记下的请求启动时补查一次。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])
    web = WebApi(service)
    assert web.request_view(request)['library'] == '没有'
    host.library = (True, {'exists': True, 'category': '', 'seasons': {}})
    service.on_transfer('hash-a', 'tmdb:1', '沙丘', None, [])
    settle(service, clock)
    assert request['status'] == DONE and web.request_view(request)['library'] == '已在媒体库'
    request['library'] = {'category': '', 'seasons': {}}  # 早先版本记下的媒体库情况
    service.resume()
    assert request['library']['exists'] is True


def _real_host(monkeypatch):
    """按生产代码加载 host.py：它引用的 MoviePilot 模块换成什么属性都有的替身。"""
    class Anything(types.ModuleType):
        def __getattr__(self, name):
            return mock.MagicMock(name=name)
    for name in ('app.chain', 'app.chain.download', 'app.chain.media', 'app.chain.search', 'app.chain.subscribe',
                 'app.schemas', 'app.schemas.types', 'app.sdk', 'app.sdk.config', 'app.sdk.media', 'app.sdk.services'):
        monkeypatch.setitem(sys.modules, name, Anything(name))
    sys.modules.pop('app.plugins.mediarequest.host', None)
    module = importlib.import_module('app.plugins.mediarequest.host')
    sys.modules.pop('app.plugins.mediarequest.host')  # 不留给其他测试
    delattr(sys.modules['app.plugins.mediarequest'], 'host')
    return module


def test_host_stop_cancels_only_tasks_still_waiting(monkeypatch):
    """宿主的后台执行：停用时正在跑的任务做完，排队等名额的取消并收尾，停用后再来的任务直接收尾，消息照常发。"""
    host = _real_host(monkeypatch).Host(None, None, 'MediaRequest')
    host._gates['task'] = threading.BoundedSemaphore(1)
    started, release, ran, dropped = threading.Event(), threading.Event(), [], []

    def first():
        started.set()
        release.wait(5)
        ran.append('first')
    host.spawn(first, on_drop=lambda: dropped.append('first'))
    assert started.wait(5)
    host.spawn(lambda: ran.append('second'), on_drop=lambda: dropped.append('second'))
    host.shutdown()
    assert dropped == ['second']
    release.set()
    deadline = time.time() + 5
    while any(t.name == 'MediaRequest-task' for t in threading.enumerate()) and time.time() < deadline:
        time.sleep(0.01)
    assert ran == ['first']
    host.spawn(lambda: ran.append('late'), on_drop=lambda: dropped.append('late'))
    host.spawn(lambda: ran.append('message'), 'send')
    assert dropped == ['second', 'late'] and ran == ['first', 'message']
