"""加固测试：快照与删除、短暂重载、遍历期间新增的文件、视频后缀变化、工作队列停放、事务回滚、STRM 校验摘要、计划复查与批量写回。"""
import pytest
from sqlalchemy import text

from .conftest import deleting
from app.plugins.localmirror115.config import Config
from app.plugins.localmirror115.engine import SyncEngine, instance_state
from app.plugins.localmirror115.persistence import PARKED, Asset


def test_deleted_file_is_not_adopted_from_the_saved_snapshot_after_restart(harness):
    """插件删除 115 副本后，重启加载的旧快照不能把同名新文件认领为“115已有”。"""
    h = harness(**deleting())
    h.write('S/keep.nfo', b'keep')
    h.write('S/e.nfo', b'old')
    h.settle()
    h.run()
    (h.a / 'S' / 'e.nfo').unlink()
    h.settle()
    h.run()
    assert h.remote.copies('/media/tv/S/e.nfo') == []
    h.engine.index.flush()
    restarted = SyncEngine(h.config, h.repo, h.remote, str(h.q.parent / 'data'), h.clock)
    assert not restarted.index.snapshot(h.config.mappings[0]).has('S/e.nfo')


def test_failed_scan_is_not_reused_after_a_short_reload(harness):
    """全量扫描失败的映射在短暂重载后仍要重新扫描，不能沿用旧基准而恢复删除。"""
    h = harness()
    h.write('S/e.nfo', b'x')
    h.engine.scan_once()
    assert 'tv' in h.engine.scan_record['scans']
    h.engine.fs.scan = lambda *a, **k: (_ for _ in ()).throw(OSError('unreadable'))
    h.engine.scan_once()
    assert 'tv' not in h.engine.scan_record['scans']


def test_only_an_in_process_reload_skips_the_startup_scan(harness):
    """沿用上次扫描只适用于同一进程内的重载；没有进程内停止记录（MP 整体重启）时照常扫描。"""
    h = harness()
    h.write('S/e.nfo', b'x')
    h.engine.scan_once()
    data = str(h.q.parent / 'data')
    state = instance_state(data)
    state.stopped_at = None
    assert SyncEngine(h.config, h.repo, h.remote, data, h.clock)._resumable() == set()
    state.stopped_at = h.clock()
    assert SyncEngine(h.config, h.repo, h.remote, data, h.clock)._resumable() == {'tv'}


def test_files_added_during_a_long_walk_are_not_counted_as_gone(harness):
    """遍历期间新增并已稳定的文件不在清单中，不能被当成消失。"""
    h = harness()
    h.write('S/old.nfo', b'x')
    h.settle()
    real_scan = h.engine.fs.scan

    def scan_while_a_file_settles(*args, **kwargs):
        """模拟遍历期间有新文件被监控发现并已稳定入库。"""
        manifest = real_scan(*args, **kwargs)
        h.write('S/new.nfo', b'y')
        h.engine.hint(str(h.a / 'S' / 'new.nfo'))
        h.clock.advance(2)
        h.engine.tick()
        return manifest
    h.engine.fs.scan = scan_while_a_file_settles
    h.engine.scan_once()
    assert h.engine.status['roots']['tv'] == 'ready'
    assert h.asset('S/new.nfo')['a_state'] == 'present'


def test_changing_video_extensions_reclassifies_known_files(harness, tmp_path):
    """视频后缀设置变化后，已有记录在下次扫描时重新分类。"""
    h = harness()
    h.write('S/a.mka', b'audio')
    h.settle()
    assert h.asset('S/a.mka')['kind'] == 'meta'
    raw = {'mappings': 'tv#%s#/media/tv#%s' % (h.a, h.c), 'api_qps': 20, 'compare_mode': 'detail',
           'video_extensions': 'mkv,mka', 'settle_seconds': 1}
    config = Config.parse(raw)
    engine = SyncEngine(config, h.repo, h.remote, str(tmp_path / 'data2'), h.clock)
    engine.scan_once()
    h.clock.advance(2)
    engine.tick()
    assert h.asset('S/a.mka')['kind'] == 'video'


