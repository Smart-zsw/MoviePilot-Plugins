"""日志与源码检查：出错日志隐去链接和凭据，每个错误码都有中文说明，同一个类里没有同名方法。"""
import logging
import re
from pathlib import Path


def test_failure_log_has_details_without_links_or_secrets(harness, caplog):
    """出错时日志写明原因和异常详情，便于排查，但隐去链接和凭据。"""
    caplog.set_level(logging.DEBUG, logger='localmirror115')
    h = harness(mode='sync', upload_enabled=True)
    h.write('S/e1.mkv', b'video')
    h.settle()

    def broken(*args, **kwargs):
        """模拟上传时网络出错，异常文本带签名链接和 token。"""
        raise ConnectionError('reset by peer https://cdn.115.com/x?sign=abc token=secret123')
    h.remote.upload = broken
    h.engine.run_b()
    failure = [r.getMessage() for r in caplog.records if '处理失败' in r.getMessage()]
    assert len(failure) == 1 and failure[0].startswith('【115】处理失败：[tv] S/e1.mkv（115请求失败，ConnectionError')
    assert 'reset by peer' in failure[0] and '第 1 次失败，1 分钟后自动重试）' in failure[0]
    assert 'secret123' not in failure[0] and 'sign=abc' not in failure[0] and 'cdn.115.com' not in failure[0]


def test_every_error_code_has_a_chinese_label():
    """插件抛出的每个错误码都有中文说明，日志、通知和状态页不会出现英文代码。"""
    from app.plugins.localmirror115.log import NOTE_LABELS
    source = Path(__file__).parents[3] / 'plugins.v3' / 'localmirror115'
    codes = set()
    for path in source.glob('*.py'):
        codes |= set(re.findall(r"(?:RemoteUnknown|RemoteConflict|OutputError|OSError|Stopped)\('([a-z0-9_]+)'\)",
                                path.read_text(encoding='utf-8')))
    assert codes and not codes - set(NOTE_LABELS), sorted(codes - set(NOTE_LABELS))


def test_no_class_defines_a_method_twice():
    """同一个类里不能有同名方法（后定义的会悄悄覆盖前一个）。"""
    import ast
    source = Path(__file__).parents[3] / 'plugins.v3' / 'localmirror115'
    for path in source.glob('*.py'):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node, ast.ClassDef):
                names = [item.name for item in node.body if isinstance(item, ast.FunctionDef)]
                assert len(names) == len(set(names)), (path.name, node.name)
