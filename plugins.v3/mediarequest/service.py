"""求片审批流程：求片人与管理员的指令、插件页面的操作、下载与订阅事件联动、通知发送；通过 host 访问 MoviePilot。"""
import logging
import threading
from collections import deque
from contextlib import contextmanager

from .core import (ACTIVE, ALLOWED, APPLYING, APPROVED_DOWNLOAD, APPROVED_SUBSCRIBE, APPROVER_VERBS, BLOCKED,
                   CAN_DOWNLOAD, CAN_SUBSCRIBE, CANCELLED, CLOSED, COMPLETED, DONE, DOWNLOADING, EXPIRED, NOTICE_TYPES,
                   OWN_ACTION_SECONDS, OWNER_KEY, PENDING, PICK, REJECTED, RESULTS_TTL, SESSION_TTL, STATUS_LABELS,
                   SUB_LINKABLE, SUB_OPEN, SUB_TRACKED, SUBSCRIBED, TODO, Addr, Batcher, after_subscription, batch_text,
                   count_recent, filter_entries, is_tv, is_whole_series, keyword_problem, library_summary,
                   match_requests, media_label, media_link, missing_seasons, parse_command, parse_seasons,
                   request_label, request_seasons, resource_line, same_request, subscription_covers)
from .log import account, fmt, who
from .rules import RuleError, default_scheme, normalize_scheme, pick_scheme, rank

CANDIDATE_LIMIT = 5
SEARCH_TIMEOUT = 1800  # 搜索超过这么久还没结束（宿主调用卡住），按失败处理
TRANSFER_DEDUP = 3600  # 同一入库事件在这段时间内重投只算一次
# 按钮回调数据 → 指令动词
BUTTONS = {'dl': '下载', 'sub': '订阅', 'rej': '拒绝', 'more': '更多'}
_ON = {'开', '开启', '打开', 'on'}
_OFF = {'关', '关闭', 'off'}

# 发给求片人的通知：键 → (通知类型, 标题, 正文)。正文里的 {label} 是影片名，其余占位由调用处给出。
TEXTS = {
    'approved_pick': ('result', '求片已批准', '《{label}》已批准，管理员正在挑选资源。'),
    'approved_download': ('result', '求片已批准', '《{label}》已批准，管理员已安排下载。'),
    'approved_subscribe': ('result', '求片已批准', '《{label}》已批准，将以订阅方式追更。'),
    'rejected': ('result', '求片未通过', '《{label}》没有通过{reason}。'),
    'expired': ('result', '求片已过期', '《{label}》长时间没有处理，已过期。'),
    'sub_cancelled': ('result', '订阅已取消', '《{label}》的订阅已被管理员删除。'),
    'start': ('start', '开始下载', '《{label}》开始下载了。'),
    'sub_on': ('sub_on', '订阅已启用', '《{label}》的订阅已启用，有新集入库会通知你。'),
    'sub_done': ('sub_done', '订阅完成', '《{label}》订阅完成{note}。'),
    'sub_new': ('sub_new', '新集入库', '《{label}》{detail} 已入库。'),
    'done': ('done', '已入库', '《{label}》{detail}已入库，可以看了。'),
}
# 管理员自己求的片不收这些通知：审批是他自己做的，自动下载 MoviePilot 也会照常通知他
OWNER_MUTED = {'result', 'start'}


class Outbox:
    """按队列排队的后台发送：同一队列（通常是一个渠道实例）按顺序发，某个渠道卡住不影响其他渠道和正在处理的操作。"""

    def __init__(self, spawn, log):
        """spawn(work) 在后台执行。"""
        self._spawn, self._log = spawn, log
        self._lock = threading.Lock()
        self._queues = {}
        self._running = set()

    def put(self, queue_key, send, subject):
        """放入一个发送动作 send()；该队列没有在发送时启动后台发送。subject 用于失败日志。"""
        with self._lock:
            self._queues.setdefault(queue_key, deque()).append((send, subject))
            if queue_key in self._running:
                return
            self._running.add(queue_key)
        self._spawn(lambda: self._drain(queue_key))

    def _drain(self, queue_key):
        """依次执行某个队列里的发送动作，发完退出。"""
        while True:
            with self._lock:
                queue = self._queues.get(queue_key)
                if not queue:
                    self._running.discard(queue_key)
                    return
                send, subject = queue.popleft()
            try:
                send()
            except Exception as error:  # 单条失败不影响后续
                self._log.warning(fmt('通知', '发送失败', str(error), subject=subject))


