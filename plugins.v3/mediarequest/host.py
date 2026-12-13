"""MoviePilot 对接层：只调用宿主给插件开放的公开接口（app.sdk.*、app.chain 的稳定门面与 app.schemas）。"""
import threading

from app.chain.download import DownloadChain
from app.chain.media import MediaChain
from app.chain.search import SearchChain
from app.chain.subscribe import SubscribeChain
from app.schemas import Message
from app.schemas.types import MediaType, MessageType, NotificationChannel
from app.sdk import queries
from app.sdk.config import settings
from app.sdk.media import MetaInfo, build_media_key, resolve_media_identity
from app.sdk.services import NotificationHelper, RuleHelper

from .core import media_label
from .rules import resource_features

_TYPES = {MediaType.MOVIE.value: MediaType.MOVIE, MediaType.TV.value: MediaType.TV}
FOUND_LIMIT = 200    # 留给候选列表的识别结果超过这么多就清空重来
# 后台任务同时运行的上限，按用途分开：识别、搜索、提交可能要几分钟，不能占住发消息的名额
LANES = {'task': 8, 'send': 4}


def media_dict(info):
    """把 MediaInfo 转成可持久化的影片字典；不是电影或电视剧、或没有身份时返回 None。"""
    mtype = getattr(info, 'type', None)
    if mtype not in (MediaType.MOVIE, MediaType.TV):
        return None
    source, media_id = resolve_media_identity(media=info)
    key = build_media_key(source, media_id)
    if not key:
        return None
    poster = info.get_poster_image() if hasattr(info, 'get_poster_image') else getattr(info, 'poster_path', None)
    return {'key': key, 'source': getattr(source, 'value', source), 'id': str(media_id), 'type': mtype.value,
            'title': info.title, 'year': info.year, 'poster': poster, 'link': getattr(info, 'detail_link', '') or ''}


def media_key_of(info):
    """MediaInfo、订阅快照或字典的影片身份键；拿不到时返回空串。"""
    if info is None:
        return ''
    return build_media_key(*resolve_media_identity(media=info))  # SDK 同时支持对象与字典


