"""一轮 115 上传的待传队列：多路上传时大小文件分开取，并随时补入本轮开始后才到期的条目。"""
import collections
import threading

REFILL_SECONDS = 5  # 两次查询新到期条目的最短间隔


class UploadQueue:
    """大文件主要耗在读盘算校验，小文件主要耗在等 115 限速，两者同时传互不耽误：
    一路优先取小文件，其余优先取大文件，自己那类没有时先补入新到期的，再取另一类。
    有更急的事（115 删除、重建快照）等着时不再开始新的大文件，正在传的大文件传完就关闭队列，剩余条目留到下一轮；
    等大文件传完的期间，小文件照常上传。"""

    def __init__(self, assets, refill, is_small, urgent, clock):
        """refill(held) 返回当前到期、id 不在 held 里的上传条目；is_small(asset) 判断是否小文件；
        urgent() 判断是否有更急的事等着。"""
        self.refill, self.is_small, self.urgent, self.clock = refill, is_small, urgent, clock
        self.changed = threading.Condition()
        self.queues = {True: collections.deque(), False: collections.deque()}
        self.held = set()     # 排队中或正在处理的条目 id
        self.running = {True: 0, False: 0}  # 正在处理的小文件数、大文件数
        self.closed = self.yielded = False
        self.refill_at = clock() + REFILL_SECONDS
        self._add(assets)

    def _add(self, assets):
        """把条目按大小分到两个队列。"""
        for asset in assets:
            self.held.add(asset['id'])
            self.queues[self.is_small(asset)].append(asset)

    def take(self, small):
        """取下一个条目，small 为 True 时优先取小文件；没有可取的返回 None。取到的处理完必须调用 finish。"""
        with self.changed:
            if self.closed:
                return None
            due = not self.queues[small] and self.clock() >= self.refill_at
            urgent = (due or any(self.queues.values())) and self.urgent()
            if urgent and not self.running[False]:
                self.yielded = True
                self.close()
                return None
            if due:
                self._add(self.refill(self.held))
                self.refill_at = self.clock() + REFILL_SECONDS
            for kind in (True,) if urgent else (small, not small):
                if self.queues[kind]:
                    self.running[kind] += 1
                    return self.queues[kind].popleft()
            return None

    def finish(self, asset):
        """一个条目处理完：之后它再次到期（重试、又有变化）时可以重新加入。"""
        with self.changed:
            self.running[self.is_small(asset)] -= 1
            self.held.discard(asset['id'])
            self.changed.notify_all()

    def wait(self):
        """暂时没有可取的：其他路还在传就等一会儿再看有没有新到的，返回 True；都传完了或已关闭返回 False。"""
        with self.changed:
            if self.closed or not (any(self.running.values()) or any(self.queues.values())):
                return False
            self.changed.wait(1)
            return True

    def close(self):
        """不再取新条目；正在处理的照常完成。"""
        with self.changed:
            self.closed = True
            for queue in self.queues.values():
                queue.clear()
            self.changed.notify_all()