class Service:
    """求片审批的全部业务流程；线程安全，所有持久数据经 Store 读写。"""

    def __init__(self, host, store, settings, clock, logger=None):
        """host 提供 MoviePilot 能力；clock() 返回当前时间戳。"""
        self.host = host
        self.store = store
        self.settings = settings
        self.clock = clock
        self.log = logger or logging.getLogger(__name__)
        self.sessions = {}   # 求片人身份键 → 候选影片列表（管理员各渠道账号共用一份）
        self.results = {}    # 请求编号 → 资源搜索状态、排好序的条目与翻页、筛选状态（机器人与插件页面共用）
        self.batcher = Batcher()
        self._busy = set()   # 正在搜索或提交的请求编号，避免重复操作
        self._busy_lock = threading.Lock()
        self._own = {}       # 请求编号 → 截止时间：插件自己正在下载或建订阅，期间对上的事件算插件自己的
        self.outbox = Outbox(lambda work: host.spawn(work, 'send'), self.log)
        self._seen = {}      # 最近处理过的入库事件，用于忽略重投
        self._seen_lock = threading.Lock()
        self._said = threading.local()  # 当前处理的指令原文；后台任务继承发起时的指令，同步对话时作抬头
        with store.lock:
            if not store.data['schemes']:
                store.data['schemes'] = [default_scheme()]
                store.commit()

    @property
    def p(self):
        """指令前缀。"""
        return self.settings.prefix

    # ================= 消息入口 =================

    def handle_text(self, addr, text):
        """处理一条用户文字；是本插件指令时返回 True。QQ 等渠道点按钮时回调数据以文字到达，也在这里处理。"""
        text = (text or '').strip()
        if text.startswith('CALLBACK:'):
            text = text[len('CALLBACK:'):].strip()
        prefix = self.host.callback('')
        if text.startswith(prefix):
            self.handle_button(addr, text[len(prefix):])
            return True
        command = parse_command(text, self.p)
        if command is None:
            return False
        self._run_said(text, lambda: self._dispatch(addr, command.verb, command.args, command.rest))
        return True

    def _run_said(self, said, work):
        """在“当前指令为 said”的上下文里执行 work。"""
        before = getattr(self._said, 'text', '')
        self._said.text = said
        try:
            return work()
        finally:
            self._said.text = before

    def handle_button(self, addr, data):
        """处理管理员点按钮（data 形如 dl:12）。"""
        action, _, rid = (data or '').partition(':')
        verb = BUTTONS.get(action)
        if verb and rid:
            self._run_said('点了“%s #%s”' % (verb, rid), lambda: self._dispatch(addr, verb, (rid,), rid))

    def _dispatch(self, addr, verb, args, rest):
        """按动词分派。发消息的人在这里解析一次，之后各处理函数直接用它的身份键与是否管理员。
        管理员指令只接受管理员绑定的账号，求片指令只接受已允许的求片人或管理员。"""
        if verb == '绑定审批':
            return self._bind(addr, args)
        me = self.store.identify(addr)
        record = None if me.owner else self.store.requester(me.key)
        if verb in APPROVER_VERBS:
            if me.owner:
                return self._approver_command(addr, verb, args, rest)
            if record and record['status'] == ALLOWED:
                self._reply(addr, '求片请发 %s求片 片名，发 %s帮助 查看可用指令。' % (self.p, self.p))
            elif not record and self.settings.stranger == 'apply':
                self._reply(addr, '这条指令只有管理员能用。管理员要在这个渠道处理求片，先在 MoviePilot 求片审批的“设置 → 管理员”里'
                                  '绑定这个聊天账号。')
            return None
        if verb == '帮助' and not me.owner and not (record and record['status'] == BLOCKED) \
                and (record or self.settings.stranger == 'apply'):
            return self._help(addr, False, first_time=not (record and record['status'] == ALLOWED))
        if not me.owner and not self._admit(me, rest if verb == '求片' else None):
            return None
        handlers = {'求片': lambda: self._request(me, rest), PICK: lambda: self._pick_candidate(me, args[0]),
                    '我的': lambda: self._mine(me), '取消': lambda: self._cancel(me, args),
                    '通知': lambda: self._notice(me, args), '帮助': lambda: self._help(addr, me.owner)}
        return handlers[verb]()

    def _admit(self, me, wish=None):
        """检查求片权限；已允许返回 True。陌生人只有发“求片”（wish 为片名）才按设置申请权限，片名记进申请，
        开通后提醒他接着求；其他指令不回应，免得群里随手一发就成了申请。"""
        addr = me.addr
        record = self.store.requester(me.key)
        if record and record['status'] == ALLOWED:
            return True
        if record and record['status'] == APPLYING:
            self._reply(addr, '求片权限还在等管理员审批，通过后会通知你。')
            return False
        if record or self.settings.stranger == 'ignore' or wish is None:
            return False  # 已被拒绝、设置为忽略陌生人，或陌生人发的不是求片
        with self.store.lock:
            if self.store.requester(me.key):  # 同一个人连发两条，另一条已经替他申请了
                return False
            record = self.store.add_requester(addr, APPLYING, self.clock())
            record['wish'] = wish.strip()[:60]
            self.store.commit()
        self.log.info(fmt('求片人', '申请求片权限', record['code'], record['wish'], subject=who(addr)))
        self._reply(addr, '第一次求片需要管理员同意，已替你申请，通过后会通知你。')
        self._to_owner('新用户申请求片（%s）' % record['code'],
                       '允许：%s允许 %s 备注名\n拒绝：%s拒绝用户 %s\n想求：%s\n来自：%s'
                       % (self.p, record['code'], self.p, record['code'], record['wish'] or '没写片名', account(addr)))
        return False

    # ================= 求片人 =================

    def _request(self, me, keyword):
        """#求片 名称：识别候选影片，让求片人回复序号确认。"""
        if not keyword:
            return self._reply(me.addr, '用法：%s求片 片名，可以带年份或“第2季”，例如 %s求片 沙丘 第二部' % (self.p, self.p))
        if not self._within_limits(me):
            return None
        self._spawn(me.addr, lambda: self._search_candidates(me, keyword))

    def _search_candidates(self, me, keyword):
        """后台识别片名并发送候选列表。"""
        season, medias = self.host.search_media(keyword)
        medias = medias[:CANDIDATE_LIMIT]
        self.log.info(fmt('求片', '识别片名', '候选 %d 个' % len(medias), '第%s季' % season if season else '',
                          subject='%s：%s' % (self._who(me), keyword)))
        if not medias:
            return self._reply(me.addr, '没找到「%s」，换个名字或加上年份试试。' % keyword)
        self.sessions[me.key] = {'items': medias, 'season': season, 'expires': self.clock() + SESSION_TTL}
        pick = '%s1' % self.p if len(medias) == 1 else '%s1～%s%d' % (self.p, self.p, len(medias))
        self._send_candidates(me.addr, '找到 %d 部，点开片名可以看详情确认，回复 %s 选定（要带 %s）' % (len(medias), pick, self.p),
                              medias, season)

    def _send_candidates(self, addr, title, medias, season):
        """用 MoviePilot 自己的影片候选列表回复：每部链到它来源的详情页，TMDB 的链 TMDB、豆瓣的链豆瓣；
        识别结果已不在时改发带详情链接的文字列表。管理员的对话照常同步到其他渠道（文字列表）。"""
        text = '\n'.join('%d. %s · %s %s' % (i, media_label(m, season if is_tv(m) else None), m.get('type') or '',
                                              m.get('link') or '') for i, m in enumerate(medias, 1))
        self.outbox.put((addr.channel, addr.source),
                        lambda: self.host.send_medias(addr, title, medias) or self.host.send(addr, title, text),
                        subject=who(addr))
        if self.settings.sync_chat and self.store.owner_account(addr.key):
            self._mirror(addr, title, text)

    def _pick_candidate(self, me, number):
        """#1：确认候选影片并生成请求。"""
        session = self.sessions.get(me.key)
        if not session or session['expires'] <= self.clock():
            return self._reply(me.addr, '先发 %s求片 片名，再回复序号。' % self.p)
        index = int(number) - 1
        if not 0 <= index < len(session['items']):
            return self._reply(me.addr, '序号超出范围，请回复 %s1～%s%d。' % (self.p, self.p, len(session['items'])))
        media = session['items'][index]
        season = session['season'] if is_tv(media) else None
        self.sessions.pop(me.key, None)
        self._spawn(me.addr, lambda: self._submit(me, media, season))

    def _submit(self, me, media, season):
        """检查媒体库与订阅后生成请求，或并入已有请求。"""
        addr, label = me.addr, media_label(media, season)
        with self.store.lock:
            joined = self._join(me, media, season)
        if joined:
            return self._reply(addr, joined)
        exists, library = self.host.library_state(media, season)
        if exists:
            self.log.info(fmt('求片', '媒体库已有，不需要审批', subject='%s：%s' % (self._who(me), label)))
            return self._reply(addr, '《%s》媒体库里已经有了。' % label)
        # 整部剧只要有一季在订阅就会查到，不能当成整部都在订阅：照常交给管理员，并注明哪几季已在订阅
        whole = is_tv(media) and season is None
        sid, sub_state = (None, None) if whole else self.host.find_subscription(media, season)
        following = self.host.subscribed_seasons(media) if whole else []
        media = dict(media, category=library.get('category') or '')
        with self.store.lock, self.store.batch():
            message = self._join(me, media, season) or self._limit_message(me)
            if not message:
                self._note_recent(me)
                status = PENDING if sid is None else APPROVED_SUBSCRIBE if sub_state == 'S' else SUBSCRIBED
                request = self.store.new_request(media, season, me.key, self.clock(), status=status,
                                                 sids=[sid] if sid is not None else [], library=library,
                                                 subscribed_seasons=following,
                                                 approver='已有订阅' if sid is not None else '')
                self._record('follow' if sid is not None else 'request', request, self._who(me))
        if message:
            return self._reply(addr, message)
        if sid is not None:
            self.log.info(fmt('求片', '已在订阅中，直接跟进', '订阅 %s' % sid, subject=self._subject(request)))
            return self._reply(addr, '《%s》已经在订阅中（#%d），入库时会通知你。' % (label, request['id']))
        self.log.info(fmt('求片', '新请求', '求片人 %s' % self._names(request), '媒体库：%s' % library_summary(library),
                          subject=self._subject(request)))
        if me.owner:  # 管理员自己求的片，直接告诉他怎么处理
            return self._reply(addr, '已登记 #%d《%s》。发 %s下载 %d 挑资源，或 %s订阅 %d 建订阅。'
                               % (request['id'], label, self.p, request['id'], self.p, request['id']))
        note = '（第%s季已在订阅中）' % '、'.join(map(str, following)) if following else ''
        self._reply(addr, '已提交求片 #%d《%s》，等管理员审批%s。' % (request['id'], label, note))
        self._announce(request)

    def _join(self, me, media, season):
        """同片同季已有未走完的请求时把求片人并入，返回要回复的话；没有时返回空串。调用方持有锁。"""
        request = same_request(self.store.data, media['key'], season)
        if request is None:
            return ''
        label = request_label(request)
        status = STATUS_LABELS[request['status']]
        if me.key in request['requesters']:
            return '你已经求过《%s》了（#%d，%s）。' % (label, request['id'], status)
        request['requesters'].append(me.key)
        request['updated'] = self.clock()
        self.log.info(fmt('求片', '并入已有请求', self._who(me), subject=self._subject(request)))
        self._record('join', request, self._who(me))
        return '已有人求过《%s》（#%d，%s），完成时会一起通知你。' % (label, request['id'], status)

    def _within_limits(self, me):
        """检查每日次数与待审数量上限；超限时回复并返回 False。"""
        message = self._limit_message(me)
        if message:
            self._reply(me.addr, message)
        return not message

    def _limit_message(self, me):
        """超出每日次数或待审数量上限时返回提示；管理员不受限制。"""
        if me.owner:
            return ''
        record = self.store.requester(me.key) or {}
        limits = self.settings
        if limits.daily_limit and count_recent(record, self.clock()) >= limits.daily_limit:
            return '今天的求片次数已用完（每天 %d 次），明天再来吧。' % limits.daily_limit
        pending = sum(1 for r in self.store.requests_of(me.key) if r['status'] == PENDING)
        if limits.pending_limit and pending >= limits.pending_limit:
            return '你有 %d 条求片还在等审批，处理后再求吧。' % pending
        return ''

    def _note_recent(self, me):
        """记一次求片次数（调用方持有锁）。"""
        record = self.store.requester(me.key)
        if record is not None:
            record.setdefault('recent', []).append(self.clock())

    def _mine(self, me):
        """#我的：最近的求片与状态。"""
        mine = sorted(self.store.requests_of(me.key), key=lambda r: r['id'], reverse=True)[:10]
        if not mine:
            return self._reply(me.addr, '你还没有求过片。发 %s求片 片名 试试。' % self.p)
        self._reply(me.addr, '\n'.join('#%d %s · %s' % (r['id'], request_label(r), STATUS_LABELS[r['status']])
                                       for r in mine))

    def _cancel(self, me, args):
        """#取消 12：撤回自己还在待审批的请求；多人求的只移除自己。"""
        request = self.store.request(args[0]) if args else None
        with self.store.lock, self.store.batch():
            if not request or me.key not in request['requesters']:
                return self._reply(me.addr, '用法：%s取消 编号（发 %s我的 查看编号）' % (self.p, self.p))
            if request['status'] != PENDING:
                return self._reply(me.addr, '#%d 当前：%s，只有待审批的求片能取消。'
                                   % (request['id'], STATUS_LABELS[request['status']]))
            request['requesters'].remove(me.key)
            self.store.set_status(request, request['status'] if request['requesters'] else CANCELLED, self.clock())
            self._record('withdraw', request, self._who(me))
        self.log.info(fmt('求片', '求片人撤回', self._who(me), subject=self._subject(request)))
        self._reply(me.addr, '已取消 #%d。' % request['id'])

    def _notice(self, me, args):
        """#通知：查看或切换自己的通知开关（管理员的存在管理员名下）。"""
        if len(args) >= 2:
            switch, name = args[0].lower(), ''.join(args[1:])
            kind = next((k for k, label in NOTICE_TYPES.items() if label == name), None)
            if kind is None or (switch not in _ON and switch not in _OFF):
                return self._reply(me.addr, '用法：%s通知 开/关 类型，类型可选：%s' % (self.p, '、'.join(NOTICE_TYPES.values())))
            with self.store.lock:
                if self.store.set_notice(me.key, kind, switch in _ON):
                    self.store.commit()
        current = self.store.notices_of(me.key, self.settings.notices)
        lines = ['%s：%s' % (label, '开' if current[k] else '关') for k, label in NOTICE_TYPES.items()]
        self._reply(me.addr, '你的通知设置：\n%s\n修改：%s通知 开/关 类型' % ('\n'.join(lines), self.p))

    def _help(self, addr, approver, first_time=False):
        """#帮助：指令说明；还没开通求片的人额外说明第一次求片要管理员同意。"""
        p = self.p
        lines = ['%s求片 片名 —— 求片，可带年份或“第2季”' % p, '%s序号 —— 确认候选影片，例如 %s1' % (p, p),
                 '%s我的 —— 我的求片' % p, '%s取消 编号 —— 撤回待审批的求片' % p, '%s通知 —— 查看或修改通知开关' % p,
                 '指令都要以 %s 开头。' % p]
        if first_time:
            lines += ['', '第一次求片需要管理员同意：直接发 %s求片 片名，会自动替你申请。' % p]
        if approver:
            lines += ['', '管理员：', '%s待审 —— 待处理的请求' % p, '%s下载 编号 —— 搜资源（按规则方案排序）' % p,
                      '%s选 编号 序号 / %s更多 编号 —— 下载 / 翻页' % (p, p),
                      '%s筛 编号 关键词 —— 筛选，/正则/ 也可以；%s筛 编号 清除 显示全部' % (p, p),
                      '%s订阅 编号 [季] —— 建订阅，季可写 2、1-3、全部、最新' % p, '%s拒绝 编号 原因' % p,
                      '%s允许 R编号 备注名 / %s拒绝用户 R编号 —— 处理求片权限申请' % (p, p),
                      '在 MoviePilot 左侧“求片审批”页面可以处理全部操作，并设置订阅参数和资源规则。']
        self._reply(addr, '\n'.join(lines))

    # ================= 管理员（机器人） =================

    def _bind(self, addr, args):
        """#绑定审批 绑定码 [名字]：允许发消息的聊天账号回管理员指令。各渠道分别绑定一次，身份与处理状态共用。
        被拒绝的求片人发来不处理；猜错会记日志，累计猜错到上限时绑定码锁定并通知管理员。"""
        record = self.store.requester(addr.key)
        if record and record['status'] == BLOCKED:
            return None
        with self.store.lock:
            outcome = self.store.consume_bind_code(args[0] if args else '', self.clock())
            if outcome != 'ok':
                self.store.commit()
        if outcome != 'ok':
            self.log.warning(fmt('管理员', '绑定码不对', subject=who(addr)))
            if outcome == 'locked':
                self._to_owner('绑定码已锁定', '有人多次输错管理员绑定码（最后一次来自 %s），绑定码已作废。'
                                         '需要绑定时请到求片审批“设置 → 管理员”换一个绑定码。' % account(addr))
            return self._reply(addr, '绑定码不对或已过期，请在插件页面查看最新绑定码。')
        with self.store.lock:
            owner = self.store.bind_owner(addr, ' '.join(args[1:])[:30], self.clock())
            count = len(owner['accounts'])
            self.store.commit()
        name = self.store.display_name(OWNER_KEY)
        self.log.info(fmt('管理员', '绑定聊天账号', name, '共 %d 个账号' % count, subject=who(addr)))
        self._to_owner('管理员账号已绑定', '%s 已绑定为管理员，可以回指令处理求片。不是你本人操作的话，'
                                    '请到求片审批“设置 → 管理员”解除绑定。' % account(addr))
        self._reply(addr, '已绑定为管理员（%s），现在可以在这里回指令处理求片。各渠道和网页共用同一份请求和处理进度。'
                          '发 %s帮助 查看指令。' % (name, self.p))

    def _approver_command(self, addr, verb, args, rest):
        """管理员指令分派。"""
        name = self.store.display_name(OWNER_KEY)
        if verb == '待审':
            return self._pending_list(addr)
        if verb in ('允许', '拒绝用户'):
            return self.decide_requester(addr, name, args[0] if args else '', verb == '允许', ' '.join(args[1:]))
        request = self.store.request(args[0]) if args else None
        if request is None:
            usage = {'下载': '下载 编号', '更多': '更多 编号', '筛': '筛 编号 关键词', '选': '选 编号 序号',
                     '订阅': '订阅 编号 [季]', '拒绝': '拒绝 编号 原因'}[verb]
            head = '找不到 #%s。' % args[0] if args else ''
            return self._reply(addr, '%s用法：%s%s，发 %s待审 查看编号。' % (head, self.p, usage, self.p))
        if verb == '下载':
            return self.start_search(addr, name, request)
        if verb == '更多':
            return self._show_page(addr, request, step=1)
        if verb == '筛':
            return self._filter(addr, request, ' '.join(args[1:]))
        if verb == '选':
            return self._pick_by_number(addr, name, request, args[1] if len(args) > 1 else '')
        if verb == '订阅':
            return self._subscribe_command(addr, name, request, ' '.join(args[1:]))
        return self.reject(addr, name, request, rest[len(args[0]):].strip())

    def _pending_list(self, addr):
        """#待审：待处理的请求。"""
        todo = sorted((r for r in self.store.requests() if r['status'] in TODO), key=lambda r: r['id'])
        if not todo:
            return self._reply(addr, '没有待处理的请求。')
        lines = ['#%d %s · %s · %s' % (r['id'], request_label(r), self._names(r),
                                       STATUS_LABELS[r['status']]) for r in todo[:20]]
        if len(todo) > 20:
            lines.append('……还有 %d 条，到 MoviePilot 求片审批页面查看全部。' % (len(todo) - 20))
        lines.append('处理：%s下载 编号 / %s订阅 编号 / %s拒绝 编号 原因' % (self.p, self.p, self.p))
        self._reply(addr, '\n'.join(lines))

    def _result(self, addr, request):
        """取请求已完成的搜索结果；没有时提示先搜索。"""
        result = self.results.get(request['id'])
        if not result or result['expires'] <= self.clock() or result['state'] == 'error':
            self._reply(addr, '先发 %s下载 %d 搜索资源。' % (self.p, request['id']))
            return None
        if result['state'] == 'searching':
            self._reply(addr, '#%d 还在搜索，请稍等。' % request['id'])
            return None
        return result

    def _show_page(self, addr, request, step=0):
        """发送当前筛选下的一页资源；step=1 翻到下一页，最后一页之后回到第一页。"""
        result = self._result(addr, request)
        if result is None:
            return None
        entries = filter_entries(result['entries'], result['filter'])
        if not entries:
            return self._reply(addr, '没有符合「%s」的资源，发 %s筛 %d 清除 显示全部。'
                               % (result['filter'], self.p, request['id']))
        size = self.settings.page_size
        pages = (len(entries) + size - 1) // size
        result['page'] = (result['page'] + step) % pages
        start = result['page'] * size
        shown = entries[start:start + size]
        lines = [resource_line(i, entry) for i, entry in enumerate(shown, start + 1)]
        # 记下聊天里每个序号对应哪条资源：之后网页上换方案重排或别处翻页，#选 仍然选到这里看到的那条
        result.setdefault('shown', {}).update({i: entry['index'] for i, entry in enumerate(shown, start + 1)})
        scope = '，筛选：%s' % result['filter'] if result['filter'] else ''
        dropped = '，规则排除 %d 个' % len(result['dropped']) if result['dropped'] else ''
        title = '#%d %s 第 %d/%d 页，共 %d 个（方案：%s%s%s）' % (
            request['id'], request_label(request), result['page'] + 1, pages, len(entries), result['scheme_name'],
            dropped, scope)
        tail = '回复 %s选 %d 序号 下载；%s更多 %d 翻页；%s筛 %d 关键词 筛选' % (
            self.p, request['id'], self.p, request['id'], self.p, request['id'])
        buttons = [[{'text': '下一页', 'callback_data': self.host.callback('more:%d' % request['id'])}]] \
            if pages > 1 else None
        self._reply(addr, tail + '\n\n' + '\n'.join(lines), title=title, buttons=buttons)

    def _filter(self, addr, request, keyword):
        """#筛 12 关键词：筛选资源；关键词为“清除”或空时显示全部。"""
        result = self._result(addr, request)
        if result is None:
            return None
        keyword = '' if keyword in ('', '清除', '全部') else keyword
        problem = keyword_problem(keyword)
        if problem:
            return self._reply(addr, '%s。' % problem)
        result['filter'] = keyword
        result['page'] = 0
        result['shown'] = {}
        self._show_page(addr, request)

    def _pick_by_number(self, addr, name, request, number):
        """#选 12 3：下载聊天里第 3 号显示的那条资源；没发过列表时按当前筛选下的位置。"""
        result = self._result(addr, request)
        if result is None:
            return None
        entries = filter_entries(result['entries'], result['filter'])
        if not number.isdecimal() or not 1 <= int(number) <= max(len(entries), max(result.get('shown') or [0])):
            return self._reply(addr, '用法：%s选 %d 序号（1～%d）' % (self.p, request['id'], len(entries)))
        index = (result.get('shown') or {}).get(int(number))
        if index is None:
            return self.download(addr, name, request, entries[int(number) - 1])
        entry = next((e for e in result['entries'] if e['index'] == index), None)
        if entry is None:
            return self._reply(addr, '第 %s 号资源已不在当前方案的结果里（可能在网页上换了方案），发 %s更多 %d 看最新列表。'
                               % (number, self.p, request['id']))
        return self.download(addr, name, request, entry)

    def _subscribe_command(self, addr, name, request, season_text):
        """#订阅 12 [季]：电影或已指定季的剧集直接建；整部剧要先选季。"""
        seasons = request_seasons(request)
        if is_whole_series(request):
            chosen = parse_seasons(season_text, seasons)
            if not chosen:
                missing = missing_seasons(request.get('library'))
                example = '、'.join('%s订阅 %d %s' % (self.p, request['id'], s) for s in ('2', '1-3', '全部', '最新'))
                return self._reply(addr, '《%s》共 %d 季%s。请选要订阅的季，例如 %s。' % (
                    request_label(request), len(seasons),
                    '，缺第%s季' % '、'.join(map(str, missing)) if 0 < len(missing) <= 10 else '', example))
            return self.subscribe(addr, name, request, chosen)
        return self.subscribe(addr, name, request, [request.get('season')])

    # ================= 审批操作（机器人与插件页面共用） =================

    def _claim(self, request, allowed, status, approver):
        """在锁内把请求从 allowed 中的状态改为 status（也可以是按原状态算目标状态的函数），返回原状态；
        已被别人处理时返回空串。"""
        with self.store.lock:
            was = request['status']
            if was not in allowed:
                return ''
            self.store.transition(request, status(was) if callable(status) else status, approver, self.clock())
            self.store.commit()
            return was

    def _fail(self, addr, request, text):
        """后台操作失败：记在请求上（网页上的操作没有聊天可回，靠它在页面上显示），并回复发起人。"""
        with self.store.lock:
            request['error'] = {'text': text, 'ts': self.clock()}
            self.store.commit()
        self._reply(addr, text)

    def _record(self, kind, request, who=''):
        """记一条动态并保存（在 batch 里会和同一次操作的其他改动一起写）。"""
        with self.store.lock:
            self.store.record(self.clock(), kind, request, who)
            self.store.commit()

    def _occupy(self, addr, request, busy_text):
        """占用请求的后台操作：成功返回空串；已被占用时回复 busy_text 并返回它。"""
        with self._busy_lock:
            if request['id'] not in self._busy:
                self._busy.add(request['id'])
                return ''
        message = busy_text % request['id']
        self._reply(addr, message)
        return message

    def _release(self, rid):
        """释放请求的后台操作占用。"""
        with self._busy_lock:
            self._busy.discard(rid)

    @contextmanager
    def _preparing(self, rid):
        """占用之后、后台任务接手之前的准备阶段：出任何异常都释放占用，不让请求一直显示“处理中”。"""
        try:
            yield
        except Exception:
            self._release(rid)
            raise

    def start_search(self, addr, name, request, scheme_id=None):
        """批准下载（如还没批准）并在后台搜索资源；完成后机器人发第一页，插件页面轮询结果。返回 (是否开始, 提示)。"""
        busy = self._occupy(addr, request, '#%d 正在搜索或提交中，请稍等。')  # 先占用再改状态，避免和订阅、下载互相踩
        if busy:
            return False, busy
        with self._preparing(request['id']), self.store.batch():
            # 已批准或下载中的请求可以再搜一次，状态不变；目标状态在锁内按当时的状态决定
            was = self._claim(request, CAN_DOWNLOAD, lambda old: APPROVED_DOWNLOAD if old == PENDING else old, name)
            if not was:
                self._release(request['id'])
                return False, self._handled(addr, request)
            if was == PENDING:
                self.log.info(fmt('审批', '批准下载', name, subject=self._subject(request)))
                self._record('approve', request, name)
                self._notify(request, 'approved_pick')
            scheme = self.scheme_for(request, scheme_id)
            result = self.results[request['id']] = {'state': 'searching', 'entries': [], 'dropped': [], 'items': [],
                                           'filter': '', 'page': 0, 'shown': {},
                                           'expires': self.clock() + RESULTS_TTL, 'scheme_id': scheme['id'],
                                           'scheme_name': scheme['name'], 'rule_groups': list(scheme['rule_groups']),
                                           'started': self.clock(), 'error': ''}
            self.store.touch()
            self._reply(addr, '正在搜索《%s》的资源（方案：%s）……' % (request_label(request), scheme['name']))

        def work():
            started = self.clock()
            try:
                items = self.host.search_resources(request['media'], request.get('season'), scheme['rule_groups'])
                kept, dropped = rank(scheme, items)
                failure = None
            except Exception as error:
                failure = error
            # 超时后 tick 已把这次搜索判为失败并释放占用，之后可能又开始了新的搜索：迟到的结果直接丢弃
            if result.get('timed_out') or self.results.get(request['id']) is not result:
                return
            self._release(request['id'])
            if failure is not None:
                result.update(state='error', error=str(failure))
                self._fail(addr, request, '#%d 搜索资源失败：%s' % (request['id'], failure))
                self.log.warning(fmt('资源', '搜索失败', str(failure), subject=self._subject(request)))
                return
            result.update(state='done', items=items, entries=kept, dropped=dropped, expires=self.clock() + RESULTS_TTL)
            self.store.touch()
            self.log.info(fmt('资源', '搜索完成', '共 %d 个' % len(items), '方案“%s”排除 %d 个' % (scheme['name'], len(dropped)),
                              '用时 %d 秒' % (self.clock() - started), subject=self._subject(request)))
            if not kept:
                return self._reply(addr, '#%d 没有可用资源%s。可以 %s订阅 %d 或 %s拒绝 %d。' % (
                    request['id'], '（规则排除了 %d 个）' % len(dropped) if dropped else '', self.p, request['id'],
                    self.p, request['id']))
            self._show_page(addr, request)

        def undo():
            """插件停用时搜索还没开始：结果标成没进行，页面不再一直显示搜索中。"""
            result.update(state='error', error='插件停用了，这次搜索没有进行')
            self.store.touch()
        self._spawn(addr, work, request['id'], undo)
        return True, '已开始搜索'

    def rerank(self, request, scheme):
        """用另一个方案给已搜到的资源重新排序；方案的规则组不同需要重新搜索时返回 False。"""
        result = self.results.get(request['id'])
        if not result or result['state'] != 'done' or result['rule_groups'] != list(scheme['rule_groups']):
            return False
        kept, dropped = rank(scheme, result['items'])
        result.update(entries=kept, dropped=dropped, scheme_id=scheme['id'], scheme_name=scheme['name'], page=0)
        self.store.touch()
        return True

    def download(self, addr, name, request, entry):
        """以求片人名义下载一条资源。返回 (是否开始, 提示)。"""
        busy = self._occupy(addr, request, '#%d 正在提交中，请稍等。')
        if busy:
            return False, busy
        with self._preparing(request['id']):
            was = self._claim(request, CAN_DOWNLOAD, DOWNLOADING, name)
            if not was:
                self._release(request['id'])
                return False, self._handled(addr, request)
            resource = entry['resource']
            requester_name = self.store.display_name(request['requesters'][0]) or '求片'
            # 下载事件可能在提交返回之前就到，这段时间内对上的事件算插件自己的
            self._own[request['id']] = self.clock() + OWN_ACTION_SECONDS

        def work():
            label = self._subject(request)
            try:
                torrent_hash, error = self.host.download(entry['context'], requester_name)
            except Exception as failure:  # 宿主抛异常也要回到可以重选的状态，并在页面上留下原因
                torrent_hash, error = None, str(failure)
            with self.store.lock, self.store.batch():
                if torrent_hash:
                    if torrent_hash not in request['hashes']:
                        request['hashes'].append(torrent_hash)
                    request['updated'] = self.clock()
                    self._record('download', request, name)
                elif request['status'] == DOWNLOADING and not request['hashes']:
                    self.store.set_status(request, APPROVED_DOWNLOAD, self.clock())  # 一个下载都没成功，回到待选资源
                    self.store.commit()
                # 种子已记在请求上之后才结束“插件自己的操作”：之后到的下载事件按种子识别为已关联，不会再通知一次
                self._own.pop(request['id'], None)
            self._release(request['id'])  # 状态回退之后再释放，免得中间插进别的操作
            if not torrent_hash:
                self.log.warning(fmt('下载', '提交失败', error or '未知原因', resource.get('title'), subject=label))
                return self._fail(addr, request, '#%d 下载失败：%s。可以换一个：%s选 %d 序号'
                                  % (request['id'], error or '未知原因', self.p, request['id']))
            self.log.info(fmt('下载', '已提交', name, '【%s】%s' % (resource.get('site'), resource.get('title')),
                              'hash %s' % torrent_hash[:8], subject=label))
            self._reply(addr, '#%d 已开始下载：%s' % (request['id'], resource.get('title') or ''))
            self._notify(request, 'start')

        def undo():
            """插件停用时下载还没提交：请求退回占用前的状态。"""
            with self.store.lock:
                if request['status'] == DOWNLOADING and not request['hashes']:
                    self.store.set_status(request, was, self.clock())
                    self.store.commit()
                self._own.pop(request['id'], None)
        self._spawn(addr, work, request['id'], undo)
        return True, '已提交下载'

    def subscribe(self, addr, name, request, seasons, params=None, enable=False):
        """以求片人名义建订阅；seasons 为季号列表（电影为 [None]）。enable 为假时建成暂停状态。返回 (是否开始, 提示)。"""
        busy = self._occupy(addr, request, '#%d 正在处理中，请稍等。')
        if busy:
            return False, busy
        with self._preparing(request['id']), self.store.lock:
            if request['status'] not in CAN_SUBSCRIBE:
                self._release(request['id'])
                return False, self._handled(addr, request)
            owner_name = self.store.display_name(request['requesters'][0]) or '求片'
            downloads = len(request['hashes'])

        def work():
            created, states, errors, was = [], [], [], ''
            try:
                for season in seasons:
                    self._own[request['id']] = self.clock() + OWN_ACTION_SECONDS  # 每建一季续一次，季多、识别慢时也不过期
                    try:
                        sid, state, error = self.host.subscribe(request['media'], season, owner_name, params, enable)
                    except Exception as failure:
                        sid, state, error = None, None, str(failure)
                    if sid is None:
                        errors.append('%s%s' % ('第%s季：' % season if season is not None else '', error or '未知原因'))
                        continue
                    created.append(sid)
                    states.append(state)
                    with self.store.lock:  # 建好一季立刻关联（内存里），这一季马上触发的订阅下载也能对上请求
                        request['sids'] = sorted(set(request['sids']) | {sid})
                    self.store.touch()
                paused = all(state == 'S' for state in states)
                if created:
                    # 状态改好之后才结束“插件自己的操作”，中间到的订阅事件不会抢先改状态
                    with self.store.lock, self.store.batch():  # 没对上时也要把上面关联的订阅写进库
                        was = self._claim(request, SUB_LINKABLE, lambda old: after_subscription(old, paused)[0], name)
                        if was:
                            self._record('subscribe', request, name)
                        else:
                            self.store.commit()
                        self._own.pop(request['id'], None)
            finally:
                self._own.pop(request['id'], None)
                self._release(request['id'])
            label = self._subject(request)
            if not created:
                self.log.warning(fmt('订阅', '创建失败', *errors, subject=label))
                return self._fail(addr, request, '#%d 建订阅失败：%s' % (request['id'], '；'.join(errors)))
            if not was:
                return self._fail(addr, request, '#%d 在建订阅期间已被处理（%s），刚建的订阅（ID %s）如不需要请到订阅页删除。'
                                  % (request['id'], STATUS_LABELS[request['status']], '、'.join(map(str, created))))
            season_text = '、'.join('第%s季' % s for s in seasons if s is not None)
            self.log.info(fmt('订阅', '已创建', name, season_text, '订阅 %s' % '、'.join(map(str, created)),
                              '暂停中，待启用' if paused else '已启用', *errors, subject=label))
            link = self.host.subscription_link(request['media'])  # 没设置访问域名时为空
            where = '：\n%s' % link if link else '。'
            failed = '\n未建成：%s' % '；'.join(errors) if errors else ''
            if paused:
                self._reply(addr, '#%d 已建订阅%s（暂停中）。请在 MoviePilot 订阅页设好站点、规则后启用%s%s'
                            % (request['id'], season_text, where, failed))
            else:
                self._reply(addr, '#%d 已建订阅%s并已启用，MoviePilot 会先搜索一遍站点现有资源%s'
                            % (request['id'], season_text, failed))
            for text_key in after_subscription(was, paused)[1]:
                self._notify(request, text_key)
            if len(request['hashes']) > downloads:  # 建订阅期间订阅已经开始下载
                self._notify(request, 'start')
        self._spawn(addr, work, request['id'])
        return True, '正在建订阅'

    def reject(self, addr, name, request, reason):
        """拒绝请求并通知求片人。返回 (是否成功, 提示)。"""
        with self.store.batch():
            if not self._claim(request, TODO, REJECTED, name):
                return False, self._handled(addr, request)
            with self.store.lock:
                request['reason'] = reason
                self._record('reject', request, name)
        self.log.info(fmt('审批', '拒绝', name, reason, subject=self._subject(request)))
        leftover = '已建的订阅（ID %s）还在 MoviePilot 里，不需要的话请到订阅页删除。' \
            % '、'.join(map(str, request['sids'])) if request['sids'] else ''
        message = '已拒绝 #%d。%s' % (request['id'], leftover)
        self._reply(addr, message)
        self._notify(request, 'rejected', reason='：%s' % reason if reason else '')
        return True, message

    def close(self, name, request):
        """插件页面上手动结束一个还在进行的请求（例如下载失败后不再处理），不通知求片人。"""
        with self.store.lock, self.store.batch():
            if request['status'] not in ACTIVE:
                return False, '#%d 已经结束' % request['id']
            self.store.set_status(request, CANCELLED, self.clock())
            request['reason'] = '管理员手动结束'
            self._record('close', request, name)
        self.log.info(fmt('审批', '手动结束', name, subject=self._subject(request)))
        return True, '已结束 #%d' % request['id']

    def _handled(self, addr, request):
        """告诉操作的人请求已被处理（聊天和网页同时操作时以先到的为准），返回提示。"""
        by = request.get('approver')
        message = '#%d 当前状态：%s%s。' % (request['id'], STATUS_LABELS[request['status']], '（%s）' % by if by else '')
        self._reply(addr, message)
        return message

    def decide_requester(self, addr, name, code, allow, nickname=''):
        """允许或拒绝求片权限申请（也可用于修改已允许者的备注名）。返回 (是否成功, 提示)。"""
        key, record = self.store.requester_by_code(code)
        if record is None:
            self._reply(addr, '找不到这个申请编号。')
            return False, '找不到申请编号 %s' % code
        with self.store.lock, self.store.batch():
            opened = allow and record['status'] != ALLOWED  # 这次才开通求片权限
            record['status'] = ALLOWED if allow else BLOCKED
            if allow and nickname:
                record['name'] = nickname
            wish = record.pop('wish', '') if opened else ''
            who_name = record.get('name') or record['code']
            if opened:
                self._record('allow', None, who_name)
            self.store.commit()
        self.log.info(fmt('求片人', '允许求片' if allow else '拒绝求片', name, subject='%s %s' % (record['code'], who_name)))
        if not allow:
            self._reply(addr, '已拒绝 %s 的求片申请。' % who_name)
            return True, '已拒绝 %s' % who_name
        self._reply(addr, '已允许 %s 求片。' % who_name)
        if opened:
            hint = '发 %s求片 %s 接着求吧' % (self.p, wish) if wish else '发 %s求片 片名 就能求片' % self.p
            self._to_person(key, '求片权限已开通', '%s，发 %s帮助 查看全部指令。' % (hint, self.p))
        return True, '已允许 %s' % who_name

    # ================= 规则方案 =================

    def schemes(self):
        """全部规则方案（按保存顺序）。"""
        return self.store.data['schemes']

    def scheme_by_id(self, scheme_id):
        """按 ID 取方案；没有时返回 None。"""
        return next((s for s in self.schemes() if s['id'] == scheme_id), None) if scheme_id else None

    def scheme_for(self, request, scheme_id=None):
        """请求使用的方案：指定了就用指定的，否则按影片类型与二级分类自动选。"""
        return self.scheme_by_id(scheme_id) or pick_scheme(self.schemes(), request['media'].get('type'),
                                                           request['media'].get('category'))

    def save_schemes(self, raw_schemes, name):
        """整体保存方案列表（校验全部通过才保存）。返回 (是否成功, 提示)。"""
        try:
            schemes = [normalize_scheme(raw) for raw in raw_schemes]
        except RuleError as error:
            return False, str(error)
        if not schemes:
            return False, '至少保留一个方案'
        if len({s['id'] for s in schemes}) != len(schemes):
            return False, '方案 ID 重复'
        with self.store.lock:
            self.store.data['schemes'] = schemes
            self.store.commit()
        self.log.info(fmt('规则', '保存方案', name, '共 %d 个：%s' % (len(schemes), '、'.join(s['name'] for s in schemes))))
        return True, '已保存 %d 个方案' % len(schemes)

    # ================= MoviePilot 事件 =================

    def on_download_added(self, torrent_hash, media_key, seasons, subscription_id):
        """有下载任务添加：对上请求后记录种子，管理员直接下载时视为批准。订阅的下载按订阅 ID 对上，
        订阅可能已被 MoviePilot 判定完成（完成判定早于入库），这类请求也要挂上种子。"""
        now = self.clock()
        notices = []
        with self.store.lock:
            if not torrent_hash or self.store.requests_with_hash(torrent_hash):
                return
            if subscription_id is not None:
                targets = [r for r in self.store.requests_with_sid(subscription_id)
                           if r['status'] in ACTIVE or r['status'] == COMPLETED]
            else:
                targets = match_requests(self.store.data, media_key, seasons, CAN_DOWNLOAD)
            for request in targets:
                request['hashes'].append(torrent_hash)
                request['updated'] = now
                if self._is_own(request, now):
                    continue  # 插件自己正在提交的下载或建的订阅，由提交处记录和通知
                was = request['status']
                if was in (PENDING, APPROVED_DOWNLOAD):
                    self.store.transition(request, DOWNLOADING, 'MoviePilot', now)
                self.store.record(now, 'linked_download', request, 'MoviePilot')
                self.log.info(fmt('事件', '下载对上请求', '订阅 %s' % subscription_id if subscription_id else '直接下载',
                                  'hash %s' % torrent_hash[:8], subject=self._subject(request)))
                if was == PENDING:
                    notices.append((request, 'approved_download'))
                notices.append((request, 'start'))
            if targets:  # 没对上请求的下载（绝大多数）不写库
                self.store.commit()
        for request, text in notices:
            self._notify(request, text)

    def on_transfer(self, torrent_hash, media_key, title, season, episodes):
        """有文件整理入库：按请求与全库两种口径放进合并缓冲，静默后由 tick 发出。
        MoviePilot 在提交下载时就可能判定订阅完成，所以“订阅完成”的请求照样收入库通知；同一事件重投只算一次。"""
        now = self.clock()
        key = (torrent_hash, media_key, season, tuple(sorted(str(e) for e in episodes or [])))
        with self._seen_lock:  # 过期的去重记录由 tick 每分钟清理一次
            if torrent_hash and key in self._seen:
                return
            self._seen[key] = now
        notified = set()
        for request in self.store.requests_with_hash(torrent_hash):
            if request['status'] in CLOSED:
                continue
            self.batcher.add(('req', request['id']), title, season, episodes, now)
            kind = 'sub_new' if request['status'] in SUB_TRACKED else 'done'
            # 只有会收到这条请求入库通知的人才不再收全库入库，关掉了的人照样收全库通知
            notified.update(k for k in request['requesters'] if self.store.notices_of(k, self.settings.notices)[kind])
        if self._wanted_by('all_in'):
            self.batcher.add(('all', torrent_hash or media_key or title), title, season, episodes, now,
                             exclude=notified)

    def on_subscribe_added(self, sid, media_key, season, state, title):
        """有订阅新增：对上还没走完的请求（某一季的订阅不对上整部剧的请求）；并通知想看“新增订阅”的人。"""
        now = self.clock()
        notices, matched = [], set()
        with self.store.lock:
            linked = self.store.requests_with_sid(sid)
            seasons = {season} if season is not None else set()
            # 已关联这个订阅的请求（插件自己建的）之外，同片其他还没走完的请求也对上，例如单独求了这一季的
            targets = [r for r in match_requests(self.store.data, media_key, seasons, SUB_LINKABLE)
                       if sid not in r['sids'] and subscription_covers(r, season)]
            for request in linked + targets:
                matched.update(request['requesters'])
            targets = [r for r in targets if not self._is_own(r, now)]  # 插件自己建的订阅，由提交处关联
            for request in targets:
                self.store.record(now, 'linked_subscribe', request, 'MoviePilot')
                request['sids'] = sorted(set(request['sids']) | {sid})
                status, texts = after_subscription(request['status'], state == 'S')
                self.store.transition(request, status, 'MoviePilot', now)
                self.log.info(fmt('事件', '订阅对上请求', '订阅 %s' % sid, '暂停中' if state == 'S' else '已启用',
                                  subject=self._subject(request)))
                notices += [(request, text) for text in texts]
            if targets:
                self.store.commit()
        for request, text in notices:
            self._notify(request, text)
        self._broadcast('all_sub', '新增订阅', '新增了订阅：《%s》' % title, exclude=matched)

    def on_subscribe_modified(self, sid, old_state, new_state):
        """订阅状态变化：暂停中的订阅被启用时通知求片人。"""
        enabled = old_state == 'S' and new_state in ('N', 'R', 'P')
        targets = []
        with self.store.lock:
            for request in self.store.requests_with_sid(sid):
                if request['status'] == APPROVED_SUBSCRIBE and enabled:
                    self.store.set_status(request, SUBSCRIBED, self.clock())
                    self.store.record(self.clock(), 'sub_on', request)
                    targets.append(request)
            if targets:
                self.store.commit()
        for request in targets:
            self.log.info(fmt('事件', '订阅已启用', '订阅 %s' % sid, subject=self._subject(request)))
            self._notify(request, 'sub_on')

    def on_subscribe_finished(self, sid, deleted=False):
        """订阅完成或被删除：请求关联的订阅都结束后结束请求并通知求片人。"""
        targets, changed = [], False
        with self.store.lock:
            for request in self.store.requests_with_sid(sid):
                if request['status'] not in SUB_OPEN:
                    continue
                changed = True
                finished = set(request.setdefault('finished_sids', [])) | {sid}
                request['finished_sids'] = sorted(finished)
                if deleted:
                    request['deleted_sids'] = sorted(set(request.get('deleted_sids', [])) | {sid})
                request['updated'] = self.clock()
                if finished >= set(request['sids']):
                    # 多季订阅里有一季完成就算完成，全被删除才算取消
                    gone = set(request.get('deleted_sids', [])) >= set(request['sids'])
                    self.store.set_status(request, CANCELLED if gone else COMPLETED, self.clock())
                    self.store.record(self.clock(), 'sub_deleted' if gone else 'completed', request)
                    targets.append(request)
            if changed:
                self.store.commit()
        for request in targets:
            self.log.info(fmt('事件', '订阅已删除' if deleted else '订阅完成', '订阅 %s' % sid,
                              subject=self._subject(request)))
            if request['status'] == CANCELLED:
                self._notify(request, 'sub_cancelled')
            else:
                self._notify(request, 'sub_done', note='（有的季的订阅被管理员删除了）' if request.get('deleted_sids') else '')

    # ================= 定时任务 =================

    def tick(self):
        """每分钟执行：发出合并后的入库通知、处理过期请求、清理旧数据与过期会话。"""
        now = self.clock()
        self._flush_batches(self.batcher.due(now))
        self._expire(now)
        with self._seen_lock:
            self._seen = {k: t for k, t in self._seen.items() if now - t < TRANSFER_DEDUP}
        for key in [k for k, s in list(self.sessions.items()) if s['expires'] <= now]:
            self.sessions.pop(key, None)
        for rid, result in list(self.results.items()):
            request = self.store.request(rid)
            if result['state'] == 'searching' and now - result.get('started', now) > SEARCH_TIMEOUT:
                # 宿主调用卡住：按失败处理并释放占用，让管理员可以重新搜索；卡住的调用迟到返回时结果会被丢弃
                result.update(state='error', error='搜索超过 %d 分钟没有结果' % (SEARCH_TIMEOUT // 60), timed_out=True)
                self._release(rid)
                self.store.touch()
            elif result['state'] != 'searching' and (result['expires'] <= now or request is None
                                                     or request['status'] not in CAN_DOWNLOAD):
                self.results.pop(rid, None)  # 过期，或请求已不能再挑资源（入库、转订阅、拒绝、结束）
                self.store.touch()

    def flush_all(self):
        """立即发出所有还在合并等待中的入库通知（插件停用或重载前调用，内存里的缓冲之后就没了）。"""
        self._flush_batches(self.batcher.due(self.clock(), quiet=0))

    def _flush_batches(self, groups):
        """发出合并好的入库通知：关联请求的按请求通知，其余按全库入库通知。"""
        for key, group in groups:
            if key[0] == 'req':
                self._flush_request(key[1], group)
            else:
                text = batch_text(group)
                self._broadcast('all_in', '入库', '《%s》%s 已入库' % (group['title'], (' ' + text) if text else ''),
                                exclude=group['exclude'])

    def _flush_request(self, rid, group):
        """一个请求的入库合并结果：下载类标记已入库，订阅类通知新集入库。"""
        request = self.store.request(rid)
        detail = batch_text(group)
        with self.store.lock:
            if request is None or request['status'] in CLOSED:
                return  # 静默期内被结束跟踪的请求不再通知
            subscribed = request['status'] in SUB_TRACKED
            status = DONE if request['status'] == DOWNLOADING else request['status']
            self.store.set_status(request, status, self.clock())
            self.store.record(self.clock(), 'episodes' if subscribed else 'done', request, detail)
            request['library_stale'] = True
            self.store.commit()
        self._spawn(None, lambda: self._refresh_library(rid))
        self.log.info(fmt('入库', '新集入库' if subscribed else '已入库', detail, '%d 个文件' % group['count'],
                          subject=self._subject(request)))
        if subscribed:
            self._notify(request, 'sub_new', detail=detail or '')
        else:
            self._notify(request, 'done', detail=(detail + ' ') if detail else '')

    def _refresh_library(self, rid):
        """有文件入库后重新查一次媒体库，请求上的媒体库情况跟着更新（已在媒体库，或还缺哪几集）。"""
        request = self.store.request(rid)
        if request is None:
            return
        _, library = self.host.library_state(request['media'], request.get('season'))
        with self.store.lock:
            if self.store.request(rid) is request:
                request['library'] = library
                request.pop('library_stale', None)
                self.store.commit()

    def resume(self):
        """插件启用时接上上次没做完的事：
        - 停在“下载中”却一个种子都没有的请求（提交下载时插件停用或 MoviePilot 重启，下载没提交成）退回待选资源。
          要是下载其实提交成了，随后的下载事件会把种子对上，请求回到下载中；
        - 入库后还没来得及更新媒体库情况的请求（包括早先版本记下的）重新查一次媒体库。"""
        now, stale = self.clock(), []
        with self.store.lock:
            with self._busy_lock:
                busy = set(self._busy)
            reverted = [r for r in self.store.requests()
                        if r['status'] == DOWNLOADING and not r['hashes'] and r['id'] not in busy]
            for request in reverted:
                self.store.set_status(request, APPROVED_DOWNLOAD, now)
            if reverted:
                self.store.commit()
            stale = [r['id'] for r in self.store.requests() if r['status'] not in CLOSED
                     and (r.get('library_stale') or 'exists' not in (r.get('library') or {}))]
        for request in reverted:
            self.log.info(fmt('启动', '下载没提交成，退回待选资源', subject=self._subject(request)))
        for rid in stale:
            self._spawn(None, lambda rid=rid: self._refresh_library(rid))

    def _expire(self, now):
        """待审批超过设定天数的请求标记过期；已结束超过保留天数的请求删除。"""
        expire_before = now - self.settings.expire_days * 86400
        keep_before = now - self.settings.keep_days * 86400
        expired, removed = [], 0
        with self.store.lock:
            requests = self.store.data['requests']
            for rid, request in list(requests.items()):
                if request['status'] == PENDING and request['created'] < expire_before:
                    self.store.set_status(request, EXPIRED, now)
                    self.store.record(now, 'expire', request)
                    expired.append(request)
                elif request['status'] not in ACTIVE and request['updated'] < keep_before:
                    requests.pop(rid)
                    removed += 1
            if expired or removed:
                self.store.commit()
        for request in expired:
            self.log.info(fmt('过期', '待审批超过 %d 天' % self.settings.expire_days, subject=self._subject(request)))
            self._notify(request, 'expired')
        if removed:
            self.log.info(fmt('清理', '删除超过保留期的记录', '%d 条' % removed))

    # ================= 发送 =================

    def _announce(self, request):
        """把新请求发给管理员：指令放在最前，避免图文消息的摘要过长被截掉。"""
        rid = request['id']
        lines = ['回复 %s下载 %d 挑资源 · %s订阅 %d 建订阅 · %s拒绝 %d 原因' % (self.p, rid, self.p, rid, self.p, rid),
                 '求片人：%s' % self._names(request), '类型：%s' % (request['media'].get('type') or '未知')]
        if request.get('library'):
            lines.append('媒体库：%s' % library_summary(request['library']))
        if request.get('subscribed_seasons'):
            lines.append('已在订阅：第%s季' % '、'.join(map(str, request['subscribed_seasons'])))
        link = media_link(request['media'])
        if link:
            lines.append('详情：%s' % link)
        buttons = [[{'text': BUTTONS[action], 'callback_data': self.host.callback('%s:%d' % (action, rid))}
                    for action in ('dl', 'sub', 'rej')]]
        self._to_owner('求片 %s' % self._subject(request), '\n'.join(lines), buttons=buttons,
                       image=request['media'].get('poster'))

    def _to_owner(self, title, text, buttons=None, image=None, source=None, save_history=True):
        """发给管理员：作为插件消息、不指定接收人，由 MoviePilot 按各渠道勾选的消息类型与规则投递，
        不需要在插件里绑定；source 为通知实例名时只发往那一个渠道实例。"""
        self.outbox.put(('MoviePilot', source), lambda: self.host.notify_admins(
            title, text, image=image, buttons=buttons, source=source, save_history=save_history),
            subject=title or '管理员')

    def _to_person(self, key, title, text, image=None, link=None):
        """发给某个身份：管理员走 MoviePilot 的通知设置，其他人发到他求片用的聊天账号（link 是影片页面）。
        所有给人的通知都经这里。"""
        if key == OWNER_KEY:
            return self._to_owner(title, text, image=image)
        record = self.store.requester(key)
        if record:
            self._send(Addr.from_dict(record['addr']), title, text, image=image, link=link, reply=False)

    def _mirror(self, addr, title, text, buttons=None):
        """把管理员在一个渠道里收到的回复连同他发的指令，同步到其他已启用的渠道，各渠道看到同一段对话；
        回复带的按钮一并带上，支持按钮的渠道可以直接点。"""
        try:
            sources = [s for s in self.host.notification_sources() if s and s != addr.source]
        except Exception as error:
            return self.log.warning(fmt('通知', '读取通知渠道失败', str(error)))
        said = getattr(self._said, 'text', '')
        head = '在%s：%s' % (addr.source or addr.channel, said) if said else '在%s的对话' % (addr.source or addr.channel)
        body = '%s\n%s' % (title, text) if title else text
        for source in sources:
            self._to_owner(head, body, buttons=buttons, source=source, save_history=False)  # 不重复写进消息中心

    def _notify(self, request, text_key, **fields):
        """按通知开关把 TEXTS 里的一条通知发给请求的所有求片人。"""
        kind, title, template = TEXTS[text_key]
        text = template.format(label=request_label(request), **fields)
        for key in request['requesters']:
            if key == OWNER_KEY and kind in OWNER_MUTED:
                continue
            if self.store.notices_of(key, self.settings.notices).get(kind):
                self._to_person(key, title, text, image=request['media'].get('poster'),
                                link=media_link(request['media']))

    def _broadcast(self, kind, title, text, exclude=()):
        """发给打开了某类全库通知的人。"""
        for key in self.store.notice_keys():
            if key not in exclude and self.store.notices_of(key, self.settings.notices).get(kind):
                self._to_person(key, title, text)

    def _wanted_by(self, kind):
        """是否有人打开了某类全库通知。"""
        return any(self.store.notices_of(key, self.settings.notices).get(kind) for key in self.store.notice_keys())

    def _reply(self, addr, text, title=None, buttons=None):
        """回复发指令的人；是管理员时按设置把这段对话同步到其他渠道。"""
        self._send(addr, title, text, buttons=buttons, reply=True)
        if addr is not None and self.settings.sync_chat and self.store.owner_account(addr.key):
            self._mirror(addr, title, text, buttons)

    def _send(self, addr, title, text, buttons=None, image=None, link=None, reply=True):
        """排队定向发送一条消息；addr 为空（插件页面上的操作）时不发送。"""
        if addr is None:
            return
        self.outbox.put((addr.channel, addr.source), lambda: self.host.send(
            addr, title, text, buttons=buttons, image=image, link=link, reply=reply), subject=who(addr))

    def _spawn(self, addr, work, rid=None, undo=None):
        """在后台执行耗时操作（沿用发起时的指令上下文）；出错时记日志并告诉发起人。rid 为这次操作占用的请求。
        插件停用时还没开始的操作不再执行：undo 退回为它改过的状态，释放占用，并告诉发起人这次没做。"""
        said = getattr(self._said, 'text', '')

        def run():
            try:
                self._run_said(said, work)
            except Exception as error:
                self.log.exception(fmt('错误', '后台处理失败', str(error)))
                self._reply(addr, '处理失败：%s' % error)

        def dropped():
            try:
                if undo is not None:
                    undo()
            except Exception as error:
                self.log.exception(fmt('错误', '取消后台操作时出错', str(error)))
            finally:
                if rid is not None:
                    self._release(rid)
            self._reply(addr, '插件停用或正在更新，这次操作没有执行，请稍后再试一次。')
        try:
            self.host.spawn(run, on_drop=dropped)
        except Exception:
            if rid is not None:
                self._release(rid)
            raise

    def _who(self, me):
        """日志里的求片人：管理员用管理员名字，有备注名用备注名，否则用账号。"""
        if me.owner or (self.store.requester(me.key) or {}).get('name'):
            return self.store.display_name(me.key)
        return who(me.addr)

    def _is_own(self, request, now):
        """插件自己是不是正在给这条请求下载或建订阅。"""
        return self._own.get(request['id'], 0) > now

    def _subject(self, request):
        """日志与通知里的请求主题，例如 “#12 沙丘 (2021)”。"""
        return '#%d %s' % (request['id'], request_label(request))

    def _names(self, request):
        """请求的求片人显示名。"""
        return '、'.join(self.store.display_name(key) for key in request['requesters'])
