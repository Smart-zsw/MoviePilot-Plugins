"""整理途中又删除：上传或复制还没完成、源文件就被删掉时，不误报、不漏删、不久等。"""
import logging
import shutil
import threading

import pytest

from .conftest import DirectoryRemote, bench, ops
from app.plugins.localmirror115 import engine as engine_module
from app.plugins.localmirror115.adapters import Host115, RateLimiter
from app.plugins.localmirror115.engine import DELETE_QUIET, DELETE_QUIET_MAX, LATE_COPY
from app.plugins.localmirror115.notify import Notifier


def workbench(harness, names=('Keep/k.mkv',), **options):
    """带目录删除能力、记录所发通知的工作台。"""
    h = bench(harness, DirectoryRemote, names, **options)
    h.sent = []
    h.engine.notifier = Notifier(lambda title, text, *rest: h.sent.append((title, text)), True, clock=h.clock)
    return h


def add(h, *names):
    """写入新文件并等它们稳定。"""
    for name in names:
        h.write(name, b'data', mtime=1700000000)
    h.settle()


def remove(h, *paths):
    """删除源文件或目录，经监控事件确认消失（不推进到删除停下之后）。"""
    for path in paths:
        target = h.a / path
        shutil.rmtree(target) if target.is_dir() else target.unlink()
        h.engine.hint(str(target))
    h.engine._scan_pending()
    h.clock.advance(2)
    h.engine.tick()


def during_upload(h, name, action, result='normal'):
    """上传到指定文件时先执行 action；result 为 none 时上传没有完成，为 lost 时 115 存下了但结果丢失。"""
    original = h.remote.upload

    def upload(folder, local, uploading):
        """在目标文件的上传途中插入动作。"""
        if uploading != name:
            return original(folder, local, uploading)
        h.remote.upload = original
        item = original(folder, local, uploading) if result != 'none' else None
        action()
        return item if result == 'normal' else None
    h.remote.upload = upload


def finish(h):
    """处理到全部收尾，确认没有遗留的工作，有结果时发送汇总。"""
    for _ in range(4):
        h.clock.advance(DELETE_QUIET + 1)
        h.run()
    h.clock.advance(LATE_COPY)
    h.run()
    assert h.engine._notification_status() == {'busy': False, 'deferred': 0}
    results = any(h.engine.notifier.counts.values())
    assert h.engine.flush_notifications(force=True) == results


def remote_files(h, folder):
    """115 上某目录（含子目录）下的全部文件名。"""
    prefix = '/media/tv/' + folder
    return sorted(e['name'] for path, d in h.remote.dirs.items() if path == prefix or path.startswith(prefix + '/')
                  for e in d['entries'])


@pytest.mark.parametrize('settled', [True, False])
def test_source_deleted_during_upload_is_not_a_failure(harness, settled):
    """上传途中源文件被删：不算失败、不进“需处理”，115 上不残留；删除是否已被插件确认都一样。"""
    h = workbench(harness)
    add(h, 'Show/a.mkv')
    during_upload(h, 'a.mkv', lambda: remove(h, 'Show') if settled else shutil.rmtree(h.a / 'Show'), 'none')
    h.engine.run_b()
    if not settled:
        h.rescan('Show')
    finish(h)
    assert h.asset('Show/a.mkv') is None and remote_files(h, 'Show') == []
    assert not h.sent or '需处理' not in h.sent[-1][1]
    assert not h.engine.notifier.items.get('failed')


def test_source_deleted_during_strm_copy_is_not_a_failure(harness, monkeypatch):
    """复制元数据途中源文件被删：同样不算失败。"""
    h = workbench(harness)
    add(h, 'Show/a.nfo')
    out = h.engine.outputs['tv']
    original = out.copy

    def copy(relative, source):
        """复制前源文件消失。"""
        source.unlink()
        return original(relative, source)
    monkeypatch.setattr(out, 'copy', copy)
    h.engine.run_c()
    assert not h.engine.notifier.items.get('failed')
    assert h.asset('Show/a.nfo')['c_state'] != 'error'


