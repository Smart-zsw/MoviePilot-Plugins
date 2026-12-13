"""插件页面接口的请求体与响应数据模型：路由按它们声明 response_model，接口文档里能看到完整结构。

响应外层统一用 MoviePilot 的 schemas.Response[T]，这里只定义其中的 data。字段与 web.py 返回的数据一一对应，
未声明的字段一律拒绝（extra='forbid'），测试据此核对两边没有走样。
"""
from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

Number = Union[int, float]


class _Model(BaseModel):
    """所有模型的共同设置：不接受未声明的字段。"""
    model_config = ConfigDict(extra='forbid')


# ---------- 请求、求片人与管理员 ----------

class Person(_Model):
    """求片人或管理员的显示信息。"""
    key: str
    name: str


class RequestView(_Model):
    """一条请求的页面数据。"""
    id: int
    label: str
    media: dict[str, Any] = Field(description='影片信息：身份、类型、标题、年份、海报、详情链接等')
    season: Optional[int]
    status: str
    status_label: str
    short_label: str
    todo: bool
    can_close: bool
    whole_series: bool
    requesters: list[Person]
    approver: str
    reason: str
    error: str
    created: Number
    stage: str
    library: str
    seasons: list[int]
    missing_seasons: list[int]
    sids: list[int]
    downloads: int
    search: str
    can_download: bool
    can_subscribe: bool


class RequesterView(_Model):
    """求片人的页面数据。"""
    key: str
    code: str
    name: str
    status: str
    channel: str
    source: str
    userid: str
    created: Optional[Number]
    requests: int
    notices: dict[str, bool]


class OwnerAccount(_Model):
    """管理员绑定的一个聊天账号。"""
    key: str
    channel: str
    source: str
    userid: str
    bound: Optional[Number]


class OwnerView(_Model):
    """管理员的名字与聊天账号。"""
    name: str
    accounts: list[OwnerAccount]


class Stage(_Model):
    """求片流水线的一个阶段。"""
    key: str
    label: str
    count: int
    todo: bool


class BindView(_Model):
    """管理员绑定码；locked 为真时没有码。"""
    code: str
    expires: Number
    locked: bool
    command: str


class SchemeRef(_Model):
    """规则方案的编号与名称。"""
    id: str
    name: str


class Counts(_Model):
    """等你处理的请求数与申请求片权限的人数。"""
    todo: int
    applying: int


class OverviewData(_Model):
    """工作台首屏数据；unchanged 为真时只有 tag，表示和上次一样。"""
    tag: str
    unchanged: bool = False
    requests: Optional[list[RequestView]] = None
    stages: Optional[list[Stage]] = None
    requesters: Optional[list[RequesterView]] = None
    owner: Optional[OwnerView] = None
    bind: Optional[BindView] = None
    schemes: Optional[list[SchemeRef]] = None
    counts: Optional[Counts] = None
    prefix: Optional[str] = None
    notice_types: Optional[dict[str, str]] = None


# ---------- 状态面板 ----------

class Window(_Model):
    """近若干天的概况。"""
    days: int
    requests: int
    done: int
    finished: int
    decide_minutes: Optional[int]


class DailyCount(_Model):
    """某一天的求片数。"""
    day: Number
    label: str
    count: int


class Ranked(_Model):
    """求片排行中的一人。"""
    key: str
    name: str
    count: int


class Activity(_Model):
    """一条动态。"""
    ts: Number
    kind: str
    rid: Optional[int]
    title: str
    who: str


class People(_Model):
    """已允许与申请中的求片人数。"""
    requesters: int
    applying: int


class StatsData(_Model):
    """状态面板数据；unchanged 为真时只有 tag，表示和上次一样。"""
    tag: str
    unchanged: bool = False
    stages: Optional[list[Stage]] = None
    window: Optional[Window] = None
    daily: Optional[list[DailyCount]] = None
    waiting: Optional[list[RequestView]] = None
    waiting_total: Optional[int] = None
    latest: Optional[RequestView] = None
    ranking: Optional[list[Ranked]] = None
    activity: Optional[list[Activity]] = None
    people: Optional[People] = None


# ---------- 资源 ----------

class Reason(_Model):
    """一条规则对资源的影响。"""
    rule: str
    effect: str


class Entry(_Model):
    """排好序的一条资源。"""
    index: int
    top: bool
    score: Number
    reasons: list[Reason]
    resource: dict[str, Any] = Field(description='资源属性：站点、标题、体积、做种数、促销、制作组等')


