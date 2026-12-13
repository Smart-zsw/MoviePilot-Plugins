"""日志检查：出错日志写明原因，但隐去链接和凭据。"""
import logging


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