def test_vanished_source_does_not_trip_the_rate_limiter(tmp_path):
    """源文件被删造成的上传失败不计入风控冷却；源文件还在时的失败照常计入。"""
    cooled = []
    limiter = RateLimiter(qps=0, failure_threshold=3, on_cooldown=cooled.append)

    class Chain:
        """上传总是没有结果的存储链（宿主会吞掉“找不到文件”的异常）。"""
        @staticmethod
        def upload_file(**kwargs):
            """不返回结果。"""
    remote = Host115('u115', Chain(), None, limiter)
    for _ in range(5):
        remote.upload(None, tmp_path / 'gone.mkv', 'gone.mkv')
    assert not cooled and not limiter.failures
    present = tmp_path / 'here.mkv'
    present.write_bytes(b'x')
    for _ in range(3):
        remote.upload(None, present, 'here.mkv')
    assert cooled


@pytest.mark.parametrize('target', ['b', 'c'])
def test_failure_notice_is_withdrawn_when_the_source_is_deleted(harness, monkeypatch, target):
    """先真的失败、之后源文件被删：删除收尾后汇总不再把它列为需处理（文件消失时失败次数会清零）。"""
    h = workbench(harness)
    add(h, 'Show/a.nfo')
    if target == 'b':
        h.engine.run_c()
        h.remote.fail_upload = True
        h.engine.run_b()
        h.remote.fail_upload = False
    else:
        with monkeypatch.context() as patch:
            patch.setattr(h.engine.outputs['tv'], 'copy', lambda *args: (_ for _ in ()).throw(OSError('disk full')))
            h.engine.run_c()
    assert h.engine.notifier.items['failed']
    remove(h, 'Show')
    finish(h)
    assert not h.sent or '需处理' not in h.sent[-1][1]
    assert not h.engine.notifier.items.get('failed')


@pytest.mark.parametrize('others', [False, True])
@pytest.mark.parametrize('result', ['lost', 'normal'])
def test_copy_uploaded_just_before_deletion_is_not_left_on_115(harness, result, others):
    """115 已存下文件、但上传结果丢失或还没确认，源文件就被删了：副本照样删掉。
    整部删除时按目录删一次；同目录还有别的文件时只删它自己。"""
    h = workbench(harness)
    add(h, *(('Show/a.mkv', 'Show/b.mkv') if others else ('Show/a.mkv',)))
    during_upload(h, 'a.mkv', lambda: remove(h, 'Show/a.mkv' if others else 'Show'), result)
    h.run()
    finish(h)
    assert remote_files(h, 'Show') == (['b.mkv'] if others else [])
    assert h.asset('Show/a.mkv') is None
    assert ('/media/tv/Show' in h.remote.dirs) == others


def test_lost_size_survives_a_failed_replacement(harness):
    """曾丢过上传结果的文件要换新版本、旧副本却没删成，源文件随后被删：迟到的那份仍会被认出并清理。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: None, 'lost')
    h.engine.run_b()
    h.remote.lag = False
    h.clock.advance(61)
    h.engine.run_b()
    h.write('Show/a.mkv', b'new version')
    h.settle()
    original, h.remote.delete = h.remote.delete, lambda *args: False
    h.engine.run_b()
    h.remote.delete = original
    remove(h, 'Show/a.mkv')
    finish(h)
    h.remote.reveal()
    h.clock.advance(7200)
    h.engine.index_once(force=True)
    h.engine.run_b()
    assert remote_files(h, 'Show') == ['keep.mkv']


def test_late_index_after_lost_upload_is_checked_again_before_giving_up(harness):
    """结果丢失的上传稍后才出现在 115 列表里：第一次没找到时不当作“从未上传”，等索引跟上后再删。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: remove(h, 'Show/a.mkv'), 'lost')
    h.engine.run_b()
    h.clock.advance(DELETE_QUIET + 1)
    h.engine.run_b()
    assert h.asset('Show/a.mkv') is not None
    h.remote.lag = False
    h.remote.reveal()
    finish(h)
    assert remote_files(h, 'Show') == ['keep.mkv'] and h.asset('Show/a.mkv') is None


