"""并发上传测试：同时上传时每个文件只留一份，单个失败或插件停止不影响其余，并发写入时目录列表缓存不会过时。"""
import threading
import time

from app.plugins.localmirror115 import engine as engine_module


def _tracked_upload(h, delay=0.05, before=None):
    """把假网盘的上传换成稍慢的版本，返回每次开始上传时同时在传的文件集合列表（按开始顺序）。
    before(name) 在每次上传开始时调用，可抛出异常模拟这个文件上传出错。"""
    original, lock, active, overlaps = h.remote.upload, threading.Lock(), set(), []

    def upload(folder, local, name):
        """调用 before、登记开始、等一会儿、真正上传、登记结束。"""
        if before is not None:
            before(name)
        with lock:
            active.add(name)
            overlaps.append(frozenset(active))
        time.sleep(delay)
        try:
            return original(folder, local, name)
        finally:
            with lock:
                active.discard(name)
    h.remote.upload = upload
    return overlaps


def _peak(overlaps):
    """同时在传的最多文件数。"""
    return max(map(len, overlaps))


def test_two_files_upload_at_the_same_time_by_default(harness):
    """默认同时上传 2 个；全部上传完成，每个文件在115上只有一份。"""
    h = harness()
    for i in range(6):
        h.write('S/e%d.nfo' % i, b'meta%d' % i)
    h.settle()
    overlaps = _tracked_upload(h)
    h.engine.run_b()
    assert _peak(overlaps) == 2
    for i in range(6):
        assert h.asset('S/e%d.nfo' % i)['b_state'] == 'synced'
        assert len(h.remote.copies('/media/tv/S/e%d.nfo' % i)) == 1


def test_one_failing_upload_does_not_stop_the_others(harness):
    """其中一个上传出错只记这个文件的失败，其余照常完成。"""
    h = harness()
    for i in range(4):
        h.write('S/e%d.nfo' % i, b'meta')
    h.settle()

    def broken(name):
        """e1 上传时网络出错。"""
        if name == 'e1.nfo':
            raise ConnectionError('reset by peer')
    _tracked_upload(h, delay=0, before=broken)
    h.engine.run_b()
    assert h.asset('S/e1.nfo')['b_state'] == 'error'
    assert all(h.asset('S/e%d.nfo' % i)['b_state'] == 'synced' for i in (0, 2, 3))


def test_stopping_during_concurrent_uploads_takes_no_new_files(harness):
    """插件停止时正在传的文件传完，其余不再开始，下次启动再处理。"""
    h = harness()
    for i in range(6):
        h.write('S/e%d.nfo' % i, b'meta')
    h.settle()
    overlaps = _tracked_upload(h, delay=0.02, before=lambda name: h.engine.stop_event.set())  # 第一个上传开始后随即停止
    h.engine.run_b()
    assert 1 <= len(overlaps) <= 2
    assert sum(h.asset('S/e%d.nfo' % i)['b_state'] == 'synced' for i in range(6)) <= 2


def test_writing_one_folder_does_not_stop_caching_others(harness):
    """列目录期间别的目录被写入，不影响这个目录的列表进缓存；只有这个目录本身被写入时才不缓存。"""
    h = harness()
    engine, remote = h.engine, h.remote
    folder_a, folder_b = h.config.mappings[0].remote / 'A', h.config.mappings[0].remote / 'B'
    original = remote.list_dir

    def list_dir(path, write=None):
        """列目录时模拟另一个上传写入了某个目录。"""
        result = original(path)
        engine._forget_listing(write)
        return result
    remote.list_dir = lambda path: list_dir(path, folder_a)
    engine._listing(folder_b)
    assert str(folder_b) in engine.listings
    remote.list_dir = lambda path: list_dir(path, folder_b)
    engine.listings.clear()
    engine._listing(folder_b)
    assert str(folder_b) not in engine.listings


def test_small_files_in_one_folder_are_confirmed_together(harness):
    """同一目录连续上传小文件：攒一批只列一次目录，每个仍然都经过确认；大文件传完立即确认。"""
    h = harness(upload_workers=1)
    for i in range(30):
        h.write('S/e%02d.nfo' % i, b'meta')
    h.settle()
    h.remote.calls.clear()
    h.engine.run_b()
    assert all(h.asset('S/e%02d.nfo' % i)['b_state'] == 'synced' for i in range(30))
    assert len([call for call in h.remote.calls if call[0] == 'list']) <= 4  # 首次、满 20 个、最后


def test_unconfirmed_small_files_survive_an_interruption(harness):
    """攒着还没确认时插件停止：下一轮接着确认，不重复上传。"""
    h = harness(upload_workers=1)
    for i in range(4):
        h.write('S/e%d.nfo' % i, b'meta')
    h.settle()
    _tracked_upload(h, delay=0, before=lambda name: h.engine.stop_event.set() if name == 'e1.nfo' else None)
    h.engine.run_b()
    assert h.asset('S/e0.nfo')['b_state'] == 'verify'
    h.engine.stop_event.clear()
    h.clock.advance(61)
    h.engine.run_b()
    assert all(h.asset('S/e%d.nfo' % i)['b_state'] == 'synced' for i in range(4))
    assert all(len(h.remote.copies('/media/tv/S/e%d.nfo' % i)) == 1 for i in range(4))
    assert sorted(call[2] for call in h.remote.calls if call[0] == 'upload') == ['e%d.nfo' % i for i in range(4)]


