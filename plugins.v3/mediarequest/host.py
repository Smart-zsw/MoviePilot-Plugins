"""MoviePilot 对接层：只调用宿主给插件开放的公开接口（app.sdk.* 与 app.chain 的稳定门面）。"""
import threading
import time

from app.chain.download import DownloadChain
from app.chain.media import MediaChain
from app.chain.search import SearchChain
from app.chain.subscribe import SubscribeChain
from app.schemas.types import MediaType, MessageType
from app.sdk import queries
from app.sdk.channel import NotificationChannel
from app.sdk.config import settings
from app.sdk.media import MetaInfo, build_media_key, resolve_media_identity
from app.sdk.services import NotificationHelper, RuleHelper

from .core import media_label
from .rules import resource_features

_TYPES = {MediaType.MOVIE.value: MediaType.MOVIE, MediaType.TV.value: MediaType.TV}
RECOGNIZE_TTL = 600  # 影片识别结果的缓存时间（秒）
_RECOGNIZED = {}
_RECOGNIZED_LOCK = threading.Lock()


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
            'title': info.title, 'year': info.year, 'poster': poster}


def media_key_of(info):
    """MediaInfo、订阅快照或字典的影片身份键；拿不到时返回空串。"""
    if info is None:
        return ''
    return build_media_key(*resolve_media_identity(media=info))  # SDK 同时支持对象与字典


class Host:
    """求片审批流程使用的 MoviePilot 能力。"""

    def __init__(self, post, plugin_id):
        """post 是插件基类的 post_message（会补上插件图标和默认链接）；plugin_id 是插件实际的类名（分身有自己的名字）。"""
        self._post = post
        self.plugin_id = plugin_id

    # ---------- 消息 ----------
    def callback(self, data):
        """按钮回调数据；MoviePilot 把以 [PLUGIN]插件ID| 开头的回调交给对应插件。"""
        return '[PLUGIN]%s|%s' % (self.plugin_id, data)

    def send(self, addr, title, text, buttons=None, image=None, reply=True):
        """按渠道、通知实例和用户 ID 定向发送一条消息。reply 为真时回到对方发指令的会话（群里就地回复）；
        为假时是给本人的通知，发到哪个会话由 MoviePilot 按该渠道的配置决定。"""
        self._post(channel=NotificationChannel(addr.channel), title=title, text=text, image=image,
                   userid=addr.userid, source=addr.source, buttons=buttons, save_history=False,
                   original_chat_id=addr.chat if reply else None, delivery_kind='reply' if reply else None)

    def notify_admins(self, title, text, image=None, buttons=None, source=None, save_history=True):
        """以插件消息发出、不指定接收人，由 MoviePilot 按各渠道勾选的消息类型与规则投递给管理员；
        source 为通知实例名时只发往这一个渠道实例。同步到其他渠道的对话不写进消息中心（save_history=False）。"""
        self._post(mtype=MessageType.Plugin, title=title, text=text, image=image, source=source, buttons=buttons,
                   save_history=save_history)

    @staticmethod
    def notification_sources():
        """已启用的通知实例名称。"""
        return list(NotificationHelper().get_configs())

    @staticmethod
    def spawn(work):
        """在后台线程执行耗时操作。"""
        threading.Thread(target=work, name='MediaRequest', daemon=True).start()

    # ---------- 影片 ----------
    @staticmethod
    def search_media(keyword):
        """识别片名：返回（解析出的季号或 None，影片字典列表）。"""
        meta, medias = MediaChain().search(keyword)
        season = getattr(meta, 'begin_season', None) if meta else None
        found, seen = [], set()
        for info in medias or []:
            media = media_dict(info)
            if media and media['key'] not in seen:
                seen.add(media['key'])
                found.append(media)
        return season, found

    @staticmethod
    def _recognize(media):
        """按影片身份识别出 MediaInfo。结果缓存一会儿：搜索、换方案重搜、建多季订阅会对同一部片反复识别。"""
        key = (media.get('source'), media.get('id'), media.get('type'))
        now = time.time()
        with _RECOGNIZED_LOCK:
            cached = _RECOGNIZED.get(key)
            if cached and cached[0] > now:
                return cached[1]
        info = MediaChain().recognize_media(mtype=_TYPES.get(media.get('type')), media_source=media.get('source'),
                                            media_id=media.get('id'))
        if info is None:
            raise RuntimeError('无法识别《%s》' % media.get('title'))
        with _RECOGNIZED_LOCK:
            for stale in [k for k, (expires, _) in _RECOGNIZED.items() if expires <= now]:
                _RECOGNIZED.pop(stale, None)
            _RECOGNIZED[key] = (now + RECOGNIZE_TTL, info)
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
        """媒体库情况：返回（是否已全部存在，媒体库信息）。媒体库信息含二级分类、各季总集数与缺失的季集。"""
        info = self._recognize(media)
        exists, no_exists = self._no_exists(info, season)
        library = {'category': info.category or '', 'seasons': {},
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
        contexts = SearchChain().process(mediainfo=info, no_exists=no_exists or None, rule_groups=list(rule_groups or []))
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
        options = {k: v for k, v in (params or {}).items() if v not in (None, '', [])}
        sid, message = SubscribeChain().add(
            title=info.title, year=info.year, mtype=info.type, season=season, username=username, message=False,
            exist_ok=True, media_source=media.get('source'), media_id=media.get('id'),
            state='N' if enable else 'S', **options)  # N：MoviePilot 会对新订阅先做一次全站搜索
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