@pytest.mark.parametrize('then', ['changed', 'deleted'])
def test_unlisted_copy_is_deleted_by_id(harness, then):
    """刚传完、115 列表里还没出现的副本，源文件随即改动或被删：按 id 删掉它，不会稍后又冒出来。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    h.engine.run_b()
    h.remote.lag = False
    if then == 'changed':
        h.write('Show/a.mkv', b'new version')
        h.settle()
    else:
        remove(h, 'Show/a.mkv')
    finish(h)
    h.remote.reveal()
    assert [c['size'] for c in h.remote.copies('/media/tv/Show/a.mkv')] == ([11] if then == 'changed' else [])


@pytest.mark.parametrize('adopted', [False, True])
def test_old_version_is_cleaned_up_when_replacing_failed_before_deletion(harness, adopted):
    """新版本要替换旧副本、但 115 没删成，源文件随后被删：旧副本仍认得出是本插件的，照样删掉。"""
    h = workbench(harness, ('Show/keep.mkv', 'Show/a.mkv'))
    if adopted:  # 按目录树认领的副本不知道 id
        h.repo.record('b', h.asset('Show/a.mkv'), b_fileid=None)
    h.write('Show/a.mkv', b'new version')
    h.settle()
    original, h.remote.delete = h.remote.delete, lambda *args: False
    h.engine.run_b()
    h.remote.delete = original
    remove(h, 'Show/a.mkv')
    finish(h)
    assert remote_files(h, 'Show') == ['keep.mkv']


def test_lost_upload_is_adopted_on_retry_instead_of_uploaded_twice(harness):
    """上传结果丢失而源文件还在：重试时认领已有副本，不重复上传；115 上确实没有时立即重传，不等索引窗口。"""
    h = workbench(harness)
    add(h, 'Show/a.mkv', 'Show/b.mkv')
    during_upload(h, 'a.mkv', lambda: during_upload(h, 'b.mkv', lambda: None, 'none'), 'lost')
    h.config.__dict__['upload_workers'] = 1
    h.engine.run_b()
    h.clock.advance(61)
    h.engine.run_b()
    assert remote_files(h, 'Show') == ['a.mkv', 'b.mkv']
    assert [call[2] for call in ops(h, 'upload')].count('a.mkv') == 1
    assert {h.asset('Show/%s.mkv' % name)['b_state'] for name in 'ab'} == {'synced'}


def test_uploads_of_a_show_being_deleted_wait_but_others_continue(harness):
    """逐季删除一部剧时，还没轮到删除的季先不上传；别的剧、删除之后才放进来的新文件照常上传。"""
    h = workbench(harness, ('A/Show/Season 1/old.mkv',))
    add(h, 'A/Show/Season 2/e1.mkv', 'A/Show/poster.jpg', 'A/Other/Season 1/e1.mkv', 'A/Movie/m.mkv')
    remove(h, 'A/Show/Season 1')
    h.write('A/Show/Season 3/new.mkv', b'data')
    h.rescan('A/Show/Season 3')
    h.engine.run_b()
    assert sorted(call[2] for call in ops(h, 'upload')) == ['e1.mkv', 'm.mkv', 'new.mkv']
    assert remote_files(h, 'A/Other') == ['e1.mkv']
    h.clock.advance(DELETE_QUIET + 1)
    h.engine.run_b()
    assert remote_files(h, 'A/Show') == ['e1.mkv', 'new.mkv', 'poster.jpg']


def test_continuous_deletions_do_not_hold_uploads_forever(harness):
    """同一部剧一直有文件被删时，其余文件最多暂缓 DELETE_QUIET_MAX 秒。"""
    names = ['Show/S1/e%02d.mkv' % i for i in range(40)]
    h = workbench(harness, names)
    add(h, 'Show/S2/e1.mkv')
    began = h.clock()
    for name in names:
        remove(h, name)
        h.clock.advance(8)
        h.engine.run_b()
        if remote_files(h, 'Show/S2'):
            break
    assert DELETE_QUIET < h.clock() - began <= DELETE_QUIET_MAX + DELETE_QUIET


def test_deletion_is_not_blocked_by_a_long_upload_queue(harness, monkeypatch):
    """还有大量文件排队上传时删除另一部剧：传完手上的文件就先处理删除，不等整批传完；
    待上传的比一批还多时，删除也不会排不进队列。"""
    monkeypatch.setattr(engine_module, 'WORK_BATCH', 10)
    h = workbench(harness, ('Gone/a.mkv',))
    h.config.__dict__['upload_workers'] = 1
    add(h, *('Big/S1/e%02d.mkv' % i for i in range(30)))
    uploaded = lambda: len(ops(h, 'upload'))  # noqa: E731
    during_upload(h, 'e02.mkv', lambda: (remove(h, 'Gone'), h.clock.advance(DELETE_QUIET + 1)))
    assert h.engine.run_b()  # 让给删除：要求立即开始下一轮
    assert uploaded() == 3 and remote_files(h, 'Gone') == ['a.mkv']
    h.engine.run_b()
    assert remote_files(h, 'Gone') == []
    for _ in range(4):
        h.engine.run_b()
    assert len(remote_files(h, 'Big')) == 30


@pytest.mark.parametrize('blocked', [{'delete_b_enabled': False}, {'delete_delay_hours': 48}, {}])
def test_uploads_are_not_interrupted_by_deletions_that_cannot_run_yet(harness, blocked):
    """删除到期但还不能执行（开关关闭、删除延迟、本地还在连续删除）时，不打断正在进行的整批上传。"""
    h = workbench(harness, ('Gone/a.mkv',), **blocked)
    h.config.__dict__['upload_workers'] = 1
    add(h, *('Big/S1/e%02d.mkv' % i for i in range(12)))
    during_upload(h, 'e02.mkv', lambda: (remove(h, 'Gone'), h.clock.advance(DELETE_QUIET + 1 if blocked else 1)))
    assert not h.engine.run_b()
    assert len(remote_files(h, 'Big')) == 12


def test_directory_delete_log_lists_only_files_that_were_on_115(harness, caplog):
    """整部删除时，还没传上 115 的文件不写成“已删除”。"""
    h = workbench(harness, ('Show/a.mkv',))
    add(h, 'Show/never-uploaded.mkv')
    remove(h, 'Show')
    h.clock.advance(DELETE_QUIET + 1)
    with caplog.at_level(logging.INFO, logger='localmirror115'):
        h.engine.run_b()
    lines = [r.getMessage() for r in caplog.records if '随目录删除' in r.getMessage()]
    assert len(lines) == 1 and 'a.mkv' in lines[0]
    assert h.engine.notifier.counts['deleted_b'] == 1


def test_late_duplicate_of_a_lost_upload_is_removed_after_snapshot(harness):
    """结果丢失的上传迟迟不出现、重传已成功，之后它才冒出来：刷新快照时发现并只留一份；
    没有丢过结果的文件，即使有人另放了同名同大小的一份，也不动。"""
    h = workbench(harness, ('Show/plain.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: None, 'lost')
    h.engine.run_b()
    h.remote.lag = False
    h.clock.advance(61)
    h.engine.run_b()
    kept = h.asset('Show/a.mkv')['b_fileid']
    assert h.asset('Show/a.mkv')['b_state'] == 'synced'
    h.remote.reveal()
    h.remote.put('/media/tv/Show/plain.mkv', 4)
    h.clock.advance(60)
    h.engine.index_once(force=True)
    h.engine.run_b()
    assert [c['fileid'] for c in h.remote.copies('/media/tv/Show/a.mkv')] == [kept]
    assert len(h.remote.copies('/media/tv/Show/plain.mkv')) == 2
    assert h.asset('Show/a.mkv')['b_state'] == 'synced'


@pytest.mark.parametrize('result', ['lost', 'no_id'])
def test_file_rewritten_at_upload_time_is_still_recognised(harness, result):
    """上传的瞬间文件被改写，115 存下的大小与记录的不同，又没拿到 id：源文件被删后仍认得出并删掉。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    original = h.remote.upload

    def upload(folder, local, name):
        """读取文件之前先改写它。"""
        h.remote.upload = original
        local.write_bytes(b'rewritten content')
        item = original(folder, local, name)
        return None if result == 'lost' else dict(item, fileid=None)
    h.remote.upload = upload
    h.engine.run_b()
    assert [c['size'] for c in h.remote.copies('/media/tv/Show/a.mkv')] == [17]
    remove(h, 'Show/a.mkv')
    finish(h)
    assert remote_files(h, 'Show') == ['keep.mkv'] and not h.engine.notifier.items.get('failed')


