"""求片审批流程中不易一眼看出的问题：事件联动、通知去重与合并、多人并入、聊天与网页抢先、管理员多渠道互通、季匹配与过期。"""
from app.plugins.mediarequest.core import (APPROVED_SUBSCRIBE, CANCELLED, DONE, DOWNLOADING, EXPIRED, OWNER_KEY,
                                           PENDING, QUIET_SECONDS, SUBSCRIBED, Addr, Settings, Store)

from app.plugins.mediarequest.web import WebApi

from .conftest import ADMIN, DAD, MOM, SHOW, TG, ask, settle


def test_admin_native_download_approves_pending_request_once(env):
    """审批人绕开插件直接下载：待审请求被视为批准，审批结果与开始下载各通知一次；事件重投不重复。"""
    service, host, clock, _ = env
    service.store.set_notice(MOM.key, 'start', True)
    request = ask(service, MOM)
    host.sent.clear()
    for _ in range(2):  # 持久事件可能重投
        service.on_download_added('h1', 'tmdb:1', set(), None)
    assert request['status'] == DOWNLOADING and request['hashes'] == ['h1']
    texts = host.messages_to(MOM)
    assert len(texts) == 2 and '已批准' in texts[0] and '开始下载' in texts[1]


def test_own_pick_does_not_duplicate_start_notice(env):
    """插件代为下载时只由插件发一次“开始下载”：下载事件在提交返回前后到达、重投，都不能再发一遍。"""
    service, host, clock, _ = env
    service.store.set_notice(MOM.key, 'start', True)
    request = ask(service, MOM)
    service.handle_text(ADMIN, '#下载 %d' % request['id'])
    host.sent.clear()
    # 宿主的下载事件可能在下载调用返回之前就被处理
    host.during_download = lambda: service.on_download_added('hash-a', 'tmdb:1', set(), None)
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])
    service.on_download_added('hash-a', 'tmdb:1', set(), None)  # 之后再到一次（重投）
    assert host.downloads[0][1] == '妈妈'  # 不把求片人的聊天身份交给 MoviePilot，免得技术告警发给她
    assert len([t for t in host.messages_to(MOM) if '开始下载' in t]) == 1
    assert request['hashes'] == ['hash-a']


def test_transfers_merge_into_one_notice_after_quiet(env):
    """同一次下载的多集入库在静默期满前不发，期满后合并成一条；全库通知排除已收到请求通知的人。"""
    service, host, clock, _ = env
    service.store.set_notice(DAD.key, 'all_in', True)
    service.store.set_notice(MOM.key, 'all_in', True)
    host.medias = (2, [SHOW])
    request = ask(service, MOM, '某剧 第2季')
    service.on_download_added('h2', 'tmdb:2', {2}, None)
    host.sent.clear()
    for episode in (1, 2, 3, 5):
        service.on_transfer('h2', 'tmdb:2', '某剧 (2023)', 2, [episode])
        clock.now += 10
    service.tick()
    assert host.sent == []
    clock.now += QUIET_SECONDS
    service.tick()
    mom, dad = host.messages_to(MOM), host.messages_to(DAD)
    assert request['status'] == DONE
    assert len(mom) == 1 and 'E01-E03、E05' in mom[0]
    assert len(dad) == 1 and 'E01-E03、E05' in dad[0]  # 爸爸只收全库入库


def test_season_must_match(env):
    """求第2季时，第1季的下载不能对上；不限季的请求对任何季都算对上。"""
    service, host, clock, _ = env
    host.medias = (2, [SHOW])
    second = ask(service, MOM, '某剧 第2季')
    service.on_download_added('s1', 'tmdb:2', {1}, None)
    assert second['status'] == PENDING and second['hashes'] == []
    host.medias = (None, [SHOW])
    whole = ask(service, DAD, '某剧')
    service.on_download_added('s1b', 'tmdb:2', {1}, None)
    assert whole['status'] == DOWNLOADING and second['status'] == PENDING


def test_duplicate_request_joins_and_cancel_only_removes_self(env):
    """同片同季的第二个求片人并入原请求；其中一人取消只移除自己，最后一人取消才结束请求。"""
    service, host, clock, _ = env
    first = ask(service, MOM)
    joined = ask(service, DAD)
    assert joined is first and first['requesters'] == [MOM.key, DAD.key]
    service.handle_text(MOM, '#取消 %d' % first['id'])
    assert first['status'] == PENDING and first['requesters'] == [DAD.key]
    service.handle_text(DAD, '#取消 %d' % first['id'])
    assert first['status'] == CANCELLED


