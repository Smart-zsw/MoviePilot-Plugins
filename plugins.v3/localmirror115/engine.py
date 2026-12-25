"""镜像引擎：A -> B（上传到 115）与 A -> C（非视频文件按字节复制）。

A 只读不写；C 中的 STRM 由其他工具生成，本引擎不触碰。每个动作前后都重新核对 A 的指纹，过时即丢弃。
"""
from pathlib import Path, PurePosixPath
import collections
import contextlib
import dataclasses
from functools import wraps
import copy
import json
import os
import re
import threading
import time
import types

try:
    import fcntl
except ImportError:  # 非 Linux/macOS：退回进程内的线程锁
    fcntl = None

from .adapters import (CookieDeleter, RemoteUnknown, RemoteConflict, RateLimiter, Stopped, describe,
                       tree_export_available)
from .remote_index import RemoteIndex
from .upload_queue import UploadQueue
from .directory_delete import process_deleted_directories
from .notify import Notifier, new_state
from .filesystem import ReadOnlyFilesystem, LocalOutput, Observation, OutputError, is_network_fs, mount_types
from .persistence import (FINAL, b_unseen, claimed, lost_note, lost_sizes, owned_ids, stable, unanswered,
                          upload_marker)
from .log import (logger, fmt, where, size_text, note_label, error_detail, duration_text, took_text, mappings_text,
                  MODE_LABEL, TARGET_LABEL, TARGET_PLACE)


class DataLock:
    """数据目录里的文件锁（flock）：同一数据目录下的各代引擎——包括插件重载后新实例的引擎——不会同时持有。
    插件停止时上传无法中断，新引擎要等上一代把正在传的文件传完，不能并发上传、复制或导出目录树。
    没有数据目录或系统不支持 flock 时只在本对象内互斥。"""

    def __init__(self, path=None, legacy=None):
        """path 为锁文件路径；legacy 是 1.0.2 放在进程级对象里的同名线程锁（从它升级时一并持有）。"""
        self.path = Path(path) if path else None
        self.local = legacy or threading.Lock()
        self.fd = None

    def __enter__(self):
        """取得锁（会一直等到上一代引擎释放）。"""
        self.local.acquire()
        if self.path is None or fcntl is None:
            return self
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT, 0o600)
        except OSError:
            return self  # 数据目录写不了：只在本对象内互斥
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
        except OSError:
            os.close(fd)
            return self
        self.fd = fd
        return self

    def __exit__(self, *exc):
        """释放锁。"""
        fd, self.fd = self.fd, None
        try:
            if fd is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                finally:
                    os.close(fd)
        finally:
            self.local.release()


def new_runtime(data_path=None, legacy=None):
    """插件实例持有、各代引擎共用的运行状态：保存配置会换一个新引擎，这些要接着用。
    工作锁（数据目录里的文件锁）让新引擎等上一代还没传完的文件，不并发上传、复制或导出目录树；
    限速器保留使保存配置不会清零风控冷却；stopped_at 是上一代引擎停止的时间（判断短暂重启）；
    notifications 是本轮还没发出的汇总。插件重载会换插件实例：由插件入口在停止时导出、启动时恢复（只限同一进程）。
    legacy 是从 1.0.2 升级时它留下的进程级状态，工作锁一并持有。"""
    base = Path(data_path) if data_path else None
    olds = getattr(legacy, 'locks', {})
    lock = lambda name: DataLock(base / ('.%s.lock' % name) if base else None, olds.get(name))  # noqa: E731
    return types.SimpleNamespace(b_lock=lock('upload'), c_lock=lock('copy'), export_lock=lock('export'),
                                 limiter=None, stopped_at=None, notifications=new_state())


def _activity(method):
    """装饰器：在通知器的活动区间内执行被装饰的方法。"""
    @wraps(method)
    def guarded(self, *args, **kwargs):
        """在 notifier.activity() 上下文中调用原方法。"""
        with self.notifier.activity():
            return method(self, *args, **kwargs)
    return guarded


MTIME_TOLERANCE = 120   # 认领已有文件时，A 的 mtime 与 115 上传时间允许相差的秒数
LISTING_TTL = 120
FRESH = 30              # 同一批次内复用 115 目录列表的最长秒数
DEFER = 30
BATCH = 1000
SHORT_RESTART = 600     # 在此秒数内重启则沿用上次全量扫描结果
HEARTBEAT = 30          # 扫描记录心跳写入间隔秒数
WORK_BATCH = 1000       # 工作线程每次从队列取出的文件数
PLANNED_RECHECK = 86400  # 未变化的计划（试运行、开关关闭）两次复查之间的秒数
RATE_WINDOW = 120  # 估算实时速度/剩余时间所用的已完成工作时间窗口（秒）
MAX_UNCONFIRMED_UPLOADS = 3
MAX_HIDDEN_DELETES = 3   # 已知 id、始终没出现在列表里的副本，按 id 删除不成功时最多试几次
NO_OP_PLANS = ('would_adopt_existing', 'would_adopt_identical', 'would_reconfirm_existing')  # 计划中目标已有相同文件
AUDIT_SUSPECT = 500     # 快照核对中已同步却不在快照里的文件超过此数，视快照可疑，不据此重传
BIG_UPLOAD = 1 << 30     # 不小于此大小（1 GB）的文件开始上传时也记一笔，便于看出哪些大文件正在上传
BIG_BATCH = 20           # 一次稳定这么多文件（大批入库）时记一笔“发现”；零散的新增由每个文件的结果体现
NETWORK_SETTLE = 60      # 网络盘的最短稳定观察秒数：属性有缓存，太短可能把写了一半的文件当成稳定
CLOCK_JUMP = 300         # 系统时钟与单调时钟偏差超过此秒数视为时钟跳变
CLOCK_HOLD = 600         # 时钟跳变后暂停删除的秒数
WATCH_RETRY_MAX = 600    # 实时监控出错后重试的最长间隔秒数
SCAN_RETRY = 600        # 全量扫描未完成时，隔多少秒自动重新扫描（只读本地，不访问115）
DELETE_QUIET = 30       # 本地连续删除停下这么多秒后，再合并删除115上的对应文件
SMALL_UPLOAD = 10 << 20  # 小于此大小（10 MB）的算小文件，见 is_small
CONFIRM_BATCH = 20      # 攒够这么多个就确认
CONFIRM_WAIT = 10       # 最早的一个等了这么多秒也确认
LATE_COPY = 120         # 上传发出后这么多秒内，115列表里没有也可能只是索引还没跟上，删除时要再确认一次
LEFTOVER_KEEP = 3600    # 删除后至少隔这么多秒的快照里仍没有出现，才不再跟踪可能迟到的上传副本
SEASON_DIR = re.compile(r'(?i)season\b.*|s\d{1,3}|specials?|第.{1,4}季')  # 剧目录下的季目录
DELETE_QUIET_MAX = 300  # 本地一直在删除时，单个文件最多等待的秒数


def encodable(relative):
    """文件名能否编码为 UTF-8（含无法解码字节的名称无法写入数据库，跳过）。"""
    try:
        relative.encode('utf-8')
    except UnicodeEncodeError:
        return False
    return True


def is_small(asset):
    """是否小文件（nfo、图片、字幕）：上传后攒一批再确认，多路上传时有一路优先传它们。"""
    return asset['a_fp'].get('size', 0) < SMALL_UPLOAD


def backoff(attempts):
    """按失败次数返回指数退避的重试等待秒数（30 秒起，最长 1 小时）。"""
    return min(3600.0, 30.0 * (2 ** min(attempts, 7)))


