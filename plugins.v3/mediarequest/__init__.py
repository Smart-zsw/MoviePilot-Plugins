"""求片审批插件入口：生命周期、MoviePilot 事件、侧边栏整页与插件接口、定时任务。界面由 Vue 联邦组件渲染（dist/assets）。"""
import time
from typing import Any

from apscheduler.triggers.interval import IntervalTrigger
from fastapi import Body, Depends

from app.schemas.types import EventType
from app.sdk.events import eventmanager
from app.sdk.logging import logger
from app.sdk.plugin import _PluginBase
from app.sdk.security import verify_token

from .core import ACTIVE, Addr, Settings, Store, default_config, media_label
from .host import Host, media_key_of
from .log import fmt
from .service import Service
from .web import WebApi, fail, ok

DEFAULTS = default_config()


def _get(obj, name, default=None):
    """同时兼容对象属性与字典键读取。"""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _addr(data):
    """从消息事件数据取发送者；缺字段时返回 None。"""
    channel, userid = _get(data, 'channel'), _get(data, 'userid')
    if channel is None or userid in (None, ''):
        return None
    chat = _get(data, 'chat_id') or _get(data, 'original_chat_id')
    return Addr(str(getattr(channel, 'value', channel)), str(_get(data, 'source') or ''), str(userid),
                str(chat) if chat else None)


