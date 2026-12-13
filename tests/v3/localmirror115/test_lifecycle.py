"""插件生命周期中不易一眼看出的问题：自有表被删后自动重建、停止后旧引擎不再读写数据库、各代引擎不并发上传、
同一进程内重载接上冷却与短暂重启判断（换进程不接）、115账号的识别与换号（升级、保存设置、MoviePilot 升级后
账号 ID 变化都不误判）。"""
import dataclasses
import sys
import threading
import types

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from .conftest import HostPluginBase, HostStorageHelper
from app.plugins.localmirror115 import LocalMirror115, process_token
from app.plugins.localmirror115.adapters import RateLimiter, Stopped
from app.plugins.localmirror115.config import Config
from app.plugins.localmirror115.engine import new_runtime
from app.plugins.localmirror115.persistence import Asset, Pending, Repository
from app.plugins.localmirror115.remote_index import RemoteIndex, Snapshot

MAPPING = 'tv#/media/tv#/115/tv#/strm/tv'
FIRST = types.SimpleNamespace(id='storage-a', type='u115', name='主号')
SECOND = types.SimpleNamespace(id='storage-b', type='u115', name='副号')


@pytest.fixture(autouse=True)
def fresh_store():
    """每个测试都从空的插件数据和默认的存储设置开始。"""
    storages = HostStorageHelper.storages
    HostPluginBase.stores.clear()
    yield
    HostPluginBase.stores.clear()
    HostStorageHelper.storages = storages


def test_missing_tables_are_recreated(tmp_path):
    """MoviePilot 在 init_plugin 之后才建表、保存配置时也不建表：自有库被清空后，插件建仓库时要自己把表建好。"""
    engine = create_engine('sqlite:///%s' % (tmp_path / 'plugin.db'))
    Repository(sessionmaker(bind=engine), {'tv': 'r'}, engine=engine)
    assert {Asset.__tablename__, Pending.__tablename__} <= set(inspect(engine).get_table_names())


def test_closed_repository_stops_late_writes(tmp_path):
    """停止后 MoviePilot 可能释放或删除插件数据库：还没退出的上传线程传完后再读写，按“正在停止”收尾，不碰数据库。"""
    engine = create_engine('sqlite:///%s' % (tmp_path / 'plugin.db'))
    repository = Repository(sessionmaker(bind=engine), {'tv': 'r'}, engine=engine)
    repository.close()
    with pytest.raises(Stopped):
        with repository.transaction():
            pass
    with pytest.raises(Stopped):
        with repository.reading():
            pass


def test_engines_of_the_same_data_dir_never_upload_together(tmp_path):
    """重载后的新实例有自己的运行状态，但和上一代共用数据目录里的文件锁：上一代的上传没传完，新引擎就等着。"""
    old, new = new_runtime(tmp_path), new_runtime(tmp_path)
    entered = threading.Event()

    def take():
        with new.b_lock:
            entered.set()
    with old.b_lock:
        waiting = threading.Thread(target=take)
        waiting.start()
        assert not entered.wait(0.3)
    assert entered.wait(2)
    waiting.join()


class Engine:
    """同步引擎替身：记录是否已停止、仓库是否已关闭。"""

    def __init__(self):
        """初始化。"""
        self.stopped = False
        self.repository = types.SimpleNamespace(closed=False, close=lambda: setattr(self.repository, 'closed', True))

    def stop(self):
        """停止。"""
        self.stopped = True
        return True


def test_reload_carries_cooldown_only_within_the_same_process():
    """同一进程内重载：新实例接上冷却和停止时间；进程换了（MoviePilot 重启）就不接，和以前一样从头开始。"""
    old = LocalMirror115()
    old._runtime = old._restore_runtime()
    limiter = old._runtime.limiter = RateLimiter(qps=0, failure_threshold=1, cooldown_base=300)
    limiter.failure()
    old._runtime.stopped_at = 123.0
    engine = old._engine = Engine()
    old.stop_service()
    assert engine.stopped and engine.repository.closed
    new = LocalMirror115()
    runtime = new._restore_runtime()
    assert runtime.stopped_at == 123.0 and runtime.limiter.state()['cooldown_seconds'] > 250
    assert new.get_data('runtime_carry') is None  # 只用一次
    old.stop_service()
    new.save_data('runtime_carry', dict(new.get_data('runtime_carry'), process=process_token() + 'x'))
    other = LocalMirror115()._restore_runtime()
    assert other.stopped_at is None and other.limiter is None


def _plugin(storage='', cookie=''):
    """配置好映射与上传的插件实例（不启动引擎）。"""
    plugin = LocalMirror115()
    plugin._config = plugin._parse({'enabled': True, 'mappings': MAPPING, 'upload_enabled': True,
                                    'storage_115': storage, 'p115_cookie': cookie})
    plugin._warning = ''
    return plugin


def test_account_choice_keeps_sync_records_unless_the_account_really_changes():
    """升级前没选过账号、保存设置后选中同一个账号、MoviePilot 升级后同一账号从类型名 u115 换成实例 ID：
    都还是原来那个账号，115同步记录的版本不变（不用重新核对）；真换了账号才失效。"""
    legacy_revision = Config.parse({'mappings': MAPPING}).revision_b
    HostStorageHelper.storages = [types.SimpleNamespace(id=None, type='u115', name='115网盘')]  # 旧版 MoviePilot
    plugin = _plugin()
    assert plugin._account() == ('u115', '115网盘') and plugin._config.revision_b == legacy_revision
    HostStorageHelper.storages = [FIRST, SECOND]  # MoviePilot 升级后有了实例 ID
    for choice in ('u115', '', 'storage-a'):
        plugin = _plugin(choice)
        assert plugin._account() == ('storage-a', '主号') and plugin._config.revision_b == legacy_revision
    plugin = _plugin('storage-b')
    assert plugin._account() == ('storage-b', '副号') and plugin._config.revision_b != legacy_revision
    HostStorageHelper.storages = [FIRST]
    plugin = _plugin('storage-b')
    assert plugin._account() is None and '不存在' in plugin._problem  # 选的账号被删了：不启动，不会悄悄换号