@pytest.mark.parametrize('appears', [True, False])
def test_copy_surfacing_long_after_deletion_is_swept_by_snapshot(harness, appears):
    """源文件已删、结果丢失的副本过了很久才出现在 115：刷新快照时发现并删掉；一直没出现则不再跟踪。
    等待期间不计入状态页，也不影响汇总。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: remove(h, 'Show/a.mkv'), 'lost')
    h.engine.run_b()
    h.remote.lag = False
    finish(h)
    assert h.asset('Show/a.mkv') is not None and h.repo.counts()['missing'] == 0 and not h.repo.notable()
    if appears:
        h.remote.reveal()
    else:
        h.remote.hidden = []
    for _ in range(2):  # 第一次发现并删除，第二次确认没有再出现
        h.clock.advance(7200)
        h.engine.index_once(force=True)
        h.engine.run_b()
    assert remote_files(h, 'Show') == ['keep.mkv'] and h.asset('Show/a.mkv') is None


def test_directory_with_several_lost_copies_is_deleted_in_one_call(harness):
    """同一文件丢过结果、115 上留了两份：整部删除时仍按目录删一次，不逐个删，也不留下空目录。"""
    h = workbench(harness)
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: None, 'lost')
    h.engine.run_b()
    h.remote.lag = False
    h.clock.advance(61)
    h.engine.run_b()
    h.remote.reveal()
    assert len(h.remote.copies('/media/tv/Show/a.mkv')) == 2
    remove(h, 'Show')
    finish(h)
    assert '/media/tv/Show' not in h.remote.dirs and len(ops(h, 'delete_dir')) == 1 and not ops(h, 'delete')


def lose_first_upload(h, name='Show/a.mkv'):
    """name 的第一次上传结果丢失（115 稍后才列出它），第二次上传成功并确认。"""
    add(h, name)
    h.remote.lag = True
    during_upload(h, name.rsplit('/')[-1], lambda: None, 'lost')
    h.engine.run_b()
    h.remote.lag = False
    h.clock.advance(61)
    h.engine.run_b()
    assert h.asset(name)['b_state'] == 'synced'


def snapshots(h, rounds=2):
    """隔两小时刷新一次快照并处理。"""
    for _ in range(rounds):
        h.clock.advance(7200)
        h.engine.index_once(force=True)
        h.engine.run_b()


@pytest.mark.parametrize('size', [4, 99])
def test_foreign_copy_beside_a_synced_file_is_never_touched(harness, size):
    """丢过上传结果、已重传成功的文件，之后有人放了同名的一份（大小相同或不同）：都不删它，也不重新上传。"""
    h = workbench(harness, ('Show/keep.mkv',))
    lose_first_upload(h)
    h.remote.hidden = []
    mine, uploads = h.asset('Show/a.mkv')['b_fileid'], len(ops(h, 'upload'))
    h.clock.advance(1800)
    foreign = h.remote.put('/media/tv/Show/a.mkv', size, mtime=h.clock())['fileid']
    snapshots(h, 3)
    assert {c['fileid'] for c in h.remote.copies('/media/tv/Show/a.mkv')} == {mine, foreign}
    assert h.asset('Show/a.mkv')['b_state'] == 'synced' and len(ops(h, 'upload')) == uploads


@pytest.mark.parametrize('folder_left', [True, False])
@pytest.mark.parametrize('size', [4, 99])
def test_foreign_copy_put_after_deletion_is_never_touched(harness, size, folder_left):
    """上传没成功、源文件已删，之后有人把同名文件放到原位置：不当作迟到的副本删掉，不报需要人工处理，也不会一直跟踪。"""
    h = workbench(harness, ('Show/keep.mkv',) if folder_left else ())
    add(h, 'Show/a.mkv')
    during_upload(h, 'a.mkv', lambda: remove(h, 'Show/a.mkv' if folder_left else 'Show'), 'none')
    h.engine.run_b()
    if not folder_left:  # 115 上的目录里有别人的文件，不能整个删除
        h.remote.put('/media/tv/Show/other.mkv', 7)
    finish(h)
    assert h.asset('Show/a.mkv') is not None
    h.remote.put('/media/tv/Show/a.mkv', size, mtime=h.clock())
    snapshots(h)
    assert len(h.remote.copies('/media/tv/Show/a.mkv')) == 1 and h.asset('Show/a.mkv') is None
    assert not h.engine.notifier.items.get('failed')


@pytest.mark.parametrize('case', ['delay', 'failure', 'whole_folder'])
def test_lost_copy_is_remembered_while_deletion_is_put_off(harness, case):
    """115 上有丢了结果的多余副本，源文件被删但一时删不成（删除延迟、请求失败）：之后真正删除时两份都清掉。"""
    h = workbench(harness, ('Show/keep.mkv',), **({} if case == 'failure' else {'delete_delay_hours': 1}))
    lose_first_upload(h)
    h.remote.reveal()
    assert len(h.remote.copies('/media/tv/Show/a.mkv')) == 2
    remove(h, 'Show' if case == 'whole_folder' else 'Show/a.mkv')
    h.clock.advance(DELETE_QUIET + 1)
    original = h.remote.delete
    if case == 'failure':
        h.remote.delete = lambda *args: False
    h.engine.run_b()
    assert len(h.remote.copies('/media/tv/Show/a.mkv')) == 2
    h.remote.delete = original
    h.clock.advance(7200)
    finish(h)
    assert remote_files(h, 'Show') == ([] if case == 'whole_folder' else ['keep.mkv'])


def test_failed_delete_of_an_unlisted_copy_is_retried(harness):
    """传完很久仍没出现在 115 列表里的副本，按 id 删除时网络失败一次：再试，不当作已经删掉。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    h.engine.run_b()
    h.clock.advance(LATE_COPY + 60)
    remove(h, 'Show/a.mkv')
    h.clock.advance(DELETE_QUIET + 1)
    original, h.remote.delete = h.remote.delete, lambda *args: False
    h.engine.run_b()
    h.remote.delete = original
    h.clock.advance(120)
    finish(h)
    assert not h.remote.hidden and h.asset('Show/a.mkv') is None