class ResourcesData(_Model):
    """资源搜索状态与结果；带关键词时只有命中的 indexes，要看被排除的资源时只有 dropped。"""
    state: str
    error: Optional[str] = None
    scheme_id: Optional[str] = None
    scheme_name: Optional[str] = None
    total: Optional[int] = None
    kept: Optional[int] = None
    dropped_count: Optional[int] = None
    entries: Optional[list[Entry]] = None
    dropped: Optional[list[Entry]] = None
    indexes: Optional[list[int]] = None


class PreviewData(_Model):
    """用未保存的方案试排的结果。"""
    entries: list[Entry]
    kept: int
    dropped: int
    total: int


# ---------- 规则方案 ----------

class Condition(_Model):
    """规则的一个条件。"""
    field: str
    op: str
    value: str


class Rule(_Model):
    """方案里的一条规则。"""
    id: str
    name: str
    enabled: bool
    match: str
    conditions: list[Condition]
    action: str
    score: int


class OrderKey(_Model):
    """排序链中的一项。"""
    key: str
    desc: bool


class Scheme(_Model):
    """规则方案。"""
    id: str
    name: str
    types: list[str]
    categories: list[str]
    rule_groups: list[str]
    rules: list[Rule]
    order: list[OrderKey]


class Option(_Model):
    """编辑器里的一个选项。"""
    key: str
    label: str


class FieldOption(_Model):
    """可以判断的资源属性。"""
    key: str
    label: str
    kind: str


class RuleGroup(_Model):
    """MoviePilot 的优先级规则组。"""
    name: str
    media_type: str
    category: str


class SchemesData(_Model):
    """规则方案与编辑器选项。"""
    schemes: list[Scheme]
    fields: list[FieldOption]
    ops: dict[str, list[Option]]
    actions: list[Option]
    order_keys: list[Option]
    presets: list[Option]
    rule_groups: list[RuleGroup]


# ---------- 设置 ----------

class NumberMeta(_Model):
    """整数设置项的名称与范围。"""
    label: str
    low: int
    high: int


class SettingsMeta(_Model):
    """设置页需要的整数项说明与通知类型。"""
    numbers: dict[str, NumberMeta]
    notices: dict[str, str]


PluginConfig = dict[str, Union[bool, int, str]]


class ConfigData(_Model):
    """当前设置与设置页说明；存着的设置原样返回（哪怕是别处写进去的不规范值），设置页才能打开改正。"""
    config: dict[str, Any]
    meta: SettingsMeta


# ---------- 请求体 ----------

class ConfigBody(_Model):
    """待校验的设置。"""
    config: dict[str, Any] = {}


class RequestBody(_Model):
    """只指定请求的操作。"""
    rid: int


class SearchBody(RequestBody):
    """搜索资源；scheme_id 为空时自动选方案。"""
    scheme_id: str = ''


class ApplySchemeBody(RequestBody):
    """改用另一个已保存的方案。"""
    scheme_id: str


class PreviewBody(RequestBody):
    """用未保存的方案试排。"""
    scheme: dict[str, Any] = {}


class DownloadBody(RequestBody):
    """下载原始序号为 index 的资源。"""
    index: int


class SubscribeParams(_Model):
    """订阅参数（与 MoviePilot 订阅编辑框一致）；清空的输入框会传 null，按没填处理。"""
    quality: Optional[str] = None
    resolution: Optional[str] = None
    effect: Optional[str] = None
    include: Optional[str] = None
    exclude: Optional[str] = None
    downloader: Optional[str] = None
    save_path: Optional[str] = None
    sites: Optional[list[int]] = None
    filter_groups: Optional[list[str]] = None
    best_version: Optional[bool] = None


class SubscribeBody(RequestBody):
    """建订阅：剧集要选的季、订阅参数与是否建好即启用。"""
    seasons: list[int] = []
    params: SubscribeParams = SubscribeParams()
    enable: bool = False


class RejectBody(RequestBody):
    """拒绝请求，原因可以不写。"""
    reason: str = ''


class RequesterBody(_Model):
    """求片人操作：允许、拒绝、移除、改备注名与通知开关。"""
    key: str
    action: Literal['allow', 'block', 'remove', 'update']
    name: str = ''
    notices: Optional[dict[str, bool]] = None


class OwnerBody(_Model):
    """管理员操作：改名，或解除某个聊天账号的绑定。"""
    action: Literal['rename', 'unbind']
    name: str = ''
    key: str = ''


class SchemesBody(_Model):
    """整体保存的方案列表（逐个校验由流程完成）。"""
    schemes: list[dict[str, Any]] = []
