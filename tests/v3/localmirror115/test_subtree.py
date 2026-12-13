"""子目录扫描测试：删除目录只把它自己的文件记为缺失，名字前缀相同的兄弟目录不受影响。"""


def _drain(h):
    """不启动线程，直接执行扫描线程会处理的子目录请求。"""
    full, h.engine.full_scan = h.engine.full_scan, False
    subtrees, h.engine.subtrees = h.engine.subtrees, set()
    for key, relative in sorted(subtrees):
        h.engine.scan_subtree(h.engine.mapping_by_id[key], relative)
    return full, subtrees


def test_removed_directory_marks_only_its_files_missing(harness):
    """删除目录只把其中文件标记为缺失，不影响同前缀的其他目录。"""
    h = harness()
    h.write('Gone/a.nfo', b'x')
    h.write('Gone/b.nfo', b'x')
    h.write('Gone_but_not_this/c.nfo', b'x')   # 名称前缀相同，但不是同一目录
    h.settle()
    for name in ('a.nfo', 'b.nfo'):
        (h.a / 'Gone' / name).unlink()
    (h.a / 'Gone').rmdir()
    assert h.engine.hint(str(h.a / 'Gone'), 'filesystem')
    full, _ = _drain(h)
    assert not full
    h.clock.advance(10)
    h.engine.tick()
    assert h.asset('Gone/a.nfo')['a_state'] == 'missing' and h.asset('Gone/b.nfo')['a_state'] == 'missing'
    assert h.asset('Gone_but_not_this/c.nfo')['a_state'] == 'present'