@pytest.mark.parametrize('deleted', [True, False])
def test_lost_second_upload_is_remembered(harness, deleted):
    """第一次上传一直没列出、确认窗口过后重传，结果又丢了：源文件被删时两份都清掉，还在时只留一份。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    h.engine.run_b()
    h.clock.advance(3600)
    during_upload(h, 'a.mkv', lambda: None, 'lost')
    h.engine.run_b()
    h.remote.lag = False
    assert len(h.remote.hidden) == 2
    if deleted:
        remove(h, 'Show/a.mkv')
        finish(h)
        h.remote.reveal()
    else:
        first, h.remote.hidden = h.remote.hidden[0], h.remote.hidden[1:]
        h.remote.dirs[first[0]]['entries'].append(first[1])
        h.clock.advance(3600)
        h.engine.run_b()
        h.remote.reveal()
    snapshots(h)
    assert remote_files(h, 'Show') == (['keep.mkv'] if deleted else ['a.mkv', 'keep.mkv'])


def test_old_copy_known_only_by_id_is_cleaned_up_after_failed_replacement(harness):
    """已同步的文件删除后、115 还没删就放入新版本：旧副本没删成、源文件又被删，旧副本照样清掉。"""
    h = workbench(harness, ('Show/keep.mkv', 'Show/a.mkv'))
    remove(h, 'Show/a.mkv')
    h.write('Show/a.mkv', b'new version')
    h.settle()
    original, h.remote.delete = h.remote.delete, lambda *args: False
    h.engine.run_b()
    h.remote.delete = original
    remove(h, 'Show/a.mkv')
    finish(h)
    assert remote_files(h, 'Show') == ['keep.mkv']


def test_old_content_never_stands_in_for_the_new_version(harness):
    """旧版本上传丢了结果，换成同样大小的新版本并已传完：旧的那份先列出来时不认领，最后留下的是新版本。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: None, 'lost')
    h.engine.run_b()
    old = h.remote.hidden[0]
    h.write('Show/a.mkv', b'DATA', mtime=1700000500)
    h.settle()
    h.engine.run_b()
    new = h.asset('Show/a.mkv')['b_pending']['fileid']
    h.remote.hidden.remove(old)
    h.remote.dirs[old[0]]['entries'].append(old[1])
    h.clock.advance(120)
    h.engine.run_b()
    h.remote.reveal()
    h.clock.advance(1200)
    h.engine.run_b()
    snapshots(h)
    assert [c['fileid'] for c in h.remote.copies('/media/tv/Show/a.mkv')] == [new]