def test_first_action_wins_between_chat_and_web(env):
    """管理员在聊天里拒绝后，网页上的下载不能再执行，并告知当前状态。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    service.handle_text(ADMIN, '#拒绝 %d 太老了' % request['id'])
    result = WebApi(service).search(request['id'], '', '网页·admin')
    assert not result['success'] and '已拒绝' in result['message'] and request['approver'] == '老大'


def test_requests_reach_mp_admin_notice_without_bound_owner(env):
    """新求片不靠绑定：交给 MoviePilot 按通知设置发往各渠道；没绑定的账号发管理员指令不认。"""
    service, host, clock, _ = env
    service.store.data['owner']['accounts'] = []
    request = ask(service, MOM)
    assert host.to_admin() and host.to_admin()[-1].startswith('求片 #%d' % request['id'])
    service.handle_text(MOM, '#拒绝 %d' % request['id'])
    assert request['status'] == PENDING


def test_owner_chat_is_shared_and_mirrored_across_channels(env):
    """管理员在两个渠道各绑定一次：一个渠道搜到的资源、开始的求片在另一个渠道接着处理；
    每段对话连同他发的指令同步到其他渠道（不回发到他所在的渠道）；自己求的片不收审批结果通知。"""
    service, host, clock, _ = env
    code = service.store.renew_bind_code(clock())['code']
    service.handle_text(TG, '#绑定审批 %s' % code)
    request = ask(service, MOM)
    assert any('求片 #%d' % request['id'] in t for t in host.to_admin())
    host.sent.clear()
    service.handle_text(TG, '#下载 %d' % request['id'])
    assert host.messages_to(TG) and not host.to_admin('电报')
    assert any(t.startswith('在电报：#下载 %d' % request['id']) and 'Res.A' in t for t in host.to_admin('家里'))
    service.handle_text(ADMIN, '#选 %d 1' % request['id'])  # 微信里接着下载电报里搜到的资源
    assert request['status'] == DOWNLOADING and request['approver'] == '老大'
    assert any(t.startswith('在家里：#选') for t in host.to_admin('电报'))

    host.medias = (None, [SHOW])
    service.handle_text(ADMIN, '#求片 某剧')
    service.handle_text(TG, '#1')
    own = max(service.store.data['requests'].values(), key=lambda r: r['id'])
    assert own['requesters'] == [OWNER_KEY]
    host.sent.clear()
    WebApi(service).reject(own['id'], '不看了', '网页')
    assert not any('不看了' in t for t in host.to_admin())  # 自己拒绝自己的求片不再通知自己


def test_mirror_can_be_turned_off(env):
    """关掉对话同步后，管理员的回复只回到他发指令的渠道。"""
    service, host, clock, _ = env
    service.settings = Settings.parse({'enabled': True, 'sync_chat': False})
    host.sent.clear()
    service.handle_text(ADMIN, '#待审')
    assert host.messages_to(ADMIN) and not host.to_admin('电报')


def test_subscription_paused_then_enabled(env):
    """批准订阅建成暂停状态；插件自己建订阅引发的新增事件不重复关联；启用后通知求片人。"""
    service, host, clock, _ = env
    host.medias = (2, [SHOW])
    request = ask(service, MOM, '某剧 第2季')
    service.handle_text(ADMIN, '#订阅 %d' % request['id'])
    service.on_subscribe_added(101, 'tmdb:2', 2, 'S', '某剧 (2023)')
    assert request['status'] == APPROVED_SUBSCRIBE and request['sids'] == [101]
    host.sent.clear()
    service.on_subscribe_modified(101, 'S', 'R')
    assert request['status'] == SUBSCRIBED
    assert any('订阅已启用' in t for t in host.messages_to(MOM))


def test_native_subscription_links_pending_request(env):
    """审批人在 MoviePilot 网页里直接订阅：待审请求对上该订阅，运行中的订阅直接视为已启用。"""
    service, host, clock, _ = env
    host.medias = (2, [SHOW])
    request = ask(service, MOM, '某剧 第2季')
    service.on_subscribe_added(7, 'tmdb:2', 2, 'R', '某剧 (2023)')
    assert request['status'] == SUBSCRIBED and request['sids'] == [7]
    service.on_download_added('sub-h', '', set(), 7)  # 订阅下载按订阅 ID 对上
    assert request['hashes'] == ['sub-h']
    service.on_transfer('sub-h', 'tmdb:2', '某剧 (2023)', 2, [4])
    host.sent.clear()
    settle(service, clock)
    assert request['status'] == SUBSCRIBED and any('E04' in t for t in host.messages_to(MOM))


def test_pending_expires_and_old_records_pruned(env):
    """待审超期转为过期并通知；已结束超过保留期的删除，订阅中的不删除。"""
    service, host, clock, _ = env
    request = ask(service, MOM)
    host.medias = (2, [SHOW])
    host.existing_sid = 9
    subscribed = ask(service, DAD, '某剧 第2季')
    clock.now += 8 * 86400
    service.tick()
    assert request['status'] == EXPIRED and any('过期' in t for t in host.messages_to(MOM))
    clock.now += 91 * 86400
    service.tick()
    assert set(service.store.data['requests']) == {subscribed['id']}


def test_store_roundtrip_keeps_integer_request_ids(env):
    """持久化时请求编号转成字符串键，重新加载后仍能按整数编号找到，编号继续递增。"""
    service, host, clock, saved = env
    request = ask(service, MOM)
    reloaded = Store(lambda: saved['data'], lambda data: None)
    assert reloaded.request(request['id'])['media']['key'] == 'tmdb:1'
    assert reloaded.request('#%d' % request['id']) is not None
    again = reloaded.new_request({'key': 'k'}, None, MOM.key, 0)
    assert again['id'] == request['id'] + 1


def test_limits_apply_to_requesters_not_approvers(env):
    """每日次数用完后拒绝新求片；审批人自己求片不受限制。"""
    service, host, clock, _ = env
    service.settings = Settings.parse({'enabled': True, 'daily_limit': 1})
    ask(service, MOM)
    host.medias = (None, [SHOW])
    host.sent.clear()
    service.handle_text(MOM, '#求片 某剧')
    assert '次数已用完' in host.messages_to(MOM)[0]
    ask(service, ADMIN, '某剧')
    assert len(service.store.data['requests']) == 2


def test_stranger_applies_and_blocked_stays_silent(env):
    """陌生人求片先申请权限并通知审批人；被拒绝后再发指令不回复。"""
    service, host, clock, _ = env
    stranger = Addr('微信', '家里', 'x')
    service.handle_text(stranger, '#求片 沙丘')
    code = service.store.requester(stranger.key)['code']
    assert any(code in t for t in host.to_admin())
    service.handle_text(ADMIN, '#拒绝用户 %s' % code)
    host.sent.clear()
    service.handle_text(stranger, '#求片 沙丘')
    assert host.messages_to(stranger) == []


def test_button_text_and_group_reply(env):
    """QQ 等渠道的按钮以文字到达也能处理；群里求片就地回复，但求片人身份与之后的通知不带群会话。"""
    service, host, clock, _ = env
    in_group = Addr(MOM.channel, MOM.source, MOM.userid, chat='group:family')
    replies = []
    host.send = lambda addr, title, text, buttons=None, image=None, reply=True: replies.append((addr.chat, reply))
    request = ask(service, in_group)
    assert request['requesters'] == [MOM.key] and ('group:family', True) in replies
    service.handle_text(ADMIN, '[PLUGIN]MediaRequest|rej:%d' % request['id'])
    assert request['status'] == 'rejected'
    assert (None, False) in replies  # 拒绝通知不带群会话，发到哪里交给 MoviePilot


def test_whole_show_subscribe_asks_season_and_completes_after_all(env):
    """整部剧求片：不选季先提示选季；选多季时每季建一个订阅，全部订阅完成后请求才算完成。"""
    service, host, clock, _ = env
    host.medias = (None, [SHOW])
    host.library = (False, {'category': '', 'all_seasons': {'0': 3, '1': 10, '2': 10, '3': 8},
                            'seasons': {'2': {'total': 10, 'episodes': None}, '3': {'total': 8, 'episodes': None}}})
    request = ask(service, MOM, '某剧')
    announce = [text for key, title, text in host.sent if key == 'MP:*' and title.startswith('求片')]
    assert announce[-1].startswith('回复 #下载')  # 指令在最前，图文摘要过长被截断时也看得到
    service.handle_text(ADMIN, '#订阅 %d' % request['id'])
    assert host.subscribed == [] and '请选要订阅的季' in host.messages_to(ADMIN)[-1]
    sids = iter([201, 202])
    host.subscribe = lambda media, season, username, params=None, enable=False: (next(sids), 'R', None)
    service.handle_text(ADMIN, '#订阅 %d 2-3' % request['id'])
    assert request['status'] == SUBSCRIBED and request['sids'] == [201, 202]
    service.on_subscribe_finished(201)
    assert request['status'] == SUBSCRIBED
    service.on_subscribe_finished(202)
    assert request['status'] == 'completed'


def test_slow_channel_does_not_block_others():
    """某个渠道发送卡住时，其他渠道的消息照常发出（每个渠道各自排队）。"""
    import threading
    from app.plugins.mediarequest.service import Outbox
    gate, delivered = threading.Event(), []

    def send(channel, text):
        if channel == 'Telegram':
            gate.wait(5)
        delivered.append((channel, text))

    outbox = Outbox(lambda work: threading.Thread(target=work, daemon=True).start(), None)
    outbox.put(('Telegram', 'tg'), lambda: send('Telegram', 'tg-1'), 'tg')
    outbox.put(('Telegram', 'tg'), lambda: send('Telegram', 'tg-2'), 'tg')
    outbox.put(('微信', '家里'), lambda: send('微信', 'wx'), 'wx')
    for _ in range(100):
        if delivered:
            break
        threading.Event().wait(0.01)
    assert delivered == [('微信', 'wx')]
    gate.set()
    for _ in range(100):
        if len(delivered) == 3:
            break
        threading.Event().wait(0.01)
    assert delivered[1:] == [('Telegram', 'tg-1'), ('Telegram', 'tg-2')]