def test_file_changed_while_waiting_for_confirmation_is_not_marked_synced(harness):
    """攒着等确认期间源文件又变了：不把旧版本记为已同步，新版本照常替换，115 上只留新的一份。"""
    h = harness(upload_workers=1)
    for name in ('a', 'b'):
        h.write('S/%s.nfo' % name, b'old')
    h.settle()

    def change(name):
        """传第二个文件时，第一个文件换成了新版本并已被发现。"""
        if name == 'b.nfo':
            h.write('S/a.nfo', b'new content')
            h.engine.scan_once()
            h.clock.advance(2)
            h.engine.tick()
    _tracked_upload(h, delay=0, before=change)
    h.engine.run_b()
    assert h.asset('S/a.nfo')['b_state'] != 'synced'
    h.clock.advance(61)
    h.engine.run_b()
    assert [c['size'] for c in h.remote.copies('/media/tv/S/a.nfo')] == [11]
    assert h.asset('S/a.nfo')['b_state'] == 'synced'


def _mixed(h, monkeypatch, big, small):
    """写入指定数量的大文件与小文件（超过 100 字节算大）并稳定下来。"""
    monkeypatch.setattr(engine_module, 'SMALL_UPLOAD', 100)
    for i in range(big):
        h.write('S/e%02d.mkv' % i, b'v' * 200)
    for i in range(small):
        h.write('S/e%02d.nfo' % i, b'meta')
    h.settle()


def test_small_files_do_not_wait_for_all_big_files(harness, monkeypatch):
    """大小文件混在一起时一路传大的、一路传小的；小的传完后那一路去帮着传大的，不会闲着。"""
    h = harness(upload_workers=2)
    _mixed(h, monkeypatch, big=6, small=3)
    overlaps = _tracked_upload(h)
    h.engine.run_b()
    kinds = [sorted(name[-3:] for name in names) for names in overlaps]
    assert ['mkv', 'nfo'] in kinds and ['mkv', 'mkv'] in kinds
    assert ['nfo', 'nfo'] not in kinds
    uploads = [call[2] for call in h.remote.calls if call[0] == 'upload']
    assert len(uploads) == len(set(uploads)) == 9


def test_files_arriving_during_a_big_upload_use_the_idle_worker(harness, monkeypatch):
    """开始时只有一个大文件：它还在传时新入库的由空闲的那一路立即传，不等它传完；正在传的不会被重复取出。"""
    h = harness(upload_workers=2)
    _mixed(h, monkeypatch, big=1, small=0)
    arrived = threading.Event()

    def before(name):
        """大文件传输途中新文件入库，一直传到新文件开始上传为止。"""
        if name == 'e00.mkv':
            h.write('S/late.nfo', b'meta')
            h.rescan('S')
            h.clock.advance(60)
            assert arrived.wait(10)
        else:
            arrived.set()
    _tracked_upload(h, delay=0, before=before)
    h.engine.run_b()
    assert h.asset('S/late.nfo')['b_state'] == h.asset('S/e00.mkv')['b_state'] == 'synced'
    assert sorted(call[2] for call in h.remote.calls if call[0] == 'upload') == ['e00.mkv', 'late.nfo']


def test_waiting_snapshot_stops_taking_in_new_files(harness, monkeypatch):
    """快照在等这一批结束时不再补入新文件，否则一直有新文件时快照永远轮不到。"""
    h = harness(upload_workers=1)
    _mixed(h, monkeypatch, big=1, small=0)

    def before(name):
        """上传途中快照线程开始等待，同时又有新文件入库。"""
        h.engine.index_waiting = True
        h.write('S/late.nfo', b'meta')
        h.rescan('S')
        h.clock.advance(60)
    _tracked_upload(h, delay=0, before=before)
    h.engine.run_b()
    assert [call[2] for call in h.remote.calls if call[0] == 'upload'] == ['e00.mkv']


def test_files_being_confirmed_are_not_taken_again(harness, monkeypatch):
    """攒批确认很慢（每个文件在不同目录，要逐个列）时，等着确认的文件不会被当成新到期的再处理、再计数一次。"""
    h = harness(upload_workers=2)
    monkeypatch.setattr(engine_module, 'SMALL_UPLOAD', 100)
    for i in range(4):
        h.write('M%d/m.nfo' % i, b'meta')
    h.settle()
    counted, original = [], h.remote.list_dir
    h.engine.notifier.count = lambda kind, number=1: counted.append(kind)

    def list_dir(path):
        """每列一次目录过去 40 秒。"""
        h.clock.advance(40)
        time.sleep(0.03)
        return original(path)
    h.remote.list_dir = list_dir
    h.engine.run_b()
    assert all(h.asset('M%d/m.nfo' % i)['b_state'] == 'synced' for i in range(4))
    assert counted.count('uploaded') == 4