class MediaRequest(_PluginBase):
    """插件主类：把消息、下载、整理与订阅事件交给求片审批流程，并提供插件页面接口。"""
    plugin_name = '求片审批'
    plugin_desc = '通过消息机器人求片，管理员审批后下载或订阅'
    plugin_icon = 'https://raw.githubusercontent.com/Smart-zsw/MoviePilot-Plugins/main/icons/mediarequest.png'
    plugin_version = '1.0.0'
    plugin_author = 'Smart-zsw'
    author_url = 'https://github.com/Smart-zsw'
    plugin_config_prefix = 'mediarequest_'
    plugin_order = 30
    auth_level = 1

    def init_plugin(self, config=None):
        """宿主加载插件或保存配置时调用：解析设置；数据仓库与流程在插件实例内只建一次，之后只更新设置。"""
        merged = dict(DEFAULTS)
        merged.update(config or {})
        try:
            settings = Settings.parse(merged)
        except ValueError as error:
            logger.error(fmt('启动', '设置有误，插件未启动', str(error)))
            raise
        if getattr(self, '_store', None) is None:
            self._store = Store(lambda: self.get_data('state'), lambda data: self.save_data('state', data))
        self._store.closed = False
        service = getattr(self, '_service', None)
        if service is not None:
            service.settings = settings
        self._store.touch()  # 设置变了（前缀、通知默认值），页面要重新取
        if not settings.enabled:
            self._active = False
            logger.info(fmt('启动', '插件未启用'))
            return
        if service is None:
            # 插件 ID 用实际类名：MoviePilot 的插件分身会改类名，按钮回调与链接都要指向分身自己
            self._service = Service(Host(self.post_message, self.__class__.__name__), self._store, settings,
                                    time.time, logger)
        self._web = WebApi(self._service)
        self._active = True
        data = self._store.data
        active = sum(1 for r in data['requests'].values() if r['status'] in ACTIVE)
        logger.info(fmt('启动', '求片审批已启动', '管理员聊天账号 %d 个' % len(data['owner']['accounts']),
                        '求片人 %d 个' % len(data['requesters']), '进行中的请求 %d 条' % active,
                        '规则方案 %d 个' % len(data['schemes']), '指令前缀 %s' % settings.prefix))

    def _running(self):
        """启用中的流程；未启用时返回 None。"""
        return self._service if getattr(self, '_active', False) else None

    def get_state(self):
        """插件是否启用。"""
        return bool(self._running())

    @staticmethod
    def get_command():
        """不注册 / 命令：MoviePilot 只允许渠道管理员使用 / 命令，求片入口用符号开头的文字。"""
        return []

    @staticmethod
    def get_render_mode():
        """界面使用 Vue 联邦组件渲染。"""
        return 'vue', 'dist/assets'

    def get_sidebar_nav(self):
        """在 MoviePilot 左侧导航“订阅”分组下注册整页入口。"""
        if not self.get_state():
            return []
        return [{'nav_key': 'main', 'title': '求片审批', 'icon': 'mdi-movie-check-outline', 'section': 'subscribe',
                 'permission': 'admin', 'order': 30}]

    def get_service(self):
        """每分钟执行一次：发出合并后的入库通知、处理过期请求。"""
        service = self._running()
        if not service:
            return []
        return [{'id': '%s.Tick' % self.__class__.__name__, 'name': '求片审批定时任务',
                 'trigger': IntervalTrigger(minutes=1), 'func': self._tick, 'kwargs': {}}]

    def _tick(self):
        """定时任务入口：插件停用后即使任务还没被宿主撤下也不做事。"""
        service = self._running()
        if service:
            service.tick()

    def get_form(self):
        """Vue 模式下设置由 Config 组件渲染，这里只返回当前配置。"""
        return [], self._config_values()

    def get_page(self):
        """Vue 模式下详情由 Page 组件渲染。"""
        return []

    def get_dashboard_meta(self):
        """MoviePilot 首页可添加的仪表盘组件。"""
        return [{'key': 'status', 'name': '求片审批'}]

    def get_dashboard(self, key='status', **kwargs):
        """首页仪表盘组件：由 Vue 的 Dashboard 组件渲染求片流水线与等待处理的请求。"""
        if not self.get_state():
            return None
        return {'cols': 12, 'md': 6}, {'refresh': 30, 'border': True, 'title': '求片审批',
                                       'subtitle': '求片流水线与待处理'}, None

    def stop_service(self):
        """停用或重载时调用：先把还在合并等待中的入库通知发出（内存里的缓冲重载后就没了），
        再关闭数据仓库，之后旧实例的后台线程不能再用旧快照覆盖新实例写入的数据。"""
        service = getattr(self, '_service', None)
        if service is not None and getattr(self, '_active', False):
            try:
                service.flush_all()
            except Exception as error:
                logger.warning(fmt('停止', '发出待合并的入库通知失败', str(error)))
        self._active = False
        if getattr(self, '_store', None) is not None:
            self._store.closed = True

    def _config_values(self):
        """当前配置（含默认值）。"""
        values = dict(DEFAULTS)
        values.update(self.get_config() or {})
        return values

    # ---------- 插件接口 ----------

    def get_api(self):
        """插件页面使用的接口；全部要求登录，并在接口内只允许超级管理员。"""
        routes = [('/overview', self.api_overview, 'GET', '页面首屏数据'),
                  ('/stats', self.api_stats, 'GET', '状态面板统计'),
                  ('/resources', self.api_resources, 'GET', '资源搜索结果'),
                  ('/schemes', self.api_schemes, 'GET', '规则方案与编辑器选项'),
                  ('/preset', self.api_preset, 'GET', '按预设生成方案'),
                  ('/config', self.api_config, 'GET', '读取设置'),
                  ('/config/check', self.api_check_config, 'POST', '校验并规范化设置（保存由 MoviePilot 完成）'),
                  ('/search', self.api_search, 'POST', '搜索资源'),
                  ('/apply_scheme', self.api_apply_scheme, 'POST', '换方案重新排序'),
                  ('/preview', self.api_preview, 'POST', '预览未保存的方案'),
                  ('/download', self.api_download, 'POST', '下载资源'),
                  ('/subscribe', self.api_subscribe, 'POST', '建订阅'),
                  ('/reject', self.api_reject, 'POST', '拒绝请求'),
                  ('/close', self.api_close, 'POST', '结束请求'),
                  ('/requester', self.api_requester, 'POST', '求片人操作'),
                  ('/owner', self.api_owner, 'POST', '管理员聊天账号操作'),
                  ('/bind', self.api_bind, 'POST', '换管理员绑定码'),
                  ('/schemes', self.api_save_schemes, 'POST', '保存规则方案')]
        return [{'path': path, 'endpoint': endpoint, 'methods': [method], 'auth': 'bear', 'summary': summary}
                for path, endpoint, method, summary in routes]

    @staticmethod
    def _admin_or_fail(user):
        """不是超级管理员时返回失败响应，是则返回 None。"""
        return None if getattr(user, 'super_user', False) else fail('只有管理员可以操作')

    def _web_or_fail(self, user):
        """校验超级管理员并返回页面接口；不满足时返回失败响应。"""
        denied = self._admin_or_fail(user)
        if denied:
            return None, denied
        if not self._running():
            return None, fail('插件未启用')
        return self._web, None

    @staticmethod
    def _actor(user):
        """页面操作者在日志与请求记录里的名字。"""
        return '%s（网页）' % (getattr(user, 'username', None) or '管理员')

    def api_overview(self, since: str = '', user=Depends(verify_token)) -> Any:
        """页面首屏数据；since 是页面上次拿到的数据版本，没变时只回“没变”。"""
        web, error = self._web_or_fail(user)
        return error or web.overview(time.time(), since)

    def api_stats(self, since: str = '', user=Depends(verify_token)) -> Any:
        """状态面板统计；since 是页面上次拿到的统计版本，没变时只回“没变”。"""
        web, error = self._web_or_fail(user)
        return error or web.stats(time.time(), since)

    def api_resources(self, rid: int, keyword: str = '', dropped: bool = False, user=Depends(verify_token)) -> Any:
        """资源搜索结果；dropped 为真时返回被规则排除的资源。"""
        web, error = self._web_or_fail(user)
        return error or web.resources(rid, keyword, dropped)

    def api_schemes(self, only: str = '', user=Depends(verify_token)) -> Any:
        """规则方案与编辑器选项；only=rule_groups 时只返回 MoviePilot 的规则组（订阅对话框只要这个）。"""
        web, error = self._web_or_fail(user)
        if error:
            return error
        try:
            groups = self._service.host.rule_groups()
        except Exception as failure:  # 读取规则组失败不影响编辑插件自己的规则
            logger.warning(fmt('规则', '读取 MoviePilot 规则组失败', str(failure)))
            groups = []
        return ok({'rule_groups': groups}) if only == 'rule_groups' else web.schemes(groups)

    def api_preset(self, key: str, user=Depends(verify_token)) -> Any:
        """按预设生成方案。"""
        web, error = self._web_or_fail(user)
        return error or web.new_preset(key)

    def api_config(self, user=Depends(verify_token)) -> Any:
        """读取设置。"""
        return self._admin_or_fail(user) or ok({'config': self._config_values(), 'meta': WebApi.settings_meta()})

    def api_check_config(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """校验页面提交的设置，返回规范化后的完整配置（数字取整并限制在有效范围，超出时报错）。
        页面随后交给 MoviePilot 的标准保存接口，由宿主负责启停事件处理、定时任务与侧边栏。"""
        denied = self._admin_or_fail(user)
        if denied:
            return denied
        config = self._config_values()
        config.update({k: v for k, v in (body.get('config') or {}).items() if k in DEFAULTS})
        try:
            return ok(Settings.normalize(config))
        except ValueError as error:
            return fail(str(error))

    def api_search(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """搜索资源。"""
        web, error = self._web_or_fail(user)
        return error or web.search(body.get('rid'), body.get('scheme_id'), self._actor(user))

    def api_apply_scheme(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """换方案重新排序。"""
        web, error = self._web_or_fail(user)
        return error or web.apply_scheme(body.get('rid'), body.get('scheme_id'), self._actor(user))

    def api_preview(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """预览未保存的方案。"""
        web, error = self._web_or_fail(user)
        return error or web.preview(body.get('rid'), body.get('scheme') or {})

    def api_download(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """下载资源。"""
        web, error = self._web_or_fail(user)
        return error or web.download(body.get('rid'), body.get('index'), self._actor(user))

    def api_subscribe(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """建订阅。"""
        web, error = self._web_or_fail(user)
        return error or web.subscribe(body.get('rid'), body.get('seasons'), body.get('params'), body.get('enable'),
                                      self._actor(user))

    def api_reject(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """拒绝请求。"""
        web, error = self._web_or_fail(user)
        return error or web.reject(body.get('rid'), body.get('reason'), self._actor(user))

    def api_close(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """结束请求。"""
        web, error = self._web_or_fail(user)
        return error or web.close(body.get('rid'), self._actor(user))

    def api_requester(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """求片人操作。"""
        web, error = self._web_or_fail(user)
        return error or web.requester(body.get('key'), body.get('action'), body.get('name'), body.get('notices'),
                                      self._actor(user))

    def api_owner(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """管理员聊天账号：解除绑定或改名。"""
        web, error = self._web_or_fail(user)
        return error or web.owner(body.get('action'), body.get('name'), body.get('key'), self._actor(user))

    def api_bind(self, user=Depends(verify_token)) -> Any:
        """生成新的管理员绑定码。"""
        web, error = self._web_or_fail(user)
        return error or web.renew_bind(time.time())

    def api_save_schemes(self, body: dict = Body(default_factory=dict), user=Depends(verify_token)) -> Any:
        """保存规则方案。"""
        web, error = self._web_or_fail(user)
        return error or web.save_schemes(body.get('schemes'), self._actor(user))

    # ---------- MoviePilot 事件 ----------

    @eventmanager.register(EventType.UserMessage)
    def on_user_message(self, event):
        """用户发来以符号开头的文字。"""
        service = self._running()
        data = event.event_data or {}
        addr = _addr(data)
        if service and addr:
            service.handle_text(addr, _get(data, 'text') or '')

    @eventmanager.register(EventType.MessageAction)
    def on_message_action(self, event):
        """管理员点了本插件的按钮。"""
        service = self._running()
        data = event.event_data or {}
        addr = _addr(data)
        if service and addr and _get(data, 'plugin_id') == self.__class__.__name__:
            service.handle_button(addr, _get(data, 'text') or '')

    @eventmanager.register(EventType.DownloadAdded)
    def on_download_added(self, event):
        """有下载任务添加。"""
        service = self._running()
        data = event.event_data or {}
        context = _get(data, 'context')
        if not service or context is None:
            return
        meta = _get(context, 'meta_info')
        subscription = _get(context, 'subscription_download') or {}
        sid = _get(subscription, 'subscription_id')
        service.on_download_added(_get(data, 'hash'), media_key_of(_get(context, 'media_info')),
                                  set(_get(meta, 'season_list') or []), sid)

    @eventmanager.register(EventType.TransferComplete)
    def on_transfer(self, event):
        """有文件整理入库。"""
        service = self._running()
        data = event.event_data or {}
        if not service:
            return
        media, meta = _get(data, 'mediainfo'), _get(data, 'meta')
        title = media_label({'title': _get(media, 'title'), 'year': _get(media, 'year')})
        service.on_transfer(_get(data, 'download_hash'), media_key_of(media), title, _get(meta, 'begin_season'),
                            _get(meta, 'episode_list') or [])

    @eventmanager.register(EventType.SubscribeAdded)
    def on_subscribe_added(self, event):
        """有订阅新增。"""
        service = self._running()
        sid = _get(event.event_data, 'subscribe_id')
        info = service.host.subscription_info(sid) if service and sid else None
        if info:
            service.on_subscribe_added(sid, info['key'], info['season'], info['state'], info['title'])

    @eventmanager.register(EventType.SubscribeModified)
    def on_subscribe_modified(self, event):
        """订阅被修改（关注状态变化）。"""
        service = self._running()
        data = event.event_data or {}
        if service and _get(data, 'subscribe_id'):
            service.on_subscribe_modified(_get(data, 'subscribe_id'), _get(_get(data, 'old_subscribe_info'), 'state'),
                                          _get(_get(data, 'subscribe_info'), 'state'))

    @eventmanager.register(EventType.SubscribeComplete)
    def on_subscribe_complete(self, event):
        """订阅完成。"""
        service = self._running()
        sid = _get(event.event_data, 'subscribe_id')
        if service and sid:
            service.on_subscribe_finished(sid)

    @eventmanager.register(EventType.SubscribeDeleted)
    def on_subscribe_deleted(self, event):
        """订阅被删除。"""
        service = self._running()
        sid = _get(event.event_data, 'subscribe_id')
        if service and sid:
            service.on_subscribe_finished(sid, deleted=True)
