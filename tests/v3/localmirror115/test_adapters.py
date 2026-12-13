"""115 适配器测试：目录缓存（已删除、重建、过期的目录），并发与索引延迟时不重复建目录，网络错误的归类。"""
from pathlib import PurePosixPath
from types import SimpleNamespace

from app.plugins.localmirror115 import adapters
from app.plugins.localmirror115.adapters import Host115


class Chain:
    """宿主存储链（StorageChain）替身：按路径保存目录（id 与子项），记录每次调用。
    get_folder、upload_file 等方法都转给 run_module_strict 按方法名处理，子类只需改写这一个方法。
    与实测的 115 一致：按已删除目录的 id 列出时不报错，返回空列表。"""
    def __init__(self):
        """初始化空的目录表与调用记录。"""
        self.dirs, self.calls, self.next_id = {}, [], 100

    def mkdir(self, path):
        """创建目录（含上级目录），返回其 id。"""
        for parent in reversed(PurePosixPath(path).parents):
            if str(parent) != '/' and str(parent) not in self.dirs:
                self.mkdir(str(parent))
        self.next_id += 1
        self.dirs[path] = {'fileid': str(self.next_id), 'files': []}
        return self.dirs[path]['fileid']

    def run_module_strict(self, method, **kwargs):
        """按路径查询目录，或按目录 id 列出子项。"""
        self.calls.append(method)
        if method == 'get_file_item_strict':
            folder = self.dirs.get(str(kwargs['path']))
            item = SimpleNamespace(type='dir', fileid=folder['fileid'], path=str(kwargs['path']), name='') \
                if folder else None
            return SimpleNamespace(item=item)
        fileid = kwargs['fileitem'].fileid
        path = next((key for key, folder in self.dirs.items() if folder['fileid'] == fileid), None)
        if path is None:
            return []  # 实测：已删除目录的 id 列出为空，而不是报错
        children = [SimpleNamespace(name=PurePosixPath(key).name, type='dir', fileid=folder['fileid'],
                                    path=key + '/', size=None, modify_time=None)
                    for key, folder in self.dirs.items() if str(PurePosixPath(key).parent) == path]
        files = [SimpleNamespace(name=name, type='file', fileid=name, path=path + '/' + name, size=1,
                                 modify_time=None) for name in self.dirs[path]['files']]
        return children + files

    def get_file_item_strict(self, **kwargs):
        """与 StorageChain 一致：直接返回条目，确认不存在时返回 None。"""
        return self.run_module_strict('get_file_item_strict', **kwargs).item

    def __getattr__(self, method):
        """存储链的其他方法（get_folder、upload_file、delete_file）按方法名转给 run_module_strict。"""
        if method.startswith('_'):
            raise AttributeError(method)
        return lambda **kwargs: self.run_module_strict(method, **kwargs)


def remote(chain):
    """用替身存储链创建 Host115。"""
    return Host115('u115', chain, SimpleNamespace)


def test_deleted_directory_is_not_mistaken_for_an_empty_one():
    """缓存的目录在 115 上被删除后，按旧 id 列出为空：按路径重新确认，得出“不存在”。"""
    chain = Chain()
    chain.mkdir('/m/Show')
    chain.dirs['/m/Show']['files'].append('e1.mkv')
    host = remote(chain)
    assert host.list_dir('/m/Show')['entries']
    del chain.dirs['/m/Show']
    assert host.list_dir('/m/Show') is None
    assert '/m/Show' not in host.folders


def test_directory_recreated_with_a_new_id_is_followed():
    """目录被删除后又以新 id 重建：按路径查到新 id 并改用它。"""
    chain = Chain()
    chain.mkdir('/m/Show')
    chain.dirs['/m/Show']['files'].append('old.mkv')
    host = remote(chain)
    host.list_dir('/m/Show')
    del chain.dirs['/m/Show']
    chain.mkdir('/m/Show')
    chain.dirs['/m/Show']['files'].append('new.mkv')
    assert [e['name'] for e in host.list_dir('/m/Show')['entries']] == ['new.mkv']