def test_synced_rows_are_parked_out_of_the_work_queue(harness):
    """已同步的行停放到 PARKED，工作队列查询只扫描真正待处理的行；文件变化后重新进入队列。"""
    h = harness()
    h.write('S/e.nfo', b'x')
    h.settle()
    h.run()
    row = h.asset('S/e.nfo')
    assert row['b_next'] == PARKED and row['c_next'] == PARKED
    h.write('S/e.nfo', b'changed', mtime=1700000999)
    h.settle()
    assert h.asset('S/e.nfo')['b_next'] < PARKED
    with h.repo.transaction() as s:
        plan = ' '.join(str(r) for r in s.execute(text(
            'EXPLAIN QUERY PLAN SELECT id FROM lm115_asset_v1 WHERE b_next <= 1 ORDER BY b_next, id')))
    assert 'ix_lm115_asset_v1_b_next' in plan


def test_transaction_rolls_back_on_error(harness):
    """事务内出错时整体回滚，不留下部分写入。"""
    h = harness()
    h.write('S/e.nfo', b'x')
    h.settle()
    asset = h.asset('S/e.nfo')
    with pytest.raises(RuntimeError):
        with h.repo.transaction() as s:
            s.get(Asset, asset['id']).b_note = 'half-written'
            raise RuntimeError('boom')
    assert h.asset('S/e.nfo')['b_note'] != 'half-written'


def test_strm_copy_records_the_digest_computed_while_verifying(harness):
    """STRM 复制时校验顺带算出的 SHA-256 与文件实际内容一致（之后据此判断文件是否被他人改过）。"""
    from app.plugins.localmirror115.filesystem import sha256
    h = harness()
    h.write('S/e.nfo', b'metadata')
    h.settle()
    h.run()
    assert h.asset('S/e.nfo')['c_written']['sha256'] == sha256(h.c / 'S' / 'e.nfo')


def test_short_reload_with_an_emptied_database_scans_again(harness):
    """短暂重载时数据库已被清空（如重置插件数据），不能沿用上次扫描，必须重新扫描。"""
    from sqlalchemy import delete
    from app.plugins.localmirror115.persistence import Asset, Pending
    h = harness()
    h.write('S/e.nfo', b'x')
    h.engine.scan_once()
    data = str(h.q.parent / 'data')
    instance_state(data).stopped_at = h.clock()
    assert SyncEngine(h.config, h.repo, h.remote, data, h.clock)._resumable() == {'tv'}
    with h.repo.transaction() as s:
        s.execute(delete(Asset))
        s.execute(delete(Pending))
    assert SyncEngine(h.config, h.repo, h.remote, data, h.clock)._resumable() == set()


def test_unchanged_plans_are_not_rechecked_every_scan_interval(harness):
    """未变化的计划结果不会每个扫描周期都复查，配置变更时立即复查。"""
    h = harness(mode='dry_run')         # 演练模式：所有结果都停留在计划状态
    h.write('S/e.nfo', b'x')
    h.settle()
    h.run()
    row = h.asset('S/e.nfo')
    assert row['c_state'] == 'planned' and row['c_next'] - h.clock() > 3600 * 23
    h.repo.wake_planned()               # 配置变更时仍会立即复查
    assert h.asset('S/e.nfo')['c_next'] == 0


def test_bulk_record_skips_rows_changed_meanwhile(harness):
    """批量写回时跳过期间已变化的记录。"""
    h = harness(mode='dry_run')
    h.write('S/a.nfo', b'x')
    h.write('S/b.nfo', b'x')
    h.settle()
    a, b = h.asset('S/a.nfo'), h.asset('S/b.nfo')
    h.write('S/b.nfo', b'changed!')          # b 的源文件版本在批量写回前已变化
    h.clock.advance(10)
    h.engine.scan_once()
    h.clock.advance(10)
    h.engine.tick()
    assert h.asset('S/b.nfo')['a_fp'] != b['a_fp']
    ok = h.repo.record_many('c', [(a, {'c_note': 'batch'}), (b, {'c_note': 'batch'})])
    assert ok == [True, False]
    assert h.asset('S/a.nfo')['c_note'] == 'batch' and h.asset('S/b.nfo')['c_note'] != 'batch'
