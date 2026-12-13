"""测试引导与公共夹具：有同级 MoviePilot 后端时用真实宿主导入插件，否则只导入纯逻辑与流程模块；提供假宿主与流程工厂。"""
import importlib
import sys
import types
from pathlib import Path

import pytest

from ..._bootstrap import prepare_v3_backend

PLUGINS_DIR = Path(__file__).resolve().parents[3] / 'plugins.v3'


def install_plugin_package():
    """有 MoviePilot 后端时按生产方式导入整个插件；没有时只登记插件包路径，不执行 __init__.py，

    这样纯逻辑与流程模块（core、service、web）不依赖任何宿主替身，也不影响其他插件测试安装的替身。
    """
    if prepare_v3_backend():
        importlib.import_module('app.plugins.mediarequest')
        return
    for name, path in (('app', None), ('app.plugins', PLUGINS_DIR), ('app.plugins.mediarequest',
                                                                     PLUGINS_DIR / 'mediarequest')):
        module = sys.modules.get(name)
        if module is None:
            module = sys.modules[name] = types.ModuleType(name)
            module.__path__ = []
        if path is not None and str(path) not in module.__path__:
            module.__path__.append(str(path))


install_plugin_package()

from app.plugins.mediarequest.core import ALLOWED, QUIET_SECONDS, Addr, Settings, Store  # noqa: E402
from app.plugins.mediarequest.service import Service  # noqa: E402

MOVIE = {'key': 'tmdb:1', 'source': 'tmdb', 'id': '1', 'type': '电影', 'title': '沙丘：第二部', 'year': '2024',
         'poster': None}
SHOW = {'key': 'tmdb:2', 'source': 'tmdb', 'id': '2', 'type': '电视剧', 'title': '某剧', 'year': '2023', 'poster': None}


class FakeHost:
    """假宿主：记录发出的消息，按测试设定返回搜索、下载、订阅结果；后台任务立即执行。"""

    def __init__(self):
        """初始化可由测试修改的返回值。"""
        self.sent = []
        self.candidates = []  # 发出的影片候选列表：(接收人, 说明, 影片身份键列表)
        self.medias = (None, [MOVIE])
        self.library = (False, {'exists': False, 'category': '', 'seasons': {}})
        self.hold = False  # 为真时识别、搜索、提交这类任务先排着（held），模拟排队；shutdown() 取消它们
        self.held = []
        self.existing_sid = None
        self.existing_state = 'R'
        self.following = []  # 整部剧已在订阅中的季
        self.resources = [({'site': '甲站', 'team': 'AAA', 'title': 'Res.A', 'size': 1.0, 'seeders': 5}, 'ctx-a')]
        self.download_result = ('hash-a', None)
        self.downloads = []
        self.subscribe_result = (101, 'S', None)
        self.subscribed = []
        self.sources = ['家里', '电报']  # 已启用的通知实例
        self.during_download = None  # 下载返回前要执行的动作，用于模拟宿主先发出下载事件

    @staticmethod
    def callback(data):
        """按钮回调数据。"""
        return '[PLUGIN]MediaRequest|' + data

    def send(self, addr, title, text, buttons=None, image=None, link=None, reply=True):
        """记录消息。"""
        self.sent.append((addr.key, title or '', text or ''))

    def spawn(self, work, lane='task', on_drop=None):
        """立即执行后台任务；hold 为真时 task 任务先排着。"""
        if self.hold and lane == 'task':
            self.held.append((work, on_drop))
        else:
            work()

    def shutdown(self):
        """插件停用：排着的任务取消并收尾。"""
        held, self.held = self.held, []
        for _, on_drop in held:
            if on_drop:
                on_drop()

    def send_medias(self, addr, title, medias):
        """记录发出的影片候选列表。"""
        self.candidates.append((addr.key, title, [m['key'] for m in medias]))
        return True

    def search_media(self, keyword):
        """返回设定的候选影片。"""
        return self.medias

    def library_state(self, media, season):
        """返回设定的媒体库情况。"""
        return self.library

    def subscribed_seasons(self, media):
        """返回设定的已在订阅中的季。"""
        return list(self.following)

    def find_subscription(self, media, season):
        """返回设定的已有订阅与状态。"""
        return (self.existing_sid, self.existing_state) if self.existing_sid is not None else (None, None)

    def search_resources(self, media, season, rule_groups=None):
        """返回设定的资源。"""
        return list(self.resources)

    def download(self, context, username):
        """记录下载并返回设定结果。"""
        self.downloads.append((context, username))
        if self.during_download:
            self.during_download()
        return self.download_result

    def subscribe(self, media, season, username, params=None, enable=False):
        """记录订阅的季并返回设定结果。"""
        self.subscribed.append(season)
        return self.subscribe_result

    def notify_admins(self, title, text, image=None, buttons=None, source=None, save_history=True):
        """记录交给 MoviePilot 按通知设置发给管理员的消息；source 为空表示发往所有渠道。"""
        self.sent.append(('MP:%s' % (source or '*'), title or '', text or ''))

    def notification_sources(self):
        """已启用的通知实例。"""
        return list(self.sources)

    def to_admin(self, source='*'):
        """交给 MoviePilot 发给管理员的消息全文列表；source 为某个实例时只看只发往它的同步消息。"""
        return ['%s %s' % (title, text) for key, title, text in self.sent if key == 'MP:%s' % source]

    @staticmethod
    def subscription_link(media):
        """订阅页链接。"""
        return 'http://mp/#/subscribe'

    def messages_to(self, addr):
        """发给某人的消息全文列表。"""
        return ['%s %s' % (title, text) for key, title, text in self.sent if key == addr.key]


class Clock:
    """可拨动的时钟。"""

    def __init__(self, now=1_000_000.0):
        """初始时间。"""
        self.now = now

    def __call__(self):
        """当前时间。"""
        return self.now


ADMIN = Addr('微信', '家里', 'admin')
TG = Addr('Telegram', '电报', '42')  # 管理员的另一个渠道账号（未绑定时是陌生人）
MOM = Addr('微信', '家里', 'mom')
DAD = Addr('微信', '家里', 'dad')


@pytest.fixture
def env():
    """一套流程：已绑定聊天账号的管理员、两位已允许的求片人；返回 (service, host, clock, saved)。"""
    saved = {}
    store = Store(lambda: None, lambda data: saved.update(data=data))
    clock = Clock()
    host = FakeHost()
    service = Service(host, store, Settings.parse({'enabled': True}), clock)
    store.bind_owner(ADMIN, '老大', clock())
    for addr, name in ((MOM, '妈妈'), (DAD, '爸爸')):
        store.add_requester(addr, ALLOWED, clock(), name=name)
    return service, host, clock, saved


def settle(service, clock):
    """让入库合并缓冲静默到期并发出。"""
    clock.now += QUIET_SECONDS + 1
    service.tick()


def ask(service, addr, keyword='沙丘', pick='1'):
    """求片并确认第一个候选，返回最新的请求。"""
    service.handle_text(addr, '#求片 %s' % keyword)
    service.handle_text(addr, '#%s' % pick)
    return max(service.store.data['requests'].values(), key=lambda r: r['id'])