def test_small_files_continue_while_a_big_upload_delays_the_deletion(harness, monkeypatch):
    """大文件传输途中有删除到期：空闲的那一路继续传小文件，不再开始新的大文件；大文件传完就轮到删除。"""
    monkeypatch.setattr(engine_module, 'SMALL_UPLOAD', 100)
    h = workbench(harness, ('Gone/a.mkv',))
    h.config.__dict__['upload_workers'] = 2
    for name in ('Big/1.mkv', 'Big/2.mkv', 'Big/3.mkv'):
        h.write(name, b'v' * 200)
    add(h, 'Big/x.nfo')
    due, done, original = threading.Event(), threading.Event(), h.remote.upload

    def upload(folder, local, name):
        """第一个大文件传输途中：删除到期，又有小文件入库；等小文件传完才结束。"""
        if name == 'x.nfo':
            assert due.wait(10)
        if name == '1.mkv':
            remove(h, 'Gone')
            h.write('New/late.nfo', b'meta')
            h.rescan('New')
            h.clock.advance(DELETE_QUIET + 1)
            due.set()
            assert done.wait(10)
        item = original(folder, local, name)
        if name == 'late.nfo':
            done.set()
        return item
    h.remote.upload = upload
    assert h.engine.run_b()
    assert sorted(call[2] for call in ops(h, 'upload')) == ['1.mkv', 'late.nfo', 'x.nfo']
    h.engine.run_b()
    assert remote_files(h, 'Gone') == [] and len(remote_files(h, 'Big')) == 4


