"""通知测试：只有所有生产者、队列与目标都处理完毕，一轮才算完成并发送汇总。"""
from .conftest import Clock
from app.plugins.localmirror115.notify import Notifier, PROBE_INTERVAL, new_state


def test_empty_worker_polls_do_not_reset_quiet_time():
    """工作线程的空轮询不会重置静默计时。"""
    sent, clock = [], Clock(1000.0)
    n = Notifier(lambda t, x: sent.append(t), True, clock=clock)
    n.count('copied')
    n.flush(probe=lambda: {})
    for _ in range(61):
        clock.now += 0.5
        with n.activity():
            assert not n.flush(probe=lambda: {})
    assert n.flush(probe=lambda: {})


def test_new_event_during_completion_probe_cancels_claim():
    """完成探测期间出现新事件时取消本次汇总。"""
    sent, clock = [], Clock(1000.0)
    n = Notifier(lambda t, x: sent.append(t), True, clock=clock)
    n.count('copied')
    clock.now += 60

    def new_event():
        """探测时触发一次新活动。"""
        n.touch()
        return {}
    assert not n.flush(force=True, probe=new_event)
    assert n.counts == {'copied': 1} and not sent


def test_failed_delivery_keeps_counts_and_merges_new_results():
    """发送失败时保留计数并合并新结果，且不会立即反复重试。"""
    clock = Clock(1000.0)
    sent = []

    def boom(title, text):
        """发送期间产生新结果后抛出发送失败。"""
        n.count('copied', 2)
        raise RuntimeError('channel down')
    n = Notifier(boom, True, clock=clock)
    n.count('uploaded', 3)
    assert not n.flush(force=True)
    assert n.counts == {'copied': 2, 'uploaded': 3}
    n.send = lambda t, x: sent.append(x)
    assert not n.flush(force=True)  # 不会立即反复重试
    clock.now += 61
    assert n.flush(force=True)
    assert '上传115  3' in sent[0] and '复制到STRM目录  2' in sent[0]


def test_send_runs_without_notification_lock_and_new_records_survive():
    """发送时不持有通知锁，发送期间的新记录得以保留。"""
    import threading
    sent = []

    def send(title, text):
        """在另一线程中记录新结果，确认不会被锁阻塞。"""
        worker = threading.Thread(target=lambda: n.count('copied'))
        worker.start()
        worker.join(2)
        assert not worker.is_alive()
        sent.append(text)
    n = Notifier(send, True)
    n.count('uploaded')
    assert n.flush(force=True)
    assert n.counts == {'copied': 1}


def test_reload_keeps_late_old_results_but_only_current_owner_sends():
    """重载后保留旧实例迟到的结果，但只有当前实例负责发送。"""
    sent, clock, state = [], Clock(1000.0), new_state()
    old = Notifier(lambda t, x: sent.append(x), True, clock=clock, state=state)
    old.count('uploaded', 3)
    old.suspend()
    current = Notifier(lambda t, x: sent.append(x), True, clock=clock, state=state)
    with old.activity():
        old.count('uploaded', 2)
        assert not current.flush(force=True)
    assert not old.flush(force=True)
    assert current.flush(force=True)
    assert '上传115  5' in sent[0] and len(sent) == 1


def test_alerts_inside_worker_are_sent_by_scanner_not_under_worker_lock():
    """工作线程内产生的告警延后到工作线程之外发送。"""
    sent = []
    n = Notifier(lambda t, x: sent.append((t, x)), True)
    with n.activity():
        n.warning('risk', '115访问冷却', '115同步暂停', '稍后重试')
        assert not sent
    n.flush_alerts()
    assert len(sent) == 1 and '状态  115访问冷却' in sent[0][1]


def attach(h):
    """为引擎换上记录发送内容的通知器，返回发送记录列表。"""
    sent = []
    h.engine.notifier = Notifier(lambda t, x: sent.append((t, x)), True, clock=h.clock)
    return sent


def test_engine_waits_for_both_targets_and_pending_changes(harness):
    """引擎等待两个目标与待处理变更全部完成后才发送汇总。"""
    h = harness()
    sent = attach(h)
    h.write('S/e.nfo', b'meta')
    h.engine.scan_once()
    assert not h.engine.flush_notifications(force=True)
    h.clock.advance(2)
    h.engine.tick()
    h.engine.run_c()
    h.clock.advance(1000)
    assert not h.engine.flush_notifications(force=True)
    h.engine.run_b()
    h.clock.advance(PROBE_INTERVAL)
    assert not h.engine.flush_notifications()
    h.clock.advance(31)
    assert h.engine.flush_notifications()
    assert len(sent) == 1 and '本轮完成' in sent[0][0]


def test_file_failing_repeatedly_no_longer_holds_the_round_summary(harness):
    """反复失败的文件达到次数后不再阻塞本轮汇总，并在汇总中列出。"""
    h = harness()
    sent = attach(h)
    h.write('S/v.mkv', b'video')
    h.write('S/ok.nfo', b'meta')
    h.settle()
    h.remote.fail_upload = True
    h.engine.run_c()
    for _ in range(2):
        h.engine.run_b()
        assert not h.engine.flush_notifications(force=True)   # 仍在正常重试
        h.clock.advance(4000)
    h.engine.run_b()                                           # 第三次失败
    assert h.asset('S/v.mkv')['b_attempts'] >= 3
    assert h.engine.flush_notifications(force=True)
    title, text = sent[-1]
    assert '需关注' in title and 'S/v.mkv' in text and '上传失败' in text


def test_failed_send_does_not_bring_back_a_file_resolved_meanwhile():
    """发送失败时不会恢复期间已解决的失败项。"""
    clock = Clock(1000.0)

    def boom(title, text):
        """发送期间解决一个失败项后抛出发送失败。"""
        n.resolve('S/a.mkv（115）')
        raise RuntimeError('channel down')
    n = Notifier(boom, True, clock=clock)
    n.record('failed', 'S/a.mkv（115）', '上传失败')
    n.record('failed', 'S/b.mkv（115）', '上传失败')
    assert not n.flush(force=True)
    assert set(n.items['failed']) == {'S/b.mkv（115）'} and n.counts['failed'] == 1