class SyncEngine:
    """同步引擎：接收 A 的变化，稳定后分别驱动 B（115 上传/删除）和 C（非视频文件复制/删除）。"""
    UNPLANNED_SETTINGS = frozenset({'p115_cookie', 'storage_115', 'b_generation'})

    def __init__(self, config, repository, remote=None, data_path=None, clock=time.time, notifier=None, runtime=None):
        """初始化引擎状态、限流器、115 快照索引和输出目录，并绑定各源根目录。"""
        self.config, self.repository = config, repository
        self.notifier = notifier or Notifier()
        self.remote = remote
        self.clock = clock
        # 时钟跳变检测用的单调时钟；测试注入的假时钟同时充当单调时钟
        self.monotonic = time.monotonic if clock is time.time else clock
        self.clock_mark = (self.clock(), self.monotonic())
        self.clock_hold_until = 0.0
        self.runtime = runtime or new_runtime(data_path)
        self.fs = ReadOnlyFilesystem(config.follow_symlinks)
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.b_wake = threading.Event()
        self.c_wake = threading.Event()
        self.scan_requested = threading.Event()
        self.full_scan = False
        self.scan_keys = None   # 待执行的全量扫描覆盖的映射；None 表示全部
        self.data_path = Path(data_path) if data_path else None
        self.scan_record = self._load_record()
        self.subtree_lock = threading.Lock()
        self.subtrees = set()   # 等待局部扫描的（映射 key，相对目录）
        self.threads = []
        self.listings = {}        # 115目录 -> (列出时间, 列表, 之后上传过的文件名)：对其他文件名，这份列表仍然有效
        self.listing_writes = {}  # 115目录 -> (依次写过的文件名, 最后写入时间)；文件名为 None 表示整个目录作废
        self.listing_lock = threading.Lock()  # 上面两项由多个上传线程同时更新
        self.unconfirmed = []     # [(上传完成时间, 条目)]：已上传、等着凑一批确认的小文件
        self.confirming = set()   # 上面这些和正在确认的条目 id：确认完之前不能再被取出来处理
        self.confirm_lock = threading.Lock()
        self.busy = {'b': [], 'c': []}  # 正在处理的文件（并发上传时不止一个）
        self.unchanged_lock = threading.Lock()
        self.listing_cleanup_at = 0.0
        self.scan_retry = {}    # 映射 key -> 全量扫描未完成后自动重扫的时间
        self.device_warned = {}  # 映射 key -> 上次提醒的“所在磁盘似乎掉线”的文件数
        self.remounted = set()  # 根目录刚重新挂载、尚待扫描核对的映射
        self.watchers = {}      # 映射 key -> 监控线程（同一映射只保留一个）
        fstypes = mount_types([m.source for m in config.mappings])
        self.fstype = {m.key: fstypes[m.source] for m in config.mappings}  # 本地目录所在挂载的类型
        self.settle = {m.key: max(config.settle_seconds, NETWORK_SETTLE) if is_network_fs(self.fstype[m.key])
                       else config.settle_seconds for m in config.mappings}  # 各映射的稳定观察秒数：网络盘更长
        self.unchanged = collections.Counter()  # (目标, 映射, 说明) -> 本批无需实际操作的文件数，批末汇总成一条日志
        self.vanishing = {}  # (映射 key, 剧或电影的目录) -> (这阵连续删除开始的时间, 最近一次)
        self.last_absence = {}  # 映射 key -> 最近一次确认有文件消失的时间
        self.quieting = set()   # 正在等待本地删除停下的映射
        self.status_lock = threading.RLock()
        self.status = {'mode': config.mode, 'running': False, 'watchers': {}, 'roots': {}, 'root_detail': {},
                       'last_error': None, 'b_busy': None, 'c_busy': None, 'settle': self.settle,
                       'scan': None, 'last_scan_info': None,
                       'switches': {k: getattr(config, k) for k in (  # 状态页“运行状态”显示的开关
                           'upload_enabled', 'copy_enabled', 'delete_enabled', 'scan_enabled')}}
        self.mapping_by_id = {m.key: m for m in config.mappings}
        self.done_times = {'b': collections.deque(maxlen=2000), 'c': collections.deque(maxlen=2000)}
        limits = (config.api_qps, config.failure_threshold, config.cooldown_base_seconds,
                  config.cooldown_max_seconds, self._cooldown)
        if self.runtime.limiter is None:
            self.runtime.limiter = RateLimiter(*limits[:4], on_cooldown=limits[4])
        else:
            self.runtime.limiter.configure(*limits)
        self.limiter = self.runtime.limiter
        if remote is not None:
            remote.limiter, remote.stop = self.limiter, self.stop_event
            # 有 Cookie 且装了 p115client 时，一轮中的删除合并为批量请求；否则逐个经 MP 删除
            remote.batch_delete = CookieDeleter(config.p115_cookie, self.limiter, self.stop_event) \
                if config.p115_cookie and tree_export_available() else None
        self.index = RemoteIndex(config, remote, data_path, self.limiter, clock, self.stop_event,
                                 export_lock=self.runtime.export_lock) if remote is not None else None
        self.prepared = threading.Event()
        self.index_requested = threading.Event()
        self.index_waiting = False  # 快照线程正等着当前这批 115 处理结束
        self.index_force = False
        self.remote_audit = {}
        self.preparing = False
        self.outputs = {m.key: LocalOutput(m.output, config.is_video)
                        for m in config.mappings}
        for m in config.mappings:
            try:
                self.fs.bind_root(m.source)
                # 删除前必须先由本引擎完成一次成功扫描。
                self.status['roots'][m.key] = 'awaiting_scan'
            except OSError as error:
                self._root(m.key, 'unavailable', str(error)[:200])
                logger.warning(fmt('启动', '[%s] 本地目录不可用' % m.key, error,
                                   '挂载后会自动接上', subject=m.source))

    def _cooldown(self, wait):
        """115 进入风控冷却时记录日志并发出冷却提醒。"""
        logger.warning(fmt('风控', '115连续请求失败，可能触发了风控', '暂停访问 %s后自动恢复' % duration_text(wait)))
        self.notifier.warning('cooldown', '115访问冷却',
                              '115同步暂停，元数据复制不受影响', '%s后自动重试' % duration_text(wait))

    def _bind_late(self, mapping):
        """启动时尚未挂载的根目录出现后再绑定，成功时返回 True。"""
        try:
            self.fs.bind_root(mapping.source)
        except OSError as error:
            self._root(mapping.key, 'unavailable', str(error)[:200])
            return False
        logger.info(fmt('启动', '[%s] 本地目录已可用' % mapping.key, subject=mapping.source))
        self._root(mapping.key, 'awaiting_scan')
        self._start_watcher(mapping)
        return True

    def _start_watcher(self, mapping):
        """引擎已启动时为该映射启动监控线程（已有在运行的则不重复启动）。"""
        current = self.watchers.get(mapping.key)
        if (self.threads and not self.stop_event.is_set()
                and (current is None or not current.is_alive())):
            thread = threading.Thread(target=self._watch, args=(mapping,), daemon=True, name='localmirror115')
            self.watchers[mapping.key] = thread
            self.threads.append(thread)
            thread.start()

    def _root(self, key, state, detail=None):
        """线程安全地更新某映射根目录的状态和详情。"""
        with self.status_lock:
            self.status['roots'][key] = state
            self.status['root_detail'][key] = note_label(detail) if detail else detail

    # ---- 变更接收 ---------------------------------------------------
    def hint(self, path, origin='filesystem'):
        """接收一个路径变化；路径属于某映射时返回 True。"""
        return self.hint_many([path], origin)[0]

    @_activity
    def hint_many(self, paths, origin='filesystem'):
        """接收一批路径变化：目录改为局部扫描，文件入队等待稳定（整批一次写入）；返回各路径是否属于某映射。"""
        if self.stop_event.is_set():
            return [False] * len(paths)
        batch, healthy = [], {}
        with self.fs.batch():
            results = [self._hint_one(Path(path), origin, batch, healthy) for path in paths]
        if batch:
            self.repository.enqueue_many(batch)
            for key, relative, observation, _, _ in batch:
                # 消失的路径仅当它曾是目录（有后代记录）时才扫描，避免为消失的普通文件安排空扫描。
                if (observation['status'] in ('missing_candidate', 'unknown')
                        and self.repository.has_descendants(key, relative)):
                    self.request_subtree(self.mapping_by_id[key], relative)
            self.wake.set()
        return results

    def _hint_one(self, path, origin, batch, healthy):
        """处理一个路径变化：目录安排局部扫描，文件的观测加入 batch；路径属于某映射时返回 True。
        healthy 为本批各映射源根是否健康的缓存：观测只是入队，稳定后 tick 还会再确认，不必逐个探测。"""
        if not path.is_absolute() or '..' in path.parts:
            return False
        for m in self.config.mappings:
            try:
                relative = path.relative_to(m.source).as_posix()
            except ValueError:
                continue
            if relative == '.':
                self.request_scan(reason='映射 %s 的根目录本身发生变化' % m.key)
                return True
            if self.config.excluded(relative):
                return True
            if not encodable(relative):
                return True
            self.notifier.touch()
            if m.key not in healthy:
                healthy[m.key] = self.fs.healthy(m.source)
            observation = self.fs.observe(m.source, relative, checked=healthy[m.key]) if healthy[m.key] else \
                Observation('unknown', reason='source_root_unavailable_or_changed')
            if observation.status == 'directory':
                self.request_subtree(m, relative)
                return True
            batch.append((m.key, relative, observation.to_dict(), self.clock() + self.settle[m.key], origin))
            return True
        return False

    @_activity
    def request_scan(self, keys=None, reason=''):
        """安排一次全量扫描（可限定映射），并与已待执行的扫描范围合并。"""
        logger.info(fmt('扫描', '安排全量扫描',
                        reason, subject=mappings_text(keys) if keys else '全部映射'))
        self.notifier.touch()
        with self.subtree_lock:
            if keys is None or (self.full_scan and self.scan_keys is None):
                self.scan_keys = None
            else:
                self.scan_keys = set(keys) | (self.scan_keys or set() if self.full_scan else set())
            self.full_scan = True
        self.scan_requested.set()

    # ---- 短暂重启：沿用上次全量扫描 --------------------------------------
    def _record_path(self):
        """返回扫描状态记录文件路径；未配置数据目录时返回 None。"""
        return self.data_path / 'scan_state.json' if self.data_path else None

    def _load_record(self):
        """读取扫描状态记录；文件缺失或无法读取时返回空字典。"""
        path = self._record_path()
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_record(self, **fields):
        """合并字段、刷新心跳并原子写入扫描状态记录；写入失败时忽略。"""
        path = self._record_path()
        if path is None:
            return
        with self.status_lock:
            self.scan_record.update(fields, heartbeat=self.clock())
            data = json.dumps(self.scan_record, ensure_ascii=False)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_name('.%s.%d.tmp' % (path.name, threading.get_ident()))
            temp.write_text(data, encoding='utf-8')
            os.replace(temp, path)
        except OSError:
            pass  # 写失败最多导致下次启动多扫描一次

    def _baseline(self, mapping):
        """返回全量扫描结果所依赖内容（源根目录与文件规则）的哈希。"""
        return self.config._hash(self.config.revision[mapping.key], sorted(self.config.excludes),
                                 sorted(self.config.video_extensions), self.config.max_files)

    def _forget_scan(self, key):
        """删除该映射的扫描基准，使全量扫描失败后短暂重载也会重新扫描。"""
        scans = dict(self.scan_record.get('scans') or {})
        if scans.pop(key, None) is not None:
            self._save_record(scans=scans)

    def _note_scanned(self, mapping):
        """记录该映射本次全量扫描的基准与根目录身份，供短暂重启时沿用。"""
        try:
            identity = list(self.fs.identity(mapping.source))
        except OSError:
            return
        scans = dict(self.scan_record.get('scans') or {})
        scans[mapping.key] = {'baseline': self._baseline(mapping), 'identity': identity, 'at': self.clock()}
        self._save_record(scans=scans)

    def _resumable(self):
        """返回可沿用上次全量扫描的映射：插件只短暂停止且扫描依据与根目录身份未变。"""
        # 只认同一进程内的重载：进程整体重启期间的变化实时监控看不到。
        stopped_at = self.runtime.stopped_at
        self._note_remounts_while_stopped()
        if (self.scan_record.get('scan_pending') or stopped_at is None
                or not 0 <= self.clock() - stopped_at <= SHORT_RESTART):
            return set()
        keys = set()
        for m in self.config.mappings:
            entry = (self.scan_record.get('scans') or {}).get(m.key) or {}
            if (self.status['roots'].get(m.key) != 'awaiting_scan' or self.fs.placeholders.get(str(m.source))
                    or entry.get('baseline') != self._baseline(m) or not self.repository.has_records(m.key)):
                continue  # 数据库被清空（如重置插件数据）时扫描记录已不可信，必须重新扫描
            try:
                if list(self.fs.identity(m.source)) != entry.get('identity'):
                    continue
            except OSError:
                continue
            keys.add(m.key)
        return keys

    def _note_remounts_while_stopped(self):
        """根目录身份与上次全量扫描时记下的不同（插件停止期间重新挂载过）：同样要等扫描核对内容后才恢复删除。"""
        for m in self.config.mappings:
            stored = ((self.scan_record.get('scans') or {}).get(m.key) or {}).get('identity')
            if not stored or self.status['roots'].get(m.key) != 'awaiting_scan':
                continue
            try:
                current = list(self.fs.identity(m.source))
            except OSError:
                continue
            if current != stored:
                self._root(m.key, 'awaiting_scan', 'root_remounted')
                self.remounted.add(m.key)

    @_activity
    def request_subtree(self, mapping, relative):
        """安排只扫描某个出现、移动或消失的目录，而不是整个媒体库。"""
        self.notifier.touch()
        with self.subtree_lock:
            if any(key == mapping.key and (relative == parent or relative.startswith(parent + '/'))
                   for key, parent in self.subtrees):
                return
            self.subtrees = {(key, child) for key, child in self.subtrees
                             if key != mapping.key or not child.startswith(relative + '/')}
            self.subtrees.add((mapping.key, relative))
        self.scan_requested.set()

    @_activity
    def scan_subtree(self, mapping, relative):
        """按与全量扫描相同的方式，把单个目录下的差异加入队列。"""
        self.notifier.touch()
        prefix = relative + '/'
        with self.status_lock:
            self.status['scan'] = {'mapping': mapping.key, 'position': 1, 'mappings': 1, 'step': 'walk', 'seen': 0,
                                   'expected': None, 'dir': relative, 'queued': 0, 'scope': relative}
        try:
            unreadable = []
            manifest = self.fs.scan(mapping.source, self.config.max_files, self.stop_event, self.config.excluded,
                                    progress=lambda seen, folder: self._scan_progress(seen=seen, dir=folder),
                                    start=relative, unreadable=unreadable)
            known = {k: v for k, v in self.repository.fingerprints(mapping.key, prefix).items()
                     if not self.config.excluded(k)}
            self._warn_unreadable(mapping, unreadable)
            queued, _ = self._enqueue_diff(mapping, manifest, known, 'directory', unreadable)
            if queued:  # 没有变化（如刚建好的空目录）不记日志，免得刷屏
                logger.info(fmt('扫描', '已重新扫描变化的目录',
                                '现有 %d 个文件' % len(manifest), '有变化 %d 个' % queued,
                                subject=where(mapping.key, relative)))
        except InterruptedError:
            pass
        except OSError as error:
            logger.warning(fmt('扫描', '目录扫描失败，改为全量扫描', error, subject=where(mapping.key, relative)))
            self.request_scan(reason='目录扫描失败')  # 根目录本身存疑：退回全量扫描
        finally:
            with self.status_lock:
                self.status['scan'] = None
        self.wake.set()

    def _enqueue_diff(self, mapping, manifest, known, origin, unreadable=()):
        """把扫描清单与已知记录的差异（新增、变化、消失）分批加入稳定队列；全量扫描时顺带更新已变化的设备号。
        读不了的目录（unreadable）里的已知文件不算消失；读不到属性的项（unknown）不入队。
        返回 (入队数, 跳过的无法编码文件名数)；插件停止时抛出 InterruptedError。"""
        due, batch, queued, skipped = self.clock() + self.settle[mapping.key], [], 0, 0
        blind = tuple(directory + '/' for directory in unreadable)
        # 设备号只在全量扫描时整理：局部扫描只看到一部分文件，判断不了整盘是否重新编号，
        # 先改掉一部分反而会让随后的全量扫描认不出重新编号。
        # moved：记录的设备号 -> 这些文件现在报告的设备号集合；recorded：记录的设备号 -> 其下已跟踪的记录数
        full, devices, moved = origin == 'scan', [], {}
        recorded = collections.Counter(row[4] for row in known.values() if row[4] is not None) if full else {}
        present = collections.Counter()

        def flush():
            """写入当前这一批并更新扫描进度。"""
            self.repository.enqueue_many(batch)
            batch.clear()
            self._scan_progress(queued=queued)

        def changed():
            """依次产出需要入队的 (相对路径, 观测)：先是新增或变化的，再是消失的。"""
            nonlocal skipped
            for relative, observation in manifest.items():
                if not encodable(relative):
                    skipped += 1  # 无法编码的文件名跳过，不阻塞整批
                    continue
                if observation.status == 'unknown':
                    continue
                old = known.get(relative)
                if not self._unchanged(relative, observation, old):
                    yield relative, observation
                elif full and old[4] != observation.dev:
                    devices.append((relative, observation.dev))  # 设备号变了（重新挂载、存储池）：只更新记录
                if full and observation.status == 'present' and old and old[4] is not None:
                    moved.setdefault(old[4], set()).add(observation.dev)
                    present[old[4]] += 1
            gone = [relative for relative in known.keys() - manifest.keys() if not relative.startswith(blind)]
            ok = bool(gone) and self.fs.healthy(mapping.source)  # 只确认一次源根；tick 处理前还会再确认
            with self.fs.batch():
                for relative in gone:
                    yield relative, self.fs.observe(mapping.source, relative, checked=ok)

        for relative, observation in changed():
            if self.stop_event.is_set():
                raise InterruptedError('scan_enqueue_stopped')
            batch.append((mapping.key, relative, observation.to_dict(), due, origin))
            queued += 1
            if len(batch) >= BATCH:
                flush()
        if batch:
            flush()
        if full:
            # 全量扫描中，记录在某设备号下的文件至少一半仍在、且全部换成了同一个新设备号：是整盘重新编号（重新挂载），
            # 把这个设备号下的全部记录（含已消失的）一起改过去，已删除的文件才能和同盘的其他文件对上。
            # 掉盘时它的文件不在清单里；掉盘后有程序往空挂载点写回个别同名文件时达不到一半；
            # 存储池里个别文件换盘时其余文件仍报告旧号：都不会触发。
            for old, new in moved.items():
                if len(new) == 1 and old not in new and present[old] * 2 >= recorded[old]:
                    new = next(iter(new))
                    logger.info(fmt('扫描', '[%s] 本地磁盘重新挂载过，已更新记录' % mapping.key,
                                    '设备号 %s → %s' % (old, new)))
                    self.repository.renumber_device(mapping.key, old, new)
            if devices:
                self.repository.refresh_devices(mapping.key, devices)
        return queued, skipped

    def _warn_unreadable(self, mapping, unreadable):
        """有读不了的子目录时提醒：其中的文件既不同步也不删除。"""
        if unreadable:
            logger.warning(fmt('扫描', '[%s] 有目录无法读取，其中的文件暂不同步也不删除' % mapping.key,
                               '%d 个目录（权限不足或已断开）' % len(unreadable),
                               '、'.join(unreadable[:3]) + (' 等' if len(unreadable) > 3 else '')))

    def _check_remount(self, mapping, manifest, known):
        """根目录重新挂载后的第一次扫描：已知文件至少一半仍在且大小一致，才确认还是原来的媒体库；否则抛出 OSError。"""
        present = [(relative, size) for relative, (state, size, *_) in known.items() if state == 'present']
        if present:
            same = sum(1 for relative, size in present
                       if relative in manifest and manifest[relative].status == 'present'
                       and manifest[relative].size == size)
            if same * 2 < len(present):
                raise OSError('root_content_mismatch')
        self.remounted.discard(mapping.key)

    def _unchanged(self, relative, observation, known):
        """扫描结果与已记录的指纹和分类都一致时返回 True（无需入队）。
        分类按当前视频后缀判断，后缀设置变化后旧记录会重新入队。"""
        if observation.status != 'present' or known is None:
            return False
        state, size, mtime_ns, kind, _ = known
        fp = observation.fingerprint
        return (state == 'present' and size == fp['size'] and mtime_ns == fp['mtime_ns']
                and kind == ('video' if self.config.is_video(relative) else 'meta'))

    def _scan_progress(self, **fields):
        """线程安全地更新当前扫描的进度字段（没有扫描进行时忽略）。"""
        with self.status_lock:
            if self.status['scan'] is not None:
                self.status['scan'].update(fields)

    @_activity
    def scan_once(self, keys=None):
        """全量扫描指定映射（默认全部），把差异批量入队。"""
        self.notifier.touch()
        # 先落盘待扫描标记：即使中途崩溃，重启后也不会沿用旧基准。
        self._save_record(scan_pending=True)
        started = self.clock()
        files = changes = 0
        mappings = [m for m in self.config.mappings if keys is None or m.key in keys]
        for position, m in enumerate(mappings, 1):
            if self.stop_event.is_set():
                break
            with self.status_lock:
                self.status['scan'] = {'mapping': m.key, 'position': position, 'mappings': len(mappings),
                                       'step': 'walk', 'seen': 0, 'expected': None, 'dir': '', 'queued': 0}
            if self.status['roots'].get(m.key) == 'unavailable' and not self._bind_late(m):
                continue
            self._accept_remount(m)
            began = self.clock()
            logger.info(fmt('扫描', '[%s] 开始全量扫描' % m.key, '只读取文件属性', subject=m.source))
            try:
                # 先读已知记录：遍历期间新增并已稳定的文件不在清单里，不能被误算为“消失”。
                known = self.repository.fingerprints(m.key)
                self._scan_progress(expected=len(known) or None)
                unreadable = []
                manifest = self.fs.scan(m.source, self.config.max_files, self.stop_event, self.config.excluded,
                                        progress=lambda seen, folder: self._scan_progress(seen=seen, dir=folder),
                                        unreadable=unreadable)
                self._warn_unreadable(m, unreadable)
                self._scan_progress(step='compare', seen=len(manifest), dir='')
                files += len(manifest)
                excluded = {k for k in known if self.config.excluded(k)}
                if excluded:
                    logger.info(fmt('扫描', '[%s] 停止跟踪命中新排除规则的文件' % m.key,
                                    '不会删除', subject='%d 个文件' % len(excluded)))
                    self.repository.forget(m.key, excluded)
                    known = {k: v for k, v in known.items() if k not in excluded}
                # 意外为空的目录树绝不能作为删除基准。
                if not manifest and known:
                    raise OSError('empty_tree_requires_manual_review')
                if m.key in self.remounted:
                    self._check_remount(m, manifest, known)
                gone = sum(1 for k, (state, *_) in known.items() if state == 'present' and k not in manifest)
                queued, skipped = self._enqueue_diff(m, manifest, known, 'scan', unreadable)
                changes += queued
                with self.status_lock:
                    self.status.setdefault('skipped_names', {})[m.key] = skipped
                self._root(m.key, 'ready')
                self._note_scanned(m)
                self.scan_retry.pop(m.key, None)
                logger.info(fmt('扫描', '[%s] 全量扫描完成' % m.key, '%d 个文件' % len(manifest),
                                '有变化 %d 个' % queued, '消失 %d 个' % gone,
                                took_text(self.clock() - began),
                                '%d 个文件名无法编码，已跳过' % skipped if skipped else ''))
            except InterruptedError:
                logger.info(fmt('扫描', '[%s] 全量扫描被中止' % m.key, '插件停止或重启'))
                self._root(m.key, 'scan_incomplete_or_unsafe', 'scan_stopped')
                self._forget_scan(m.key)
            except OSError as error:
                logger.warning(fmt('扫描', '[%s] 全量扫描未完成，暂停该映射的同步删除' % m.key,
                                   note_label(str(error)), '%s后自动重新扫描' % duration_text(SCAN_RETRY)))
                self._root(m.key, 'scan_incomplete_or_unsafe', str(error)[:200])
                self._forget_scan(m.key)
                self.scan_retry[m.key] = self.clock() + SCAN_RETRY
            except Exception as error:
                logger.error(fmt('扫描', '[%s] 全量扫描出错' % m.key, error,
                                 '%s后自动重新扫描' % duration_text(SCAN_RETRY)), exc_info=True)
                self._root(m.key, 'scan_incomplete_or_unsafe', type(error).__name__)
                self._forget_scan(m.key)
                self.scan_retry[m.key] = self.clock() + SCAN_RETRY
        with self.status_lock:
            self.status['scan'] = None
            self.status['last_scan_info'] = {'started': started, 'seconds': self.clock() - started,
                                             'files': files, 'changes': changes}
            info = dict(self.status['last_scan_info'])
        # 被中断时保留待扫描标记，下次启动会重新扫描。
        self._save_record(last_scan_info=info, **({} if self.stop_event.is_set() else {'scan_pending': False}))
        self.wake.set()

    @_activity
    def tick(self):
        """把已稳定的观测转入 Asset 行，仍在变化的重新入队，源不健康的延后；取满一批时返回 True。"""
        self._check_clock()
        tasks = self.repository.due(self.clock(), limit=BATCH * 2)
        if not tasks:
            return False
        self.notifier.touch()
        observed, healthy = [], {}
        with self.fs.batch():
            for task in tasks:
                if self.stop_event.is_set():
                    return False
                mapping = self.mapping_by_id.get(task['mapping'])
                if mapping is None:
                    continue
                if mapping.key not in healthy:  # 每批每个映射只确认一次源根，不逐个文件确认
                    healthy[mapping.key] = self.fs.healthy(mapping.source)
                current = self.fs.observe(mapping.source, task['relative'], checked=True) \
                    if healthy[mapping.key] else None
                observed.append((task, mapping, current))
        # 批次结束再确认一次：期间源根掉线的映射，这一批观测全部作废（视为未知），绝不推断为缺失
        lost = {key for key, ok in healthy.items() if ok and not self.fs.healthy(self.mapping_by_id[key].source)}
        if lost:
            observed = [(task, mapping, None if mapping.key in lost else current)
                        for task, mapping, current in observed]
        vanished = [task for task, _, current in observed
                    if current is not None and current.status == 'missing_candidate']
        devices = self.repository.devices([(task['mapping'], task['relative']) for task in vanished])
        gone = {task['relative'] for task in vanished}
        ready, postponed, rechecks, alive, held = [], [], [], {}, collections.Counter()
        for task, mapping, current in observed:
            if current is not None and current.status == 'missing_candidate' and not self._same_device(
                    mapping, task['relative'], devices.get((task['mapping'], task['relative'])), alive, gone):
                current = None  # 所在磁盘似乎已掉线：视为未知而不是删除
                held[mapping.key] += 1
            if current is None or current.status == 'unknown':
                postponed.append(task)  # 源不健康：延后再看，绝不推断为缺失
            elif stable(current.to_dict()) != stable(task['observation']):
                rechecks.append((mapping.key, task['relative'], current.to_dict(),
                                 self.clock() + self.settle[mapping.key], 'recheck'))
            else:
                kind = 'video' if self.config.is_video(task['relative']) else 'meta'
                ready.append((task, kind, current.to_dict()))
        if postponed:
            self.repository.postpone(postponed, self.clock() + max([60.0] + [self.settle[task['mapping']]
                                                                             for task in postponed]))
        for key, count in held.items():
            if self.device_warned.get(key) != count:  # 数量变化时才提醒，避免每分钟重复
                logger.warning(fmt('删除保护', '[%s] 消失文件所在的盘似乎已断开，暂不删除' % key,
                                   '同一块盘上的其他文件也都找不到了', '约每分钟复查，恢复后按实际情况处理', subject='%d 个文件' % count))
        self.device_warned = dict(held)
        if rechecks:
            self.repository.enqueue_many(rechecks)
        settled = 0
        by_mapping = {}
        for item in ready:
            by_mapping.setdefault(item[0]['mapping'], []).append(item)
        for key, items in by_mapping.items():
            # 有已跟踪的文件消失时先开始“本地正在连续删除”的计时：分批写入期间，115线程可能已取走前一批记为消失的文件
            previous = self.last_absence.get(key)
            if any(observation['status'] == 'missing_candidate' and (key, task['relative']) in devices
                   for task, _, observation in items):
                self.last_absence[key] = self.clock()
            counts = collections.Counter()
            for start in range(0, len(items), BATCH):
                counts += self.repository.settle_many(items[start:start + BATCH], self.clock())
            # 只把真正的变化写进日志、算作“消失”：文件属性被碰了一下（改权限、媒体服务器刷新等）但大小和修改时间没变、
            # 早已记为消失的再次确认、从未跟踪过的临时文件消失，都没有要做的事；它们也不刷新“本地正在连续删除”的计时
            if not counts['removed']:
                if previous is None:
                    self.last_absence.pop(key, None)
                else:
                    self.last_absence[key] = previous
            else:
                self._note_vanishing(key, [task['relative'] for task, _, observation in items
                                           if observation['status'] == 'missing_candidate'
                                           and (key, task['relative']) in devices])
            changed = counts['new'] + counts['modified']
            if counts['removed'] or changed >= BIG_BATCH:  # 有文件消失（将要删除）或大批入库时才记
                logger.info(fmt('发现', '[%s] %d 个文件有变化并已稳定，开始处理' % (key, changed + counts['removed']),
                                *('%s %d 个' % (label, counts[kind]) for kind, label in
                                (('new', '新增'), ('modified', '修改'), ('removed', '消失')) if counts[kind])))
            settled += counts['settled']
        if settled:
            self.b_wake.set()
            self.c_wake.set()
        return len(tasks) >= BATCH * 2

    # ---- 公共辅助方法 --------------------------------------------------
    def _fresh(self, mapping, asset, checked=False):
        """A 仍与规划此工作项时的指纹一致时返回 True；checked=True 表示已确认过源根健康。"""
        observation = self.fs.observe(mapping.source, asset['relative'], checked=checked)
        if asset['a_state'] == 'missing':
            return (observation.status == 'missing_candidate'
                    and self._same_device(mapping, asset['relative'], asset['a_dev']))
        if observation.status != 'present':
            return False
        fp = observation.fingerprint
        return {'size': fp['size'], 'mtime_ns': fp['mtime_ns']} == asset['a_fp']

    def _same_device(self, mapping, relative, device, alive=None, gone=()):
        """确认文件消失不是因为它所在的磁盘或挂载断开（断开时绝不能当作删除）。
        最近的现存上级目录与记录的设备号相同时成立；不同时（存储池里同一目录的文件分在不同的盘上、
        FUSE/网络盘重新挂载后设备号重编）看记录在同一设备号下的其他已跟踪文件是否还有任何一个存在：
        有就说明这组文件所在的盘在线，消失是真实删除；一个都不在（掉盘、卸载，连挂载点都没了也一样）才视为断开。
        alive 为本轮“设备号 -> 是否在线”的缓存，gone 为本轮同时消失、不能用来证明在线的路径。"""
        if device is None:
            return True
        if self.fs.ancestor_device(mapping.source, relative) == device:
            return True
        alive = {} if alive is None else alive
        key = (mapping.key, device)
        if key not in alive:
            alive[key] = any(self.fs.on_device(mapping.source, other, device)
                             for other in self.repository.present_on_device(mapping.key, device, exclude=gone))
        return alive[key]

    def _defer(self, target, asset):
        """本地文件仍在变化：把该目标的处理推迟 DEFER 秒（正常现象，不写日志）。"""
        self.repository.record(target, asset, **{target + '_next': self.clock() + DEFER})

    def _delete_blocker(self, target, mapping, asset, root=False):
        """返回阻止删除这个条目的原因；允许删除时返回 None。
        root 为已算好的映射级结果（_root_blocker），一轮中同一映射只算一次；False 表示现算。"""
        blocker = self._root_blocker(target, mapping) if root is False else root
        if blocker:
            return blocker
        # 缺失已在稳定间隔后复查过，默认立即删除；仅配置了延迟时额外等待。
        if self.config.delete_delay_hours > 0 and \
                self.clock() - (asset['missing_since'] or self.clock()) < self.config.delete_delay_hours * 3600:
            return 'delete_delay'
        return None

    def _root_blocker(self, target, mapping):
        """映射级的删除阻止原因（试运行、开关、源根状态）；可以删除时返回 None。"""
        if not self.config.writes:
            return 'dry_run'
        if not self.config.delete_enabled:
            return 'delete_disabled'
        if not (self.config.delete_b_enabled if target == 'b' else self.config.delete_c_enabled):
            return 'delete_%s_disabled' % target
        if self.monotonic() < self.clock_hold_until:
            return 'clock_jumped'
        if not self.fs.healthy(mapping.source):
            return 'source_root_unhealthy'
        root_state = self.status['roots'].get(mapping.key)
        if root_state != 'ready':
            return 'root_' + str(root_state)
        return None

    def _check_clock(self):
        """检测系统时钟跳变（NAS 刚开机尚未校时、手动改时间）：与单调时钟偏差超过 CLOCK_JUMP 秒时调整记录的时间
        （回退时到期时间提前，前跳时消失时间后移，见 shift_schedule），并暂停删除 CLOCK_HOLD 秒。"""
        wall, mono = self.clock(), self.monotonic()
        last_wall, last_mono = self.clock_mark
        self.clock_mark = (wall, mono)
        jump = wall - (last_wall + (mono - last_mono))
        if abs(jump) <= CLOCK_JUMP:
            return
        logger.warning(fmt('时钟', '系统时间%s了 %s' % ('回退' if jump < 0 else '前跳', duration_text(abs(jump))),
                           '已调整待处理任务的时间', '%s内暂停同步删除' % duration_text(CLOCK_HOLD)))
        self.repository.shift_schedule(jump, wall)
        if jump < 0:
            self.scan_retry = {key: due + jump for key, due in self.scan_retry.items()}
        self.last_absence = {key: at + jump for key, at in self.last_absence.items()}
        self.vanishing = {key: (start + jump, last + jump) for key, (start, last) in self.vanishing.items()}
        self.clock_hold_until = mono + CLOCK_HOLD

    def _error(self, target, asset, note, state='error', detail=''):
        """记录一次处理失败并按退避安排重试；首次失败或冲突时发出通知。detail 为异常详情，只写日志。
        处理途中源文件已被删除或改动时不算失败：留给它的删除或新版本处理。"""
        mapping = self.mapping_by_id.get(asset['mapping'])
        if asset['a_state'] == 'present' and mapping is not None and not self._fresh(mapping, asset):
            logger.info(fmt(TARGET_LABEL[target], '已跳过', '处理途中源文件被删除或改动', subject=where(asset)))
            return self._defer(target, asset)
        attempts = asset[target + '_attempts'] + 1
        label, text = TARGET_LABEL[target], note_label(note)
        if state == 'conflict':
            logger.error(fmt(label, '需要人工处理', text, detail, subject=where(asset)))
        else:
            logger.warning(fmt(label, '处理失败', text, detail, '第 %d 次失败' % attempts,
                               '%s后自动重试' % duration_text(backoff(attempts)), subject=where(asset)))
        fields = {target + '_note': note, target + '_attempts': attempts,
                  target + '_next': self.clock() + backoff(attempts), 'updated_at': self.clock()}
        pending = asset['b_pending']
        if (target == 'c' or asset['a_state'] == 'missing' or not pending or unanswered(pending)
                or pending.get('recheck')):
            fields[target + '_state'] = state  # 已完成、等待确认的上传保留它自己的状态
        if not self.repository.record(target, asset, **fields):
            return
        self._last_error(target, note, relative=asset['relative'])
        if attempts == 1 or state == 'conflict':
            self.notifier.record('failed', self._notice_name(target, asset), text)
        if state == 'conflict':
            self.notifier.warning('conflict', '有文件需要处理',
                '%s同步暂缓' % ('115' if target == 'b' else '元数据'), '检查文件冲突后重试',
                '%s：%s' % (where(asset), text))

    def _last_error(self, target, note, **extra):
        """记下最近一次错误，供状态页显示。"""
        with self.status_lock:
            self.status['last_error'] = dict(extra, target=target, note=note, at=self.clock())

    def _resolve_notice(self, target, asset):
        """条目已同步或进入终态时，撤销它之前的失败通知。
        按通知里有没有它判断，不看失败次数：文件消失或改动时失败次数会清零。"""
        name = self._notice_name(target, asset)
        if not self.notifier.unresolved(name):
            return
        row = self.repository.get(asset['id'])
        if row is None or row[target + '_state'] in ('synced',) + FINAL:
            self.notifier.resolve(name)

    @staticmethod
    def _notice_name(target, asset):
        """失败通知中条目的名称；记录与撤销必须完全一致。"""
        return '%s（%s）' % (where(asset), TARGET_PLACE[target])

    def _later(self, target, asset, state, note):
        """把条目置为稍后处理的状态（计划中或暂缓删除）。"""
        self._log_later(target, asset, state, note)
        self.repository.record(target, asset, **self._later_fields(target, state, note))

    def _later_fields(self, target, state, note):
        """生成稍后处理需写入的字段。"""
        # 计划只因文件或配置变化而变，两者都会立即触发重评，故每天复查一次；
        # 被阻止的删除取决于时间或根目录状态，每 scan_seconds（默认 15 分钟）复查。
        wait = PLANNED_RECHECK if state == 'planned' else self.config.scan_seconds
        return {target + '_state': state, target + '_note': note, target + '_next': self.clock() + wait,
                'updated_at': self.clock()}

    def _log_later(self, target, asset, state, note):
        """仅在状态或原因变化时记录试运行、开关关闭或暂不删除的日志。"""
        label = TARGET_LABEL[target]
        if asset.get(target + '_note') != note or asset.get(target + '_state') != state:
            if state == 'planned':
                logger.info(fmt(label, '试运行，未执行' if not self.config.writes else '开关未开启，未执行', note_label(note),
                                subject=where(asset)))
            else:
                logger.info(fmt(label, '暂不删除', note_label(note), subject=where(asset)))

    def _tally(self, target, asset, what):
        """无需实际操作的结果（如目标上已有相同文件）只计数，本批结束时按映射汇总成一条日志。"""
        with self.unchanged_lock:
            self.unchanged[(target, asset['mapping'], what)] += 1

    def _flush_unchanged(self, target):
        """写出本批无需实际操作的汇总日志。"""
        with self.unchanged_lock:
            done = [(key, self.unchanged.pop(key)) for key in sorted(k for k in self.unchanged if k[0] == target)]
        for key, count in done:
            logger.info(fmt(TARGET_LABEL[target], '[%s] 无需处理' % key[1], key[2], subject='%d 个文件' % count))

    def _finish_missing(self, asset):
        """清理已处理完的缺失条目。"""
        self.repository.drop_finished([asset])

    # ---- C：非视频文件的本地字节复制 -----------------------------
    @_activity
    def run_c(self):
        """C 工作线程的一轮：复制或删除一批到期的非视频文件；取满一批时返回 True。"""
        with self.runtime.c_lock:
            assets = self.repository.work('c', self.clock(), WORK_BATCH)
            if assets:
                self.notifier.touch()
            for asset in self._c_plan_batch(assets):
                if self.stop_event.is_set():
                    break
                mapping = self.mapping_by_id.get(asset['mapping'])
                if mapping is not None:
                    with self._working('c', asset['relative']):
                        self._guard('c', asset, self._c_one, mapping, asset)
            self._flush_unchanged('c')
            return len(assets) >= WORK_BATCH

    def _c_plan_batch(self, assets):
        """整批判断试运行或复制关闭时的计划并一次性保存；返回需逐个处理的条目。"""
        if self.config.writes and self.config.copy_enabled:
            return assets
        rest, decided = [], []
        for asset in assets:
            if self.stop_event.is_set():
                rest.append(asset)
                continue
            # 不检查新鲜度：计划不写任何内容，文件若变化会重新入队并替换计划。
            mapping = self.mapping_by_id.get(asset['mapping'])
            if mapping is None or asset['a_state'] != 'present':
                rest.append(asset)
                continue
            out, relative = self.outputs[mapping.key], asset['relative']
            first = asset['c_fp'] is None and not asset['c_written']
            try:
                present = out.status(relative)['status'] == 'present'
                same = present and (not first or self.config.adopt_existing) and \
                    out.matches(relative, mapping.source / relative) is not None
            except (OSError, OutputError):
                rest.append(asset)  # 交给逐个处理以正确记录失败
                continue
            if same and self.config.writes:
                rest.append(asset)  # 认领需写入身份信息，交给逐个处理
                continue
            note = 'would_adopt_identical' if same else ('would_replace' if present else 'would_copy')
            decided.append((asset, note))
        self._store_plans('c', decided)
        return rest

    def _store_plans(self, target, decided):
        """记录计划日志，并在一个事务里写入全部计划状态。"""
        if not decided:
            return
        for asset, note in decided:
            if note not in NO_OP_PLANS:
                self._log_later(target, asset, 'planned', note)
            elif asset.get(target + '_note') != note or asset.get(target + '_state') != 'planned':
                self._tally(target, asset, '%s，目标上已有相同文件' % (
                    '试运行' if not self.config.writes else '开关未开启'))
        self.repository.record_many(target, [(asset, self._later_fields(target, 'planned', note))
                                             for asset, note in decided])

    def _c_one(self, mapping, asset):
        """处理单个 C 条目：A 存在时复制或认领；A 消失时删除我们写入的副本（写入后被改过的保留）。"""
        out = self.outputs[mapping.key]
        relative = asset['relative']
        if asset['a_state'] == 'present':
            if not self._fresh(mapping, asset):
                return self._defer('c', asset)
            source = mapping.source / relative
            first = asset['c_fp'] is None and not asset['c_written']
            digest = out.matches(relative, source) if not first or self.config.adopt_existing else None
            if digest:
                if not self.config.writes:
                    return self._later('c', asset, 'planned', 'would_adopt_identical')
                owner = asset['c_owner'] if not first else 'adopted'
                self._tally('c', asset, 'STRM目录已有相同文件，记为已同步')
                self.notifier.count('adopted_c')
                self.repository.record('c', asset, c_fp=asset['a_fp'], c_written=out.identity(relative, digest),
                    c_owner=owner or 'adopted', c_state='synced', c_note='adopted_identical' if first else 'identical',
                    c_attempts=0, updated_at=self.clock())
                return
            if not (self.config.writes and self.config.copy_enabled):
                present = out.status(relative)['status'] == 'present'
                return self._later('c', asset, 'planned', 'would_replace' if present else 'would_copy')
            try:
                written = out.copy(relative, source)
            except OutputError as error:
                if str(error) != 'copy_verification_failed':
                    raise
                return self._defer('c', asset)  # 复制过程中 A 变了：不是冲突，等新版本稳定后重做
            if not self._fresh(mapping, asset):
                return self._defer('c', asset)
            if self.repository.record('c', asset, c_fp=asset['a_fp'], c_written=written, c_owner='written',
                                      c_state='synced', c_note='copied', c_attempts=0, updated_at=self.clock()):
                logger.info(fmt('STRM', '已复制', size_text(asset['a_fp'].get('size')), subject=where(asset)))
                self.notifier.count('copied')
            return
        # A 已消失
        if not asset['c_written']:
            self.repository.record('c', asset, c_state='absent', c_note='never_written', updated_at=self.clock())
            return self._finish_missing(asset)
        blocker = self._delete_blocker('c', mapping, asset)
        if blocker:
            return self._later('c', asset, 'delete_planned', blocker)
        if not self._fresh(mapping, asset, checked=True):
            return self._defer('c', asset)
        result = out.remove(relative, asset['c_written'])
        state = 'kept' if result == 'changed_by_others_kept' else 'deleted'
        if result == 'deleted':
            logger.info(fmt('STRM', '已删除', subject=where(asset)))
            self.notifier.count('deleted_c')
        elif result == 'changed_by_others_kept':
            logger.info(fmt('STRM', '保留不删', '写入后被他人修改过', subject=where(asset)))
        self.repository.record('c', asset, c_state=state, c_note=result, c_fp=None, c_written=None,
            c_owner=None, updated_at=self.clock())
        self._finish_missing(asset)

    # ---- B：上传到 115 ----------------------------------------------------
    def _listing(self, remote_dir, max_age=LISTING_TTL, name=None):
        """返回 115 目录列表，复用不超过 max_age 秒的缓存；max_age=0 表示强制实时列出。
        给出 name 时只关心这一个文件：缓存之后插件往目录里上传过别的文件，不影响复用。"""
        now, key = self.clock(), str(remote_dir)
        with self.listing_lock:
            if now >= self.listing_cleanup_at:
                self.listings = {k: hit for k, hit in self.listings.items() if now - hit[0] < LISTING_TTL}
                # 太久之前的写入已不可能落在正在进行的列目录期间
                self.listing_writes = {k: hit for k, hit in self.listing_writes.items() if now - hit[1] < LISTING_TTL}
                self.listing_cleanup_at = now + LISTING_TTL
            created, listing, written = self.listings.get(key, (0, None, ()))
            if created and now - created < max_age and (not written or (name is not None and name not in written)):
                return listing
            before = self.listing_writes.get(key, ((),))[0]
        listing = self.remote.list_dir(remote_dir)
        with self.listing_lock:
            writes = self.listing_writes.get(key, ((),))[0]
            during = writes[len(before):]  # 列的同时其他线程写过的文件：这份列表对它们可能已过时
            if writes[:len(before)] == before and None not in during and (listing is not None or not during):
                self.listings[key] = (self.clock(), listing, set(during))
        return listing

    def _forget_listing(self, remote_dir, subtree=False, name=None):
        """插件写过这个 115 目录后丢弃它的列表缓存；subtree=True 时连同它的父目录和所有子目录一起丢弃。
        只上传了一个文件时给出 name：列表对其他文件仍然有效，只标记这一个。"""
        key = str(remote_dir)
        with self.listing_lock:
            stale = [key]
            if subtree:
                stale.append(str(PurePosixPath(key).parent))
                stale += [other for other in self.listings if other.startswith(key + '/')]
            for other in stale:
                self.listing_writes[other] = (self.listing_writes.get(other, ((),))[0] + (name,), self.clock())
                cached = self.listings.get(other)
                if name is not None and cached and cached[1] is not None:  # 目录原先不存在的，上传后已经有了
                    cached[2].add(name)
                else:
                    self.listings.pop(other, None)

    @staticmethod
    def _copies(listing, name):
        """返回目录列表中同名的文件条目（不含目录）；name=None 时返回全部文件。"""
        if listing is None:
            return []
        return [e for e in listing['entries'] if (name is None or e['name'] == name) and e['type'] == 'file']

    def _adoptable(self, asset, copies):
        """115 上恰好一个副本、大小相同且不早于 A 的版本（含容差）时返回 True。"""
        if (len(copies) != 1 or copies[0].get('duplicates', 1) > 1 or copies[0].get('size') != asset['a_fp']['size']
                or not copies[0].get('fileid')):
            return False
        mtime = copies[0].get('mtime')
        return mtime is None or float(mtime) >= asset['a_fp']['mtime_ns'] / 1e9 - MTIME_TOLERANCE

    @_activity
    def run_b(self):
        """B 工作线程的一轮：上传、认领或删除一批到期的 115 文件；取满一批或中途让给删除时返回 True。"""
        if self.remote is None:
            return
        yielded = False
        with self.runtime.b_lock:
            assets = self.repository.work('b', self.clock(), WORK_BATCH)
            if assets:
                self.notifier.touch()
            ready = self._await_quiet(assets)
            try:
                rest = self._b_plan_batch(process_deleted_directories(self, ready))
                self._delete_files([asset for asset in rest if asset['a_state'] == 'missing'])
                yielded = self._b_concurrently([asset for asset in rest if asset['a_state'] != 'missing'
                                                and asset['mapping'] in self.mapping_by_id])
            except Stopped:
                pass  # 正在停止：剩余条目留到下次启动，不算失败
            self._flush_unchanged('b')
            return yielded or len(assets) >= WORK_BATCH

    def _b_task(self, asset):
        """处理一个 A 存在的 115 条目（上传、认领或确认），并在状态页标记为正在处理。"""
        with self._working('b', asset['relative']):
            self._guard('b', asset, self._b_one, self.mapping_by_id[asset['mapping']], asset)

    def _b_concurrently(self, assets):
        """用 upload_workers 个线程同时处理这一批 115 条目，全部完成后返回；插件停止时抛出 Stopped。
        多路时大小文件分开取（见 UploadQueue）。所有线程共用同一个限速器与风控冷却，并发不增加每秒的115请求数。
        一批大文件可能要传几个小时：期间到期的上传随时补入；有删除可以执行或快照要重建时，传完手上的大文件就结束这一批并返回 True，
        剩余条目下一轮继续。"""
        if not assets:
            return False
        workers, errors = self.config.upload_workers, []  # 哪怕开始时只有一个：期间到期的由空闲的路去传
        queue = UploadQueue(assets, self._b_refill, lambda asset: workers > 1 and is_small(asset),
                            lambda: self.index_waiting or self._deletion_ready(), self.clock)

        def run(small=False):
            """不断取下一个条目处理；插件停止或出错时关闭队列，其他线程随之不再取新条目。"""
            while not self.stop_event.is_set():
                asset = None
                try:
                    asset = queue.take(small)
                    self._confirm_batch(upcoming=asset)
                    if asset is not None:
                        self._b_task(asset)
                    elif not queue.wait():
                        return
                except BaseException as error:  # Stopped 或意外错误：交给本轮统一处理
                    errors.append(error)
                    queue.close()
                finally:
                    if asset is not None:
                        queue.finish(asset)

        if workers <= 1:
            run()  # 只有一路时直接在当前线程逐个处理
        else:
            threads = [threading.Thread(target=run, args=(number == 0,), daemon=True, name='localmirror115-upload')
                       for number in range(workers)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        if errors or self.stop_event.is_set():
            self.unconfirmed, self.confirming = [], set()  # 标记已在数据库里，下一轮接着确认
        else:
            self._confirm_batch()
        unexpected = [error for error in errors if not isinstance(error, Stopped)]
        if unexpected:
            raise unexpected[0]
        if errors or self.stop_event.is_set():
            raise Stopped('stopped')
        return queue.yielded

    def _b_refill(self, held):
        """当前到期、不在 held 里、也不在等确认的上传条目（A 已消失的由 _deletion_ready 触发下一轮处理）。"""
        skip = held | self.confirming  # 先记下再查库：查库途中刚确认完的，查到的可能还是确认前的记录
        assets = [asset for asset in self.repository.work('b', self.clock(), 2 * WORK_BATCH)
                  if asset['id'] not in skip and asset['a_state'] == 'present'
                  and asset['mapping'] in self.mapping_by_id]
        return self._b_plan_batch(assets)

    @staticmethod
    def _work_dir(relative):
        """文件属于哪部剧或电影：所在目录；所在的是季目录时取上一级。直接放在映射根下的文件返回 '.'。"""
        folder = PurePosixPath(relative).parent
        return str(folder.parent if SEASON_DIR.fullmatch(folder.name) else folder)

    def _note_vanishing(self, key, relatives):
        """记下刚有文件被删除的剧或电影，同一阵连续删除保留最初的开始时间；顺带清掉已经停下的。"""
        now = self.clock()
        current = {spot: span for spot, span in self.vanishing.items() if now - span[1] < DELETE_QUIET}
        for folder in {self._work_dir(relative) for relative in relatives} - {'.'}:
            current[(key, folder)] = (current.get((key, folder), (now,))[0], now)
        self.vanishing = current  # 整体替换：上传线程随时在读

    def _hold_upload(self, asset):
        """同一部剧或电影正在被连续删除时，返回暂缓上传到什么时间，否则返回 None：
        这个文件多半马上也会被删，现在上传是白传，还会在途中失去源文件。一阵删除最多暂缓 DELETE_QUIET_MAX 秒；
        删除之后才放进来的文件（洗版替换、重新整理）不受影响。"""
        start, last = self.vanishing.get((asset['mapping'], self._work_dir(asset['relative'])), (0, 0))
        until = min(last + DELETE_QUIET, start + DELETE_QUIET_MAX)
        return until if asset['updated_at'] <= last and until > self.clock() else None

    def _quiet_until(self, key, since):
        """映射里还有文件在陆续消失时，返回 since 时消失的文件要等到什么时间才删 115；不用等时返回 None。"""
        now, last = self.clock(), self.last_absence.get(key)
        if last is None:
            return None
        until = min(last + DELETE_QUIET, (since or now) + DELETE_QUIET_MAX)
        return until if until > now else None

    def _deletion_ready(self):
        """是否有现在就能执行的 115 删除；被开关、删除延迟、根目录状态阻止或还在等本地删除停下的不算。"""
        now = self.clock()
        due = self.repository.deletions_due(now - self.config.delete_delay_hours * 3600, now)
        return any(self._quiet_until(key, since) is None and self._root_blocker('b', self.mapping_by_id[key]) is None
                   for key, since in due.items())

    def _await_quiet(self, assets):
        """本地还在连续删除时先不删115：映射最近 DELETE_QUIET 秒内仍有文件消失，就把消失的文件推迟到删除停下后。
        MP 删除整部剧时先逐集删文件、最后删空目录，等它停下再处理，整部剧只需按目录删除一次。
        单个文件最多等 DELETE_QUIET_MAX 秒。"""
        waiting = []
        for asset in assets:
            until = self._quiet_until(asset['mapping'], asset['missing_since']) if asset['a_state'] == 'missing' else None
            if until:
                waiting.append((asset, {'b_next': until}))
        quiet = {asset['mapping'] for asset, _ in waiting}
        for key in quiet - self.quieting:
            logger.info(fmt('115', '[%s] 等本地删除停下' % key,
                            '停下 %d 秒后合并删除115上的对应文件，同一部剧或电影的上传也等到那时' % DELETE_QUIET))
        self.quieting = (self.quieting | quiet) - {asset['mapping'] for asset in assets
                                                   if asset['a_state'] == 'missing' and asset['mapping'] not in quiet}
        if not waiting:
            return assets
        self.repository.record_many('b', waiting)
        ids = {asset['id'] for asset, _ in waiting}
        return [asset for asset in assets if asset['id'] not in ids]

    def _guard(self, target, asset, step, *args):
        """执行单个条目的一步并按异常类型记录失败：成功时撤销其失败通知并返回结果，失败时返回 None。
        插件正在停止时抛出 Stopped，由工作线程结束本轮（不算这个文件的失败）。"""
        try:
            result = step(*args)
        except (RemoteConflict, OutputError) as error:
            self._error(target, asset, str(error), 'conflict')
        except RemoteUnknown as error:
            if isinstance(error, Stopped) or self.stop_event.is_set():
                raise Stopped('stopped') from error
            self._error(target, asset, str(error), detail=error_detail(error.__cause__))
        except OSError as error:
            # 网络中断、超时也是 OSError 的子类：115 适配层已把它们归为115请求失败，这里兜住其他远端实现直接抛出的
            remote = target == 'b' and isinstance(error, (ConnectionError, TimeoutError))
            note = 'remote_call_failed' if remote else 'local_io_failed'
            self._error(target, asset, note, detail=error_detail(error))
        except Exception as error:
            if target != 'b':
                raise
            # 详情只写日志且已隐去链接和凭据，绝不保存到数据库或通知。
            self._error('b', asset, 'remote_call_failed', detail=error_detail(error))
        else:
            self._resolve_notice(target, asset)
            return result
        return None

    @contextlib.contextmanager
    def _working(self, target, text, count=1):
        """在状态页标记正在处理的内容；结束后记下 count 个完成时间，用于估算剩余时间。"""
        with self.status_lock:
            self.busy[target].append(text)
            self.status[target + '_busy'] = '、'.join(self.busy[target])
        try:
            yield
        finally:
            with self.status_lock:
                self.busy[target].remove(text)
                self.status[target + '_busy'] = '、'.join(self.busy[target]) or None
            self.done_times[target].extend([self.clock()] * count)

    def _synced_fields(self, asset, fileid, note):
        """生成把 B 标记为已同步时需写入的字段。"""
        return {'b_fp': asset['a_fp'], 'b_fileid': fileid, 'b_pending': None, 'b_state': 'synced',
                'b_note': note, 'b_attempts': 0, 'updated_at': self.clock()}

    def _synced_b(self, asset, fileid, note):
        """把 B 记为已同步，记录日志与通知，并写入 115 快照索引。"""
        if self.repository.record('b', asset, **self._synced_fields(asset, fileid, note)):
            if note.startswith('verified'):
                took = (asset.get('b_pending') or {}).get('took')
                logger.info(fmt('115', '已上传', size_text(asset['a_fp'].get('size')),
                                took_text(took) if took is not None else '',
                                '已清理重复副本' if note == 'verified_duplicates_removed' else '', subject=where(asset)))
                self.notifier.count('reuploaded' if asset.get('b_note') == 'missing_on_115' else 'uploaded')
            else:
                self._tally('b', asset, '115上已有相同文件，记为已同步')
                self.notifier.count('adopted')
            mapping = self.mapping_by_id.get(asset['mapping'])
            if self.index is not None and mapping is not None:
                self.index.note(mapping, asset['relative'],
                                {'size': asset['a_fp']['size'], 'fileid': fileid, 'mtime': self.clock()})

    def _forget_remote(self, asset):
        """从快照中移除该路径，避免已删除的 B 副本被再次认领。"""
        mapping = self.mapping_by_id.get(asset['mapping'])
        if self.index is not None and mapping is not None:
            self.index.forget(mapping, asset['relative'])

    def _verify_pending(self, remote_dir, name, asset):
        """确认已上传但未确认的上传；已处理时返回 True。"""
        pending = asset['b_pending']
        if pending.get('recheck'):
            return self._recheck(remote_dir, name, asset)
        copies = self._copies(self._listing(remote_dir, max_age=FRESH, name=name), name)
        size, lost = pending['fp']['size'], lost_sizes(asset)
        size_ok = [c for c in copies if c['size'] == size and c['fileid']]
        window, age = self.config.verify_window_minutes * 60, self.clock() - pending['at']
        # 刚传完的那份（id 已知）还没列出，而大小相同的可能是旧版本没得到结果的上传：先等，不能拿旧内容顶替
        doubtful = (pending.get('fileid') and size in lost and age < window
                    and all(c['fileid'] != pending['fileid'] for c in copies))
        if size_ok and not doubtful and all(c['fileid'] and c['size'] in lost | {size} for c in copies):
            # 替换步骤上传前已删除所有同名副本，所以大小正确的副本、大小与没得到结果的上传相符的副本
            # 都是我们的上传（索引延迟或重试产生），只留一份。
            keep = next((c for c in size_ok if c['fileid'] == pending.get('fileid')), None) or max(
                size_ok, key=lambda c: (float(c['mtime'] or 0), str(c['fileid'])))
            extras = [c for c in copies if c['fileid'] != keep['fileid']]
            if extras:
                if not self._drop_extras(remote_dir, name, asset, extras):
                    return True
            if pending.get('uploads', 1) > 1 and age < window:
                # 更早的上传可能仍会出现：再等一个窗口后再次确认。
                self.repository.record('b', asset, b_state='verify', b_note='awaiting_late_copies',
                    b_next=pending['at'] + window, updated_at=self.clock())
                return True
            if extras:
                note = 'verified_duplicates_removed'
            else:  # 之前没得到结果的上传可能更晚才出现：把大小记在备注里，刷新快照时发现同名副本再清理
                note = lost_note(pending['at'], lost) if lost else 'verified'
            self._synced_b(asset, keep['fileid'], note)
            return True
        if unanswered(pending):
            return False  # 上次上传没有得到结果，115 上也没有：直接重新上传，不必等索引
        if age < window:
            note = 'awaiting_remote_index' if not copies else 'awaiting_remote_index_%d_copies' % len(copies)
            wait = min(600.0, max(60.0, age / 2))  # 索引越久不出现，查得越稀
            if asset.get('b_note') != note:
                logger.info(fmt('115', '等115索引', '已上传，出现后确认', subject=where(asset)))
            self.repository.record('b', asset, b_state='verify', b_note=note,
                b_next=self.clock() + wait, updated_at=self.clock())
            return True
        if pending.get('uploads', 1) >= MAX_UNCONFIRMED_UPLOADS:
            logger.error(fmt('115', '需要人工处理',
                             '已上传 %d 次仍未在115中出现，可能被115改名，停止重传' % pending.get('uploads', 1), subject=where(asset)))
            self.repository.record('b', asset, b_state='conflict',
                b_note='upload_never_confirmed_after_%d_uploads' % pending.get('uploads', 1),
                b_next=self.clock() + PLANNED_RECHECK, updated_at=self.clock())
            return True
        # 确认窗口已过：退回常规替换（删同名副本、重传、确认），而不是无限等待。
        logger.warning(fmt('115', '重新上传',
                           '上传后 %g 分钟仍未在115确认' % self.config.verify_window_minutes, subject=where(asset)))
        return False

    def _drop_extras(self, remote_dir, name, asset, extras):
        """删除本插件多传的同名副本；试运行或上传关闭时只记为计划并返回 False。"""
        logger.info(fmt('115', '清理重复副本', '%d 个重复，保留一个' % len(extras), subject=where(asset)))
        if not (self.config.writes and self.config.upload_enabled):
            self._later('b', asset, 'planned', 'would_remove_%d_duplicate_uploads' % len(extras))
            return False
        if len(self._delete_copies(remote_dir, name, extras)) < len(extras):
            raise RemoteUnknown('delete_extra_copy_failed')
        self._forget_remote(asset)
        return True

    def _recheck(self, remote_dir, name, asset):
        """重新核对已同步过的文件：只清理能认定是本插件多传的副本，别人放的同名文件不动，也不因它们重新上传。
        115 上已没有这个版本、也没有别人的同名文件时返回 False，按常规重新上传（剩下的旧版本随之清理）。"""
        pending, copies = asset['b_pending'], self._copies(self._listing(remote_dir, max_age=0), name)
        ours = [c for c in copies if c['fileid'] and (c['fileid'] == pending['fileid'] or claimed(asset, c))]
        keep = next((c for c in ours if c['fileid'] == pending['fileid']), None) or next(
            (c for c in ours if c['size'] == pending['fp']['size']), None)
        if keep is None and len(ours) == len(copies):
            return False
        extras = [c for c in ours if c is not keep]
        if not extras or self._drop_extras(remote_dir, name, asset, extras):
            self._synced_b(asset, keep['fileid'] if keep else pending['fileid'], 'reconfirmed')
        return True

    def _snapshot_decision(self, asset, snap):
        """依据 115 快照判断首次见到的文件：返回 ('adopt', item)、('plan', note)，或 (None, None) 表示需实时核对或上传。"""
        if snap.has(asset['relative']):
            item = snap.get(asset['relative'])
            if self.config.adopt_existing and (item is None or self._adoptable(asset, [item])):
                return ('adopt', item) if self.config.writes else ('plan', 'would_adopt_existing')
            return None, None
        if not (self.config.writes and self.config.upload_enabled):
            return 'plan', 'would_upload'
        return None, None

    def _b_plan_batch(self, assets):
        """把首次见到的文件整批与 115 快照比对并一次性保存结果；返回需逐个处理的条目。"""
        if self.index is None:
            return assets
        rest, plans, adopted, waiting = [], [], [], []
        for asset in assets:
            mapping = self.mapping_by_id.get(asset['mapping'])
            first = b_unseen(asset)
            snap = self.index.snapshot(mapping) if mapping is not None and first else None
            if (snap is None and first and mapping is not None and asset['a_state'] == 'present'
                    and not self.index.failing(mapping)):
                waiting.append(asset)  # 快照生成后统一唤醒，期间不逐个反复检查
                continue
            if snap is None or asset['a_state'] != 'present' or self.stop_event.is_set():
                rest.append(asset)
                continue
            action, value = self._snapshot_decision(asset, snap)
            if action == 'plan':
                plans.append((asset, value))
            elif action == 'adopt' and self._fresh(mapping, asset):  # 认领会记录 A 的指纹
                adopted.append((asset, value))
            else:
                rest.append(asset)
        if waiting:
            self.request_index()
            self.repository.record_many('b', [(asset, {'b_note': 'awaiting_remote_snapshot',
                                                       'b_next': self.clock() + 3600}) for asset in waiting])
        self._store_plans('b', plans)
        if adopted:
            stored = self.repository.record_many('b', [(asset, self._synced_fields(
                asset, item['fileid'] if item else None, 'adopted' if item else 'adopted_by_tree'))
                for asset, item in adopted])
            for (asset, _), ok in zip(adopted, stored):
                if ok:
                    self._tally('b', asset, '115上已有相同文件，记为已同步')
                    self.notifier.count('adopted')
                    self._resolve_notice('b', asset)
        return rest

    def _b_one(self, mapping, asset):
        """处理单个 A 存在的 B 条目：认领、确认或上传替换（A 消失的条目由 _delete_files 批量处理）。"""
        relative = PurePosixPath(asset['relative'])
        remote_dir, name = mapping.remote / relative.parent, relative.name  # 父目录为 . 时就是映射根
        pending = asset['b_pending']
        hold = self._hold_upload(asset)
        if hold:
            self.repository.record('b', asset, b_next=hold)
            return
        if not self._fresh(mapping, asset):
            return self._defer('b', asset)
        if pending and pending['fp'] == asset['a_fp'] and self._verify_pending(remote_dir, name, asset):
            return
        # 首次见到的文件已在 _b_plan_batch 中整批按快照判断过；快照只在没有115处理时生成（见 index_once），
        # 同一批处理中不会变化，这里不必再判断。
        first = b_unseen(asset)
        # 插件每次写这个目录（上传、删除）都会清掉它的列表缓存，所以缓存里的列表都取自插件最后一次写入之后：
        # 同一目录连续上传多集时，上一集确认上传用的列表直接给下一集用，每集省一次请求。
        # 快照核对发现 115 上被外部删除的文件除外：这是插件之外的变化，必须实时列出。
        listing = self._listing(remote_dir, max_age=0 if asset.get('b_note') == 'missing_on_115' else FRESH, name=name)
        copies = self._copies(listing, name)
        if asset['b_fileid'] and asset['b_fp'] is None and not pending:
            # 恢复或复查：按 id 重新确认已知副本，而不是重新上传。
            known = [c for c in copies if c['fileid'] == asset['b_fileid']]
            if len(copies) == 1 and known and self._adoptable(asset, known):
                if not self.config.writes:
                    return self._later('b', asset, 'planned', 'would_reconfirm_existing')
                return self._synced_b(asset, asset['b_fileid'], 'reconfirmed')
        if first and self.config.adopt_existing and self._adoptable(asset, copies):
            if not self.config.writes:
                return self._later('b', asset, 'planned', 'would_adopt_existing')
            return self._synced_b(asset, copies[0]['fileid'], 'adopted')
        if not (self.config.writes and self.config.upload_enabled):
            note = 'would_upload' if not copies else 'would_replace_%d_copies' % len(copies)
            return self._later('b', asset, 'planned', note)
        # 上一个版本刚传完、列表里还没出现时文件又变了：它的 id 是知道的，一并删掉，免得稍后才冒出来
        hidden = self._unlisted(pending, copies) if pending and pending['fp'] != asset['a_fp'] else []
        olds = copies + hidden
        if olds:
            # 删除旧副本前先撤销 B 的持有记录：中断只会导致重传，不会丢副本；同时把旧副本记成“结果未知”，
            # 没删成而源文件随后被删时，仍认得出它是本插件的。
            # 只知道旧副本的 id、不知道它的内容时，指纹留空，不会与任何版本相等。
            claim = pending or (upload_marker(asset['b_fp'] or {'size': None, 'mtime_ns': None}, self.clock(),
                                              asset['b_fileid']) if asset['b_fp'] or asset['b_fileid'] else None)
            if not self.repository.record('b', asset, b_fp=None, b_fileid=None, b_pending=claim):
                return  # 期间 A 已变化
            self._forget_remote(asset)
            logger.info(fmt('115', '删除旧副本', '内容有变化，先删 %d 个旧副本（进入回收站）' % len(olds), subject=where(asset)))
            deleted = self._delete_copies(remote_dir, name, olds)
            if any(str(item['fileid']) not in deleted for item in copies):
                raise RemoteUnknown('delete_old_copy_failed')
            if hidden and str(hidden[0]['fileid']) not in deleted and self._await_index(asset):
                return  # 列表里还没出现、按 id 也没删成：先留着这个 id，等 115 索引跟上再处理
            listing = self._listing(remote_dir, max_age=0)
            if self._copies(listing, name):
                raise RemoteUnknown('old_copy_still_listed')
        folder = listing['folder'] if listing else self.remote.ensure_dir(remote_dir)
        if not self._fresh(mapping, asset):
            return self._defer('b', asset)
        self._upload(mapping, asset, folder, remote_dir, name)

    def _upload(self, mapping, asset, folder, remote_dir, name):
        """把条目上传到 115 目录 folder（路径 remote_dir）。上传前后都先把标记写进数据库，
        任何一步中断都不会丢掉已存到 115 上的副本；大文件随即确认，小文件攒一批再确认。"""
        pending = asset['b_pending']
        previous = pending if pending and pending['fp'] == asset['a_fp'] else None
        uploads = (previous.get('uploads', 1) if previous else 0) + 1
        if uploads > 1 or asset['a_fp'].get('size', 0) >= BIG_UPLOAD:  # 大文件和重传先记一笔，便于看进度
            logger.info(fmt('115', '开始上传', size_text(asset['a_fp'].get('size')),
                            '第 %d 次上传' % uploads if uploads > 1 else '', subject=where(asset)))
        # 先留下“正在上传”的标记再上传：没有得到结果（出错、插件被强制结束）而 115 其实已保存时，
        # 重试据此认领而不是重复上传，源文件若被删除也据此找到并删掉这个副本。
        # 重传时保留上一次上传的 id 与时间：它也可能更晚才出现。
        lost = lost_sizes(asset) | ({pending['fp'].get('size')} if pending else set())  # 之前的上传可能还会冒出来的副本
        began, result = self.clock(), None
        if previous is None or unanswered(previous):
            marker = upload_marker(asset['a_fp'], began, lost=lost)
        else:
            marker = dict(previous, lost=sorted((lost | {asset['a_fp'].get('size')}) - {None}))
        if not self.repository.mark_pending(asset, dict(marker, sending=True)):
            return  # 记录已不存在或映射已改：不上传
        try:
            result = self.remote.upload(folder, mapping.source / asset['relative'], name)
        finally:
            self._forget_listing(remote_dir, name=name)
            if result is None:
                # 上传的瞬间文件可能刚被改写：115 存下的也可能是现在这个大小
                size = (self.fs.observe(mapping.source, asset['relative']).fingerprint or {}).get('size')
                self.repository.mark_pending(asset, dict(marker, until=self.clock(),
                                                         lost=sorted({*marker['lost'], size} - {None})))
        if result is None:
            raise RemoteUnknown('upload_failed')
        # 在任何可能失败的操作之前先持久化已执行的上传，即使 A 期间已变化：
        # 副本无论如何都已存在于 B，不能被误认领，也不能成为孤儿。
        if not result.get('fileid'):
            lost.add(result.get('size'))  # 没有返回 id：实际上传的大小可能与记录的不同
        self.repository.mark_pending(asset, upload_marker(asset['a_fp'], self.clock(), result.get('fileid'), uploads,
                                                          lost, took=round(self.clock() - began, 1)))
        if not self._fresh(mapping, asset):
            # 上传期间 A 变了，副本可能不完整：保持未确认，由新版本的替换或删除路径清理。
            return
        self.repository.record('b', asset, b_state='verify', b_attempts=0, b_note='uploaded_unconfirmed',
                               updated_at=self.clock())
        if is_small(asset):
            with self.confirm_lock:
                self.unconfirmed.append((self.clock(), asset))
                self.confirming.add(asset['id'])
        else:
            self._confirm_uploaded(asset)

    def _confirm_uploaded(self, asset):
        """上传后列目录确认 115 上只有一份、大小正确。等待期间源文件又有变化的留给之后的处理。"""
        current = self.repository.get(asset['id'])
        if current is None or not current['b_pending'] or current['a_state'] != 'present' \
                or current['a_fp'] != asset['a_fp']:
            return
        path = self.mapping_by_id[asset['mapping']].remote / asset['relative']
        # 备注用上传前的：115 缺失后的补传要单独计数
        if not self._verify_pending(path.parent, path.name, dict(current, b_note=asset['b_note'])):
            raise RemoteUnknown('upload_not_listed')

    def _confirm_batch(self, upcoming=None):
        """把攒下的小文件一起确认：同一目录只需列一次。给出 upcoming（接下来要传的条目）时，
        没攒够、没等够、接下来也不是大文件就先不确认。"""
        with self.confirm_lock:
            batch = self.unconfirmed
            if upcoming is not None and not (batch and (
                    len(batch) >= CONFIRM_BATCH or self.clock() - batch[0][0] >= CONFIRM_WAIT
                    or not is_small(upcoming))):
                return
            self.unconfirmed = []
        for _, asset in batch:
            self._guard('b', asset, self._confirm_uploaded, asset)
            self.confirming.discard(asset['id'])

    def _delete_files(self, assets):
        """处理一批 A 已消失的条目：逐个核对并找出要删的 115 副本，合并为一次批量删除，再整批记录结果。"""
        plans, finished, roots = [], [], {}
        for asset in assets:
            if self.stop_event.is_set():
                raise Stopped('stopped')
            mapping = self.mapping_by_id.get(asset['mapping'])
            if mapping is None:
                continue
            if mapping.key not in roots:
                roots[mapping.key] = self._root_blocker('b', mapping)
            plan = self._guard('b', asset, self._delete_targets, mapping, asset, roots[mapping.key])
            if plan == 'already_gone':
                finished.append((asset, plan))
            elif plan is not None:
                plans.append((asset, plan))
        if not plans:
            return self._record_deleted(finished)
        items = [(remote_dir / name, item['fileid'], 'file') for _, (remote_dir, name, targets) in plans
                 for item in targets]
        busy = '删除115上的 %d 个文件' % len(items) if len(items) > 1 else plans[0][0]['relative']
        with self._working('b', busy, count=len(plans)):
            try:
                deleted = self.remote.delete_many(items)
            except Stopped:
                raise
            except Exception as error:
                if self.stop_event.is_set():
                    raise Stopped('stopped') from error
                logger.warning(fmt('115', '批量删除请求出错，逐个目录重新确认结果', error_detail(error)))
                deleted = set()
        relisted = {}
        for asset, plan in plans:
            note = self._guard('b', asset, self._deleted, asset, plan, deleted, relisted)
            if note:
                finished.append((asset, note))
        self._record_deleted(finished)

    def _delete_targets(self, mapping, asset, root=False):
        """核对 A 已消失的条目并找出属于本插件的 115 副本。
        返回 (远端目录, 文件名, 副本列表)；115 上已没有时返回 'already_gone'；暂不删除等已记录时返回 None。"""
        relative = PurePosixPath(asset['relative'])
        remote_dir, name = mapping.remote / relative.parent, relative.name  # 父目录为 . 时就是映射根
        if b_unseen(asset):
            self.repository.record('b', asset, b_state='absent', b_note='never_uploaded', updated_at=self.clock())
            return self._finish_missing(asset)
        blocker = self._delete_blocker('b', mapping, asset, root)
        if blocker:
            return self._later('b', asset, 'delete_planned', blocker)
        if not self._fresh(mapping, asset, checked=True):
            return self._defer('b', asset)
        ids = owned_ids(asset)
        copies = self._copies(self._listing(remote_dir, max_age=FRESH), name)
        targets = [c for c in copies if c['fileid'] in ids or claimed(asset, c)]
        targets += self._unlisted(asset['b_pending'], copies)
        if not targets:
            if self._await_index(asset):
                return None
            logger.info(fmt('115', '无需删除', '115上的同名文件不是本插件上传的，保留不动' if copies else '115上已不存在',
                            subject=where(asset)))
            return 'already_gone'
        self._forget_remote(asset)
        return remote_dir, name, targets

    @staticmethod
    def _unlisted(pending, copies):
        """待确认上传已知 id、但还没出现在目录列表里的副本（115 索引延迟）：可以直接按 id 删除。"""
        fileid = (pending or {}).get('fileid')
        return [{'fileid': fileid, 'hidden': True}] if fileid and all(str(c['fileid']) != str(fileid) for c in copies) else []

    def _late_upload(self, asset):
        """刚发出的上传在 115 列表里还没出现时，返回再次确认的时间；没有这样的上传或已等够时返回 None。"""
        at = (asset['b_pending'] or {}).get('at')
        return at + LATE_COPY if at is not None and at <= self.clock() < at + LATE_COPY else None

    def _await_index(self, asset):
        """刚发出的上传可能只是还没出现在 115 列表里时，推迟到那时再处理并返回 True。"""
        late = self._late_upload(asset)
        if late:
            self.repository.record('b', asset, b_next=late)
        return bool(late)

    def _deleted(self, asset, plan, deleted, relisted):
        """确认一个条目的删除结果，返回要记录的备注（由调用方整批记录），还要再确认时返回 None。有副本没删成功时实时列出目录
        （同一目录只列一次）确认：115 上仍在则记为失败，已不在（例如被其他程序先删了）按已删除收尾。"""
        remote_dir, name, targets = plan
        key = str(remote_dir)
        failed = [item for item in targets if str(item['fileid']) not in deleted]
        if failed:
            if key not in relisted:
                relisted[key] = {str(c['fileid']) for c in self._copies(self._listing(remote_dir, max_age=0), None)}
            if any(str(item['fileid']) in relisted[key] for item in failed):
                raise RemoteUnknown('delete_failed')
            if self._await_index(asset):
                return None  # 按 id 没删成、列表里也还没有：等 115 索引跟上再确认
            if any(item.get('hidden') for item in failed):
                # 始终没出现在列表里的，分不清是已不在还是请求失败：再试几次，仍不行就留给快照核对（见 _leftover）
                if asset['b_attempts'] + 1 < MAX_HIDDEN_DELETES:
                    raise RemoteUnknown('delete_failed')
                logger.info(fmt('115', '无需删除', '115上一直没有出现', subject=where(asset)))
                return 'already_gone'
        self._forget_listing(remote_dir)
        logger.info(fmt('115', '已删除', '进入回收站',
                        '含 %d 个同名副本' % len(targets) if len(targets) > 1 else '', subject=where(asset)))
        self.notifier.count('deleted_b')
        return 'deleted_to_recycle_bin'

    def _delete_copies(self, remote_dir, name, copies):
        """删除同一文件在 115 上的若干副本（合并为一次请求），返回已删除的 fileid 集合。"""
        deleted = self.remote.delete_many([(remote_dir / name, item['fileid'], 'file') for item in copies])
        self._forget_listing(remote_dir)
        return deleted

    def _leftover(self, asset, note):
        """源文件已删除、115 上仍可能冒出来的副本（没得到结果的上传，或始终没出现在列表里的上传）的标记，
        留到刷新快照时核对；没有或已跟踪够久时返回 None。"""
        pending, now = asset['b_pending'], self.clock()
        if not pending or (pending.get('left') and pending['at'] < now - LEFTOVER_KEEP):
            return None
        sizes = lost_sizes(asset) | ({pending['fp'].get('size')} if note == 'already_gone' else set())
        until = now if pending.get('sending') else pending.get('until', pending['at'])
        marker = upload_marker(pending['fp'], pending['at'] if pending.get('left') else now, lost=sizes,
                               until=until, left=True)
        return marker if marker['lost'] else None

    def _record_deleted(self, finished):
        """把 [(条目, 备注)] 的 B 整批记为已删除，清理已收尾的缺失条目并撤销其失败通知。"""
        if not finished:
            return
        stored = self.repository.record_many('b', [(asset, {
            'b_state': 'deleted', 'b_fp': None, 'b_fileid': None, 'b_pending': self._leftover(asset, note),
            'b_note': note, 'updated_at': self.clock()}) for asset, note in finished])
        done = [asset for (asset, _), ok in zip(finished, stored) if ok]
        self.repository.drop_finished(done)
        for asset in done:
            self._resolve_notice('b', asset)

    # ---- 115 快照 -------------------------------------------------------
    @_activity
    def request_index(self, force=False):
        """请求刷新快照：force=True 重建所有快照（页面按钮）；否则只重建过期的。"""
        self.notifier.touch()
        self.index_force = self.index_force or force
        self.index_requested.set()

    @_activity
    def index_once(self, force=False):
        """刷新过期的（强制时为全部）快照，并据此核对已同步的行。
        每个映射的生成、发布和核对都在 115 处理锁内进行：快照只在没有上传、删除进行时生成，
        反映的是稳定状态，一批 115 处理中途也不会冒出新快照。"""
        if self.index is None:
            return
        for m in self.config.mappings:
            if self.stop_event.is_set():
                break
            if force or self.index.stale(m):
                self.index_waiting = True  # 正在进行的上传批次见到后不再补入新条目，尽快让出锁
                with self.runtime.b_lock:
                    self.index_waiting = False
                    self._index_mapping(m)
        self.b_wake.set()

    def _index_mapping(self, m):
        """生成一个映射的快照，唤醒依据旧快照做出的计划，并核对已同步的行。"""
        self.notifier.touch()
        mode = MODE_LABEL.get(self.index.effective_mode()[0], '')
        logger.info(fmt('快照', '[%s] 开始生成115目录快照' % m.key, '方式：%s' % mode, '不下载文件', subject=m.remote))
        began = self.clock()
        try:
            snap = self.index.build(m)
            self.listings.clear()  # 快照比任何缓存的目录列表都新
            woken = self.repository.wake_planned(m.key)  # 计划是依据上一份快照做出的
            if woken:
                logger.info(fmt('快照', '[%s] 按新快照重新比对115计划' % m.key, subject='%d 个文件' % woken))
            logger.info(fmt('快照', '[%s] 115目录快照完成' % m.key, '%d 条' % len(snap.entries),
                            '方式：%s' % MODE_LABEL.get(snap.mode, snap.mode), took_text(self.clock() - began),
                            '目录树不可用，已改用逐个详细比对' if snap.mode != snap.requested else ''))
        except Exception as error:
            if isinstance(error, Stopped) or self.stop_event.is_set():
                return  # 插件正在停止，不算失败
            logger.warning(fmt('快照', '[%s] 115目录快照生成失败' % m.key, describe(error), '稍后自动重试'))
            self.repository.wake_planned(m.key, waiting_only=True)  # 等快照的新文件改用实时列目录，不再干等
            count = self.index.failures.get(m.key, (0, 0))[0]
            if count >= 3:
                note = self.index.describe().get(m.key, {}).get('note', '')
                self.notifier.warning('snapshot_' + m.key, '115快照暂不可用',
                    '%s：连续失败 %d 次，暂用目录实时查询' % (m.key, count), '稍后自动重试', note)
            return
        self._audit(m, snap)

    def _audit(self, mapping, snap):
        """用快照核对：已同步但 115 不再列出的行安排重新上传。
        缺失过多时视快照可疑（目录不对或导出不完整），忽略本次核对。"""
        synced = self.repository.synced_on_remote(mapping.key, before=snap.started_at)
        gone = [row_id for row_id, relative in synced if not snap.has(relative)]
        if len(gone) > AUDIT_SUSPECT:
            logger.warning(fmt('快照', '[%s] 快照可能有误，忽略本次核对' % mapping.key,
                               '%d/%d 个已同步文件不在115快照里，数量过多' % (len(gone), len(synced))))
            result = {'state': 'suspect', 'missing': len(gone), 'synced': len(synced), 'at': self.clock()}
            self.notifier.warning('audit_' + mapping.key, '115快照核对暂缓',
                '%s：%d/%d 个已同步文件未出现在快照中' % (mapping.key, len(gone), len(synced)),
                '已忽略本次核对，避免错误重传；请检查115目录与授权')
        else:
            if gone:
                logger.info(fmt('快照', '[%s] 已同步的文件在115上已不存在' % mapping.key,
                                '已安排重新上传' if self.config.writes else '试运行不处理', subject='%d 个文件' % len(gone)))
            elif synced:
                logger.info(fmt('快照', '[%s] 核对完成，115上都在' % mapping.key, subject='%d 个已同步文件' % len(synced)))
            if self.config.writes:
                if gone:
                    self.repository.mark_missing_on_remote(gone, self.clock())
                late = self.repository.sweep_leftovers(mapping.key, snap.has, snap.started_at - LEFTOVER_KEEP, self.clock())
                if self.config.upload_enabled:
                    late += self.repository.recheck_lost(
                        mapping.key, lambda relative: (snap.get(relative) or {}).get('duplicates', 1) > 1,
                        snap.started_at - LEFTOVER_KEEP, self.clock())
                if late:
                    logger.info(fmt('快照', '[%s] 发现迟到的上传副本' % mapping.key, '实时核对后清理多余的',
                                    subject='%d 个文件' % late))
            result = {'state': 'ok', 'missing': len(gone), 'synced': len(synced), 'at': self.clock(),
                      'applied': bool(gone and self.config.writes)}
        self.remote_audit = dict(self.remote_audit, **{mapping.key: result})  # 整体替换，读取方看到的始终是完整结果

    def _indexer(self):
        """快照线程主循环：收到请求或定时醒来后刷新快照。"""
        while not self.stop_event.is_set():
            self.index_requested.wait(60)
            with self.notifier.activity():
                self.index_requested.clear()
                if self.stop_event.is_set():
                    break
                force, self.index_force = self.index_force, False
                try:
                    self.index_once(force=force)
                    self.index.flush()
                except Exception:
                    logger.error('【快照】115目录快照处理出错', exc_info=True)
                    self._last_error('index', 'index_failed')

    # ---- 线程 -----------------------------------------------------------
    def _loop(self, step, event, label, idle=5.0):
        """通用工作线程循环：取满一批时几乎立即继续，否则等待事件或空闲超时。"""
        if label in ('b', 'c'):
            # 启动整理（revision 对齐、停放闲置行）完成前不处理，避免按旧 revision 工作。
            while not self.prepared.wait(1) and not self.stop_event.is_set():
                pass
        while not self.stop_event.is_set():
            more = False
            try:
                more = step()
            except Exception:
                logger.error('【%s】处理线程出错，稍后自动重试', TARGET_LABEL.get(label, '稳定'), exc_info=True)
                self._last_error(label, 'worker_failed_retrying')
            if more:
                self.stop_event.wait(0.02)
                continue
            event.wait(idle)
            event.clear()

    @_activity
    def prepare(self):
        """启动整理，在稳定线程上执行以保持插件启动迅速。"""
        self.notifier.touch()
        self.repository.realign()
        # 设置指纹只取与默认值不同的项：新版本加的设置项保持默认时不算配置变化。cookie 与115账号不影响计划，
        # 换账号由账号代数让115同步记录失效（见 Config.revision_b）。
        settings = self.config._hash(sorted(
            (f.name, sorted(v) if isinstance(v, (set, frozenset)) else v)
            for f in dataclasses.fields(self.config) if f.name not in self.UNPLANNED_SETTINGS
            for v in [getattr(self.config, f.name)] if f.default is dataclasses.MISSING or v != f.default))
        if self.scan_record.get('settings') != settings:
            logger.info('【启动】配置有变化，重新核对所有待执行的计划')
            self.repository.wake_planned()
            self._save_record(settings=settings)
        held = self.repository.clear_holds()
        if held:
            logger.info('【删除】旧版本暂扣的 %d 个删除将按正常流程处理（115上删除的文件进入回收站，可找回）', held)
        self.repository.reset_stability(self.clock(), self.settle)
        self.repository.park_idle()

    def _stability(self):
        """稳定线程入口：先执行启动整理，再循环执行 tick。"""
        try:
            self.prepare()
        except Exception:
            logger.error('【启动】启动准备出错', exc_info=True)
            self._last_error('startup', 'prepare_failed')
            self.notifier.warning('startup', '启动准备未完成', '暂不发送完成总结', '检查插件日志后重新启用')
        else:
            self.preparing = False
        self.prepared.set()
        self.b_wake.set()
        self.c_wake.set()
        self._loop(self.tick, self.wake, 'stability', idle=min(self.config.settle_seconds, 1.0))

    def _notification_status(self):
        """为汇总通知探测引擎是否仍在忙及被推迟的条目数。"""
        with self.subtree_lock:
            queued = self.full_scan or bool(self.subtrees) or self.scan_requested.is_set()
        if self.stop_event.is_set() or self.preparing or queued or self.index_requested.is_set():
            return {'busy': True}
        work = self.repository.notification_work(self.clock(),
            b_enabled=self.config.writes and (self.config.upload_enabled or
                self.config.delete_enabled and self.config.delete_b_enabled),
            c_enabled=self.config.writes and (self.config.copy_enabled or
                self.config.delete_enabled and self.config.delete_c_enabled))
        with self.status_lock:
            unhealthy = sum(state not in ('ready',) for state in self.status['roots'].values())
            watcher_errors = sum(state == 'failed_retrying' for state in self.status['watchers'].values())
        return {'busy': bool(work['pending'] or work['active']),
                'deferred': work['deferred'] + unhealthy + watcher_errors}

    def flush_notifications(self, force=False):
        """以当前引擎状态为探测，尝试发送汇总通知。"""
        return self.notifier.flush(force=force, probe=self._notification_status)

    def _scanner(self):
        """扫描线程主循环：发送通知、定期写心跳并执行待处理的扫描。"""
        beat = 0.0
        while not self.stop_event.is_set():
            self.notifier.flush_alerts()
            self.flush_notifications()
            if not 0 <= self.clock() - beat < HEARTBEAT:  # 时钟回退后也照常心跳
                beat = self.clock()
                self._save_record()
                try:
                    self._detect_remounts()
                except Exception:  # 绝不能让扫描线程退出
                    logger.error('【扫描】检查本地目录是否重新挂载时出错', exc_info=True)
            due = [key for key, at in list(self.scan_retry.items()) if self.clock() >= at]
            if due:
                for key in due:
                    self.scan_retry.pop(key, None)
                self.request_scan(due, reason='上次全量扫描未完成，自动重新扫描')
            if self.scan_requested.wait(0.5) and not self.stop_event.is_set():
                self._scan_pending()

    def _detect_remounts(self):
        """心跳时发现根目录换了身份（重新挂载、NFS/SMB 重连）：接受新身份并安排重新扫描核对。"""
        for m in self.config.mappings:
            if self.status['roots'].get(m.key) != 'unavailable' and self._accept_remount(m):
                self.request_scan([m.key], reason='本地目录重新挂载过')

    def _accept_remount(self, mapping):
        """根目录可以访问但身份变了时接受新身份，返回是否接受：先暂停删除再换身份，
        之后的全量扫描核对已知文件至少一半仍在且大小一致（_check_remount）才恢复删除。"""
        try:
            current = self.fs.identity(mapping.source)
        except OSError:
            return False  # 还不可访问：等它恢复
        if current == self.fs.roots.get(str(mapping.source)):
            return False
        self._root(mapping.key, 'awaiting_scan', 'root_remounted')
        self.remounted.add(mapping.key)
        if not self.fs.rebind(mapping.source):
            return False  # 刚好又变了或不可访问：保持暂停删除，下次再接
        logger.warning(fmt('扫描', '[%s] 本地目录重新挂载过' % mapping.key,
                           '重新扫描并核对已知文件后再恢复删除'))
        self._start_watcher(mapping)
        return True

    @_activity
    def _scan_pending(self):
        """执行待处理的扫描：有全量请求时全量扫描，否则逐个扫描目录。"""
        self.notifier.touch()
        self.scan_requested.clear()
        with self.subtree_lock:
            full, keys, self.full_scan, self.scan_keys = self.full_scan, self.scan_keys, False, None
            subtrees, self.subtrees = self.subtrees, set()
        try:
            if not full:
                for key, relative in sorted(subtrees):
                    mapping = self.mapping_by_id.get(key)
                    if mapping is not None and not self.stop_event.is_set():
                        self.scan_subtree(mapping, relative)
                return
            self.scan_once(keys)  # 全量扫描同时覆盖所有待扫描目录
            if keys is not None:  # 部分映射的扫描则不覆盖：保留其余目录
                for key, relative in subtrees:
                    if key not in keys:
                        self.request_subtree(self.mapping_by_id[key], relative)
        except Exception:
            logger.error('【扫描】扫描出错', exc_info=True)
            self._last_error('scan', 'scan_failed')

    def _watch(self, mapping):
        """监控线程：实时监控映射源目录并交给 hint。网络盘与远程 FUSE 自动用轮询（跨主机的文件事件传不过来）；
        出错时性能模式先降级为轮询，之后按退避间隔自动重试，期间补一次全量扫描，不会就此停止监控。"""
        from watchfiles import watch, Change
        forced = self.config.watch_mode == 'compatibility'
        polling = forced or is_network_fs(self.fstype.get(mapping.key))
        if polling and not forced:
            logger.info(fmt('监控', '[%s] 本地目录在网络盘或远程挂载上，自动使用兼容模式（轮询）' % mapping.key,
                            '挂载类型：%s' % self.fstype.get(mapping.key)))
        failures = 0  # 轮询也出错的连续次数，决定重试等待
        while not self.stop_event.is_set():
            with self.status_lock:
                self.status['watchers'][mapping.key] = 'polling' if polling else 'native_requested'
            logger.info(fmt('监控', '[%s] 开始实时监控' % mapping.key,
                            '兼容模式，每 %g 秒轮询' % self.config.poll_seconds if polling else '性能模式，系统文件事件',
                            subject=mapping.source))
            try:
                for changes in watch(mapping.source, stop_event=self.stop_event, recursive=True,
                                     watch_filter=None, force_polling=polling,
                                     poll_delay_ms=int(self.config.poll_seconds * 1000),
                                     debounce=300, step=50, rust_timeout=500, ignore_permission_denied=True):
                    failures = 0
                    # 目录的修改事件只是子项变化带来的 mtime 更新，子项自有事件。
                    paths = [path for kind, path in changes if not (kind == Change.modified and Path(path).is_dir())]
                    try:
                        self.hint_many(paths, 'filesystem')
                    except Exception as error:  # 例如数据库短暂繁忙：继续监控并补扫这些变化所在的目录
                        logger.warning(fmt('监控', '处理文件变化失败，稍后补扫所在目录',
                                           type(error).__name__, subject='%d 个变化' % len(paths)))
                        for parent in {Path(path).parent for path in paths}:
                            if parent != mapping.source and mapping.source in parent.parents:
                                self.request_subtree(mapping, parent.relative_to(mapping.source).as_posix())
                            else:
                                self.request_scan([mapping.key], reason='处理文件变化失败')
                return  # 正常结束只因收到停止信号
            except Exception as error:
                if self.stop_event.is_set():
                    return
                text = str(error)
                hint = ''
                if 'inotify' in text.lower() or ('watch' in text.lower() and 'limit' in text.lower()):
                    hint = '目录太多超过了系统的 inotify 上限，可在宿主机执行 sysctl -w fs.inotify.max_user_watches=524288'
                with self.status_lock:
                    self.status['watchers'][mapping.key] = 'failed_retrying'
                if not polling:
                    polling = True
                    logger.warning(fmt('监控', '[%s] 性能模式出错，改用兼容模式（轮询）继续监控' % mapping.key,
                                       error_detail(error), hint))
                else:
                    wait = min(backoff(failures), WATCH_RETRY_MAX)
                    failures += 1
                    logger.warning(fmt('监控', '[%s] 实时监控出错' % mapping.key, error_detail(error), hint,
                                       '%s后重试' % duration_text(wait)))
                    if self.stop_event.wait(wait):
                        return
                self.request_scan([mapping.key], reason='实时监控中断期间可能漏掉变化')

    def start(self):
        """启动各工作与监控线程，并沿用上次扫描结果或安排启动扫描。"""
        if self.threads:
            raise RuntimeError('Engine already started')
        self.preparing = True
        self.notifier.touch()
        self.status['running'] = True
        targets = [(self._stability, ()), (self._scanner, ()),
                   (self._loop, (self.run_c, self.c_wake, 'c')),
                   (self._loop, (self.run_b, self.b_wake, 'b'))]
        if self.index is not None:
            targets.append((self._indexer, ()))
            self.index_requested.set()
        healthy = [m for m in self.config.mappings if self.fs.healthy(m.source)]
        resumed = self._resumable()
        for key in resumed:
            self._root(key, 'ready')
        if resumed:
            logger.info(fmt('启动', '短暂重启，沿用上次全量扫描结果',
                            '%d 秒内重启且目录和文件规则未变，不重新扫描' % SHORT_RESTART, subject=mappings_text(resumed)))
            with self.status_lock:
                self.status['resumed'] = sorted(resumed)
                info = self.scan_record.get('last_scan_info')
                if isinstance(info, dict) and {'started', 'seconds', 'files', 'changes'} <= set(info):
                    self.status['last_scan_info'] = dict(info)
        self._save_record()
        rest = [m.key for m in self.config.mappings if m.key not in resumed]
        if rest:
            self.request_scan(None if not resumed else rest, reason='插件启动，建立本地文件基准')
        for target, args in targets:
            thread = threading.Thread(target=target, args=args, daemon=True, name='localmirror115')
            self.threads.append(thread)
            thread.start()
        for mapping in healthy:
            self._start_watcher(mapping)

    def stop(self, timeout=10):
        """停止引擎并在超时内等待线程退出；全部退出时返回 True。"""
        self.notifier.suspend()
        with self.subtree_lock:
            incomplete_scan = self.full_scan or bool(self.subtrees) or self.scan_requested.is_set()
        with self.status_lock:
            incomplete_scan = incomplete_scan or bool(self.status['scan']) or self.preparing
        self.stop_event.set()
        for event in (self.wake, self.b_wake, self.c_wake, self.scan_requested, self.index_requested):
            event.set()
        deadline = time.monotonic() + timeout
        for thread in self.threads:
            thread.join(max(0, deadline - time.monotonic()))
        stopped = all(not thread.is_alive() for thread in self.threads)
        with self.status_lock:
            self.status['running'] = not stopped
        if self.index is not None:
            self.index.flush()
        # 排队中或被中断的扫描在短暂热重载后也必须被重新发现。
        self._save_record(**({'scans': {}} if incomplete_scan else {}))
        self.runtime.stopped_at = self.clock()
        if stopped:
            logger.info('【停止】同步引擎已停止')
        else:
            logger.warning('【停止】有文件正在上传，等它完成后工作线程再退出')
        return stopped

    def snapshot(self):
        """返回供页面展示的状态副本，附带快照索引、限流器状态和处理速率。"""
        with self.status_lock:
            out = copy.deepcopy(self.status)
        if self.index is not None:
            mode, note = self.index.effective_mode()
            out['remote_index'] = {'mode': mode, 'note': note, 'mappings': self.index.describe(),
                                   'audit': copy.deepcopy(self.remote_audit)}
        out['limiter'] = self.limiter.state()
        now = self.clock()
        out['rate'] = {t: sum(1 for at in list(times) if now - at <= RATE_WINDOW) / RATE_WINDOW
                       for t, times in self.done_times.items()}
        out['now'] = now
        return out