def test_only_an_old_version_left_is_replaced_not_marked_synced(harness):
    """旧版本迟到、新版本已从 115 删掉、旧版本没删成，源文件又原样放回：重新上传新版本，不把旧版本当作已同步。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    during_upload(h, 'a.mkv', lambda: None, 'lost')
    h.engine.run_b()
    h.remote.lag = False
    path = h.write('Show/a.mkv', b'new version', mtime=1700000500)
    h.settle()
    h.engine.run_b()
    h.remote.reveal()
    new, original = h.asset('Show/a.mkv')['b_fileid'], h.remote.delete
    path.rename(h.a / 'aside')
    h.rescan('Show')
    h.clock.advance(DELETE_QUIET + 1)
    h.remote.delete = lambda target, fileid: fileid == new and original(target, fileid)
    h.engine.run_b()
    h.remote.delete = original
    (h.a / 'aside').rename(path)
    h.settle()
    h.engine.run_b()
    h.clock.advance(3600)
    h.engine.run_b()
    assert h.asset('Show/a.mkv')['b_state'] == 'synced'
    assert [c['size'] for c in h.remote.copies('/media/tv/Show/a.mkv')] == [11]


def test_touching_the_source_does_not_widen_what_is_claimed(harness):
    """有人放了同名同大小的一份之后，源文件只是属性被碰了一下，再被删除：别人那份不删。"""
    h = workbench(harness, ('Show/keep.mkv',))
    lose_first_upload(h)
    h.remote.hidden = []
    h.clock.advance(1800)
    foreign = h.remote.put('/media/tv/Show/a.mkv', 4, mtime=h.clock())['fileid']
    h.engine.hint(str(h.a / 'Show/a.mkv'))
    h.clock.advance(600)
    h.engine.tick()
    remove(h, 'Show/a.mkv')
    finish(h)
    assert [c['fileid'] for c in h.remote.copies('/media/tv/Show/a.mkv')] == [foreign]


def test_lost_copy_is_remembered_when_the_synced_one_is_removed_elsewhere(harness):
    """丢过结果的文件，115 上那份被外部删除后补传，迟到的副本这时才出现：仍只留一份。"""
    h = workbench(harness, ('Show/keep.mkv',))
    lose_first_upload(h)
    h.remote.delete('/media/tv/Show/a.mkv', h.asset('Show/a.mkv')['b_fileid'])
    h.clock.advance(60)
    h.engine.index_once(force=True)
    assert h.asset('Show/a.mkv')['b_note'] == 'missing_on_115'
    h.engine.run_b()
    h.remote.reveal()
    snapshots(h)
    assert remote_files(h, 'Show') == ['a.mkv', 'keep.mkv'] and h.asset('Show/a.mkv')['b_state'] == 'synced'


def test_undeletable_unlisted_copy_is_left_to_the_snapshot(harness):
    """始终没列出的副本按 id 怎么都删不成：不再一直重试，留到它出现在快照里时删除。"""
    h = workbench(harness, ('Show/keep.mkv',))
    add(h, 'Show/a.mkv')
    h.remote.lag = True
    h.engine.run_b()
    h.clock.advance(LATE_COPY + 60)
    remove(h, 'Show/a.mkv')
    original, h.remote.delete = h.remote.delete, lambda *args: False
    for _ in range(5):
        h.clock.advance(600)
        h.engine.run_b()
    h.remote.delete = original
    assert h.asset('Show/a.mkv')['b_state'] == 'deleted' and not h.engine.notifier.items.get('failed')
    h.remote.reveal()
    snapshots(h)
    assert remote_files(h, 'Show') == ['keep.mkv'] and h.asset('Show/a.mkv') is None