class Host:
    """求片审批流程使用的 MoviePilot 能力。"""

    def __init__(self, post, post_medias, plugin_id):
        """post 是插件基类的 post_message（没给链接时补上插件页面的链接）；post_medias 是插件基类自带处理链的
        post_medias_message（发影片候选列表，基类没有对应的发送方法）；plugin_id 是插件实际的类名（分身有自己的名字）。"""
        self._post = post
        self._post_medias = post_medias
        self.plugin_id = plugin_id
        self._found = {}  # 影片身份键 → 最近识别出的 MediaInfo，发候选列表时用
        self._found_lock = threading.Lock()
        self._gates = {lane: threading.BoundedSemaphore(limit) for lane, limit in LANES.items()}
        self._closed = False
        self._queued = {}  # 还没开始的 task 任务 → 取消时的收尾函数
        self._lock = threading.Lock()

    # ---------- 消息 ----------
    def callback(self, data):
        """按钮回调数据；MoviePilot 把以 [PLUGIN]插件ID| 开头的回调交给对应插件。"""
        return '[PLUGIN]%s|%s' % (self.plugin_id, data)

    @staticmethod
    def _target(addr, reply):
        """定向发送的收件参数。reply 为真时回到对方发指令的会话（群里就地回复）；为假时是给本人的通知，
        发到哪个会话由 MoviePilot 按该渠道的配置决定。"""
        return {'channel': NotificationChannel(addr.channel), 'userid': addr.userid, 'source': addr.source,
                'save_history': False, 'original_chat_id': addr.chat if reply else None,
                'delivery_kind': 'reply' if reply else None}

    def send(self, addr, title, text, buttons=None, image=None, link=None, reply=True):
        """按渠道、通知实例和用户 ID 定向发送一条消息；link 是影片详情页时，点开消息就是它。"""
        self._post(title=title, text=text, image=image, link=link, buttons=buttons, **self._target(addr, reply))

    def send_medias(self, addr, title, medias):
        """用 MoviePilot 自己的影片候选列表回复，title 是列表上方的说明：每部影片链到它来源的详情页（TMDB、豆瓣等），
        企业微信是一组图文卡片，Telegram 等是带链接的片名。识别结果已不在时返回 False，由调用方改发文字。"""
        with self._found_lock:
            infos = [self._found.get(media['key']) for media in medias]
        if not all(infos):
            return False
        self._post_medias(Message(title=title, **self._target(addr, True)), medias=infos)
        return True

    def notify_admins(self, title, text, image=None, buttons=None, source=None, save_history=True):
        """以插件消息发出、不指定接收人，由 MoviePilot 按各渠道勾选的消息类型与规则投递给管理员；
        source 为通知实例名时只发往这一个渠道实例。同步到其他渠道的对话不写进消息中心（save_history=False）。"""
        self._post(mtype=MessageType.Plugin, title=title, text=text, image=image, source=source, buttons=buttons,
                   save_history=save_history)

    @staticmethod
    def notification_sources():
        """已启用的通知实例名称。"""
        return list(NotificationHelper().get_configs())

    def spawn(self, work, lane='task', on_drop=None):
        """在后台线程执行耗时操作，同一用途（lane：task 识别搜索提交，send 发消息）同时运行的数量有上限，
        多出的排队等。线程是守护线程，不会拖住 MoviePilot 退出。

        插件停用时，还没开始的 task 任务取消：不再拿着停用了的插件去提交下载、建订阅，改为调用 on_drop 收尾
        （退回占用的请求状态、告诉发起人）；已经开始的照常做完。消息照发，停用后直接在当前线程里发。"""
        gate = self._gates[lane]
        with self._lock:
            closed = self._closed
            token = object()
            if not closed and lane == 'task':
                self._queued[token] = on_drop
        if closed:
            if lane == 'task':
                return on_drop() if on_drop else None
            return work()

        def run():
            with gate:
                if lane == 'task':
                    with self._lock:
                        if token not in self._queued:
                            return  # 排队时插件停用了，已经收尾
                        del self._queued[token]
                work()
        threading.Thread(target=run, name='%s-%s' % (self.plugin_id, lane), daemon=True).start()

    def open(self):
        """插件启用时允许再开线程。"""
        with self._lock:
            self._closed = False

    def shutdown(self):
        """插件停用或重载时调用：之后不再开新线程；还在排队的 task 任务取消并在这里收尾（收尾的写入赶在数据仓库关闭之前），
        已经在跑的做完后线程退出。"""
        with self._lock:
            self._closed = True
            dropped = [on_drop for on_drop in self._queued.values() if on_drop]
            self._queued.clear()
        for on_drop in dropped:
            on_drop()

    # ---------- 影片 ----------
    def search_media(self, keyword):
        """识别片名：返回（解析出的季号或 None，影片字典列表）；识别出的 MediaInfo 留一份给候选列表用。"""
        meta, medias = MediaChain().search(keyword)
        season = getattr(meta, 'begin_season', None) if meta else None
        found, seen = [], set()
        with self._found_lock:
            if len(self._found) > FOUND_LIMIT:
                self._found.clear()
            for info in medias or []:
                media = media_dict(info)
                if media and media['key'] not in seen:
                    seen.add(media['key'])
                    found.append(media)
                    self._found[media['key']] = info
        return season, found

    @staticmethod
    def _recognize(media):
        """按影片身份识别出 MediaInfo（MoviePilot 自带识别缓存，搜索、换方案重搜、建多季订阅反复识别同一部片不会重复请求）。"""
        info = MediaChain().recognize_media(mtype=_TYPES.get(media.get('type')), media_source=media.get('source'),
                                            media_id=media.get('id'))
        if info is None:
            raise RuntimeError('无法识别《%s》' % media.get('title'))
        return info

    @staticmethod
    def _meta(info, season):
        """构造只限定到指定季的识别元数据。"""
        meta = MetaInfo(info.title)
        meta.type = info.type
        if season is not None:
            meta.begin_season = season
        return meta

    def _no_exists(self, info, season):
        """查询媒体库：返回（是否已全部存在，缺失季集字典）。"""
        return DownloadChain().get_no_exists_info(meta=self._meta(info, season), mediainfo=info)

    def library_state(self, media, season):
        """媒体库情况：返回（是否已全部存在，媒体库信息）。媒体库信息含是否已全部存在、二级分类、各季总集数与缺失的季集。"""
        info = self._recognize(media)
        exists, no_exists = self._no_exists(info, season)
        library = {'exists': exists, 'category': info.category or '', 'seasons': {},
                   'all_seasons': {str(k): len(v or []) for k, v in (info.seasons or {}).items()}}
        if exists:
            return True, library
        if info.type != MediaType.TV:
            return False, library
        for seasons in (no_exists or {}).values():
            for number, missing in seasons.items():
                library['seasons'][str(number)] = {'total': missing.total_episode or 0,
                                                   'episodes': list(missing.episodes or []) or None}
        return False, library

    @staticmethod
    def subscribed_seasons(media):
        """这部剧已经在订阅中的季号（升序）。"""
        page = queries.list_subscriptions({'media_source': media.get('source'), 'media_id': media.get('id')},
                                          {'count': 100})
        return sorted({item.season for item in page.items if getattr(item, 'season', None) is not None})

    @staticmethod
    def find_subscription(media, season):
        """已有同片同季订阅时返回（订阅 ID, 状态），没有时返回 (None, None)。"""
        filters = {'media_source': media.get('source'), 'media_id': media.get('id')}
        if season is not None:
            filters['season'] = season
        page = queries.list_subscriptions(filters, {'count': 1})
        if not page.items:
            return None, None
        return page.items[0].id, getattr(page.items[0], 'state', None)

    def search_resources(self, media, season, rule_groups=None):
        """搜索站点资源：返回 [(资源属性, 上下文)]，剧集只搜缺失部分；指定规则组时由 MoviePilot 先按规则组过滤并给出优先级。"""
        info = self._recognize(media)
        _, no_exists = self._no_exists(info, season)
        # 规则组原样传列表：传 None 时 MoviePilot 会改用系统的搜索过滤规则组，空列表才是不过滤
        contexts = SearchChain().process(mediainfo=info, no_exists=no_exists or None,
                                         rule_groups=list(rule_groups or []))
        is_tv = info.type == MediaType.TV
        return [(resource_features(c.torrent_info, c.meta_info, is_tv), c) for c in contexts or []]

    @staticmethod
    def download(context, username):
        """下载管理员选中的资源，返回（种子 hash，错误）。不传求片人的聊天身份：传了的话 MoviePilot 会把
        取种失败之类的技术告警也发给求片人，管理员反而收不到；“开始下载”由插件自己通知。"""
        result = DownloadChain().download_single(context, username=username, return_detail=True, user_specified=True)
        return result if isinstance(result, tuple) else (result, None)

    def subscribe(self, media, season, username, params=None, enable=False):
        """建订阅：返回（订阅 ID，实际状态，错误）。enable 为假时建成暂停状态；params 为站点、规则组、包含排除等订阅参数。"""
        info = self._recognize(media)
        sid, message = SubscribeChain().add(
            title=info.title, year=info.year, mtype=info.type, season=season, username=username, message=False,
            exist_ok=True, media_source=media.get('source'), media_id=media.get('id'),
            state='N' if enable else 'S', **(params or {}))  # N：MoviePilot 会对新订阅先做一次全站搜索
        if not sid:
            return None, None, message
        snapshot = queries.get_subscription(sid)
        return sid, getattr(snapshot, 'state', None), None

    @staticmethod
    def rule_groups():
        """MoviePilot 的优先级规则组：[{name, media_type, category}]。"""
        return [{'name': g.name, 'media_type': g.media_type or '', 'category': g.category or ''}
                for g in RuleHelper.get_rule_groups() if g.name]

    @staticmethod
    def subscription_link(media):
        """MoviePilot 订阅页链接。"""
        kind = 'movie' if media.get('type') == MediaType.MOVIE.value else 'tv'
        return settings.MP_DOMAIN('#/subscribe/%s?tab=mysub' % kind)

    @staticmethod
    def subscription_info(sid):
        """订阅的影片身份、季、状态与名称；订阅不存在时返回 None。"""
        snapshot = queries.get_subscription(sid)
        if snapshot is None:
            return None
        return {'key': media_key_of(snapshot), 'season': snapshot.season, 'state': snapshot.state,
                'title': media_label({'title': snapshot.name, 'year': snapshot.year})}