def test_cached_directory_expires(monkeypatch):
    """目录缓存过期后按路径重新确认（目录可能被移动）。"""
    chain = Chain()
    chain.mkdir('/m/Show')
    chain.dirs['/m/Show']['files'].append('e1.mkv')
    host = remote(chain)
    now = [1000.0]
    monkeypatch.setattr(adapters.time, 'monotonic', lambda: now[0])
    host.list_dir('/m/Show')
    now[0] += adapters.FOLDER_TTL + 1
    chain.calls.clear()
    host.list_dir('/m/Show')
    assert chain.calls == ['get_file_item_strict', 'list_files']


def test_concurrent_uploads_into_a_new_folder_create_it_once():
    """两个上传同时要用同一个新目录：只建一次，第二个直接用第一个建好的（115 索引未生效时不会再建一个同名目录）。"""
    import threading
    import time

    class SlowChain(Chain):
        """get_folder 稍慢，且每次调用都会新建一个目录（模拟 115 索引尚未生效时的重复创建）。"""
        def run_module_strict(self, method, **kwargs):
            """get_folder 每次返回一个新 id，其余照旧。"""
            if method == 'get_folder':
                self.calls.append(method)
                time.sleep(0.05)
                self.next_id += 1
                return SimpleNamespace(type='dir', fileid=str(self.next_id), path=str(kwargs['path']), name='')
            return super().run_module_strict(method, **kwargs)

    chain = SlowChain()
    host = remote(chain)
    results = []
    threads = [threading.Thread(target=lambda: results.append(host.ensure_dir('/m/New/Season 1').fileid))
               for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert chain.calls.count('get_folder') == 1 and len(set(results)) == 1


def test_network_errors_from_the_host_are_remote_failures():
    """宿主调用中的网络中断、超时归为115请求失败（结果不明），并计入风控冷却的失败次数。"""
    import pytest
    from app.plugins.localmirror115.adapters import RateLimiter, RemoteUnknown

    class BrokenChain(Chain):
        """所有调用都因网络中断失败。"""
        def run_module_strict(self, method, **kwargs):
            """模拟连接被重置。"""
            raise ConnectionError('reset by peer')

    host = Host115('u115', BrokenChain(), SimpleNamespace, limiter=RateLimiter(qps=0, failure_threshold=3))
    failures = []
    host.limiter.failure = lambda: failures.append(1)
    with pytest.raises(RemoteUnknown) as caught:
        host.upload(SimpleNamespace(fileid='1'), '/tmp/x.nfo', 'x.nfo')
    assert str(caught.value) == 'remote_call_failed' and isinstance(caught.value.__cause__, ConnectionError)
    assert failures == [1]


def test_new_folder_is_not_created_again_while_the_index_lags():
    """刚建好的目录在115索引生效前按路径查不到、按 id 列出为空：仍按这个目录处理，下一个文件不会再建一个同名目录。"""
    class LaggyChain(Chain):
        """get_folder 每次都会新建目录；按路径查询一律查不到（索引未生效）；按 id 列出为空。"""
        def run_module_strict(self, method, **kwargs):
            """模拟115索引延迟。"""
            self.calls.append(method)
            if method == 'get_folder':
                self.next_id += 1
                return SimpleNamespace(type='dir', fileid=str(self.next_id), path=str(kwargs['path']), name='')
            if method == 'get_file_item_strict':
                return SimpleNamespace(item=None)
            return []

    chain = LaggyChain()
    host = remote(chain)
    first = host.ensure_dir('/m/New Show/Season 1')
    listing = host.list_dir('/m/New Show/Season 1')
    assert listing is not None and listing['folder'].fileid == first.fileid and listing['entries'] == []
    assert host.ensure_dir('/m/New Show/Season 1').fileid == first.fileid
    assert chain.calls.count('get_folder') == 1
    host.forget_folders('/m/New Show')
    assert host.list_dir('/m/New Show/Season 1') is None  # 目录被删除后不再沿用