def test_cookie_of_the_previous_account_is_not_used():
    """Cookie 属于填写时的那个账号：换了账号却没换 Cookie，不能再用它导出目录树、批量删除（会落到原账号上）；
    填了新账号的 Cookie 才恢复，再换回原账号时又不能用。"""
    HostStorageHelper.storages = [FIRST, SECOND]
    plugin = _plugin('storage-a', 'A')
    plugin._account()
    assert plugin._config.p115_cookie == 'A' and not plugin._warning
    plugin = _plugin('storage-b', 'A')
    plugin._account()
    assert plugin._config.p115_cookie == '' and '副号' in plugin._warning
    plugin = _plugin('storage-b', 'B')
    plugin._account()
    assert plugin._config.p115_cookie == 'B' and not plugin._warning
    plugin = _plugin('storage-a', 'B')
    plugin._account()
    assert plugin._config.p115_cookie == ''


def test_copy_only_config_keeps_the_account_generation(tmp_path, monkeypatch):
    """只复制到 STRM 目录时用不到115账号，但仍要带上记着的账号代数：否则换过账号的用户一保存这种设置，
    115同步记录的版本对不上，记录全部作废。"""
    engine = create_engine('sqlite:///%s' % (tmp_path / 'plugin.db'))
    monkeypatch.setattr(HostPluginBase, 'database', types.SimpleNamespace(session=sessionmaker(bind=engine),
                                                                          engine=engine))
    monkeypatch.setattr(HostPluginBase, 'data_path', str(tmp_path))
    plugin = LocalMirror115()
    plugin.save_data('b_account', {'id': 'storage-b', 'generation': 2})
    plugin.init_plugin({'enabled': True, 'mode': 'sync', 'mappings': MAPPING, 'copy_enabled': True})
    try:
        assert not plugin._problem and plugin._config.b_generation == 2
        assert plugin._repository.revision_b == plugin._config.revision_b
    finally:
        plugin.stop_service()


def test_snapshot_of_another_account_is_not_reused(tmp_path):
    """没记账号代数的旧快照属于第 0 代：换账号后不能拿来判断115上有什么。"""
    config = Config.parse({'mappings': MAPPING})
    mapping = config.mappings[0]
    RemoteIndex(config, None, tmp_path, RateLimiter(qps=0))._save(mapping, Snapshot('tree', 'tree', 1, 1, {'a': None}))
    assert mapping.key in _loaded(config, tmp_path)
    assert mapping.key not in _loaded(dataclasses.replace(config, b_generation=1), tmp_path)


def _loaded(config, data_path):
    """按 config 加载数据目录里的快照，返回加载到的映射。"""
    index = RemoteIndex(config, None, data_path, RateLimiter(qps=0))
    index._ensure_loaded()
    return index.snapshots


def test_upgrade_from_102_takes_over_its_runtime(tmp_path, monkeypatch):
    """从 1.0.2 热升级：新实例接上旧版进程级状态里的冷却与本轮汇总，并和旧版还没传完的上传共用工作锁。
    旧版的限速器没有 export、通知状态缺新字段，接过来后停止时照样能保存运行状态。"""
    import time as clock
    old_lock = threading.Lock()
    old_limiter = types.SimpleNamespace(  # 1.0.2 的限速器：字段相同，没有 export / restore
        lock=threading.Lock(), clock=clock.monotonic, cooldown_until=clock.monotonic() + 600, cooldowns=2,
        calls=40, failures=[clock.monotonic() - 5], last_failure_at=clock.monotonic() - 5)
    old_notes = {'lock': threading.RLock(), 'counts': {'uploaded': 3}, 'items': {}, 'first_at': 1.0, 'last_at': 2.0,
                 'idle_since': None, 'started_at': 1.0, 'last_alert': {}, 'active': 0, 'generation': 0,
                 'owner': None, 'sending': False, 'retry_at': 0, 'alerts': [], 'resolved': set(),
                 'failed_more': 0, 'probe_at': 0}
    holder = types.SimpleNamespace(instances={str(tmp_path): types.SimpleNamespace(
        b_lock=old_lock, c_lock=threading.Lock(), export_lock=threading.Lock(), limiter=old_limiter,
        stopped_at=9.0)}, notifications={str(tmp_path): old_notes})
    monkeypatch.setitem(sys.modules, '_localmirror115_runtime', holder)
    monkeypatch.setattr(HostPluginBase, 'data_path', str(tmp_path))
    plugin = LocalMirror115()
    runtime = plugin._runtime = plugin._restore_runtime()
    assert runtime.stopped_at == 9.0 and runtime.notifications is old_notes
    assert runtime.limiter.state()['cooldown_seconds'] > 550 and runtime.limiter.cooldowns == 2
    with old_lock:
        assert not runtime.b_lock.local.acquire(timeout=0.1)
    plugin._save_runtime()
    carried = plugin.get_data('runtime_carry')
    assert carried['limiter']['cooldown_left'] > 550 and carried['notifications']['counts'] == {'uploaded': 3}
