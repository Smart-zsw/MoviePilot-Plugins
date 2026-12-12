"""插件页面的数据接口：把流程中的请求、求片人、管理员、资源与规则方案整理成页面需要的 JSON，并把页面操作转交给流程。

每个方法返回 {success, message, data}，由插件入口包装成 MoviePilot 的接口响应；这里不依赖 FastAPI，便于测试。
"""
from collections import Counter
from datetime import datetime, timedelta

from .core import (ACTIVE, ALLOWED, APPLYING, APPROVED_DOWNLOAD, APPROVED_SUBSCRIBE, CAN_DOWNLOAD, CAN_SUBSCRIBE,
                   CLOSED, COMPLETED, DONE, DOWNLOADING, NOTICE_TYPES, NUMBERS, OWNER_KEY, PENDING, STATUS_LABELS,
                   STATUS_SHORT, SUBSCRIBED, TODO, Addr, filter_entries, is_tv, is_whole_series, keyword_problem,
                   library_summary, missing_seasons, request_label, request_seasons)
from .log import fmt
from .rules import ACTIONS, FIELDS, OPS, ORDER_KEYS, PRESETS, RuleError, normalize_scheme, preset, rank

# 求片流水线的阶段：键、显示名、包含的状态（按流程先后排列）
STAGES = (('pending', '待审批', (PENDING,)), ('approved', '已批准', (APPROVED_DOWNLOAD, APPROVED_SUBSCRIBE)),
          ('progress', '进行中', (DOWNLOADING, SUBSCRIBED)), ('done', '已入库', (DONE, COMPLETED)),
          ('closed', '未通过', CLOSED))
STAGE_OF = {status: key for key, _, statuses in STAGES for status in statuses}
# 阶段里的状态都在“等管理员处理”里时，这个阶段算“等你处理”的一部分
TODO_STAGES = {key for key, _, statuses in STAGES if set(statuses) <= set(TODO)}
WINDOW_DAYS = 30
RESOURCE_LIMIT = 500  # 一次返回给页面的资源条数上限
PREVIEW_LIMIT = 15    # 规则预览只展示排在最前的这么多条
WAITING_LIMIT = 8     # 状态面板“等你处理”最多展示的请求数
ACTIVITY_SHOWN = 7    # 状态面板“最近动态”展示的条数


def ok(data=None, message=''):
    """成功响应。"""
    return {'success': True, 'message': message, 'data': data}


def fail(message):
    """失败响应。"""
    return {'success': False, 'message': message, 'data': None}


class WebApi:
    """插件页面接口的实现。"""

    def __init__(self, service):
        """service 为当前生效的求片审批流程。"""
        self.service = service

    @property
    def store(self):
        """数据仓库。"""
        return self.service.store

    # ---------- 序列化 ----------

    def _person(self, key):
        """求片人或管理员的显示信息。"""
        return {'key': key, 'name': self.store.display_name(key)}

    def request_view(self, request):
        """一条请求的页面数据；能做哪些操作也在这里算好，页面只管显示。"""
        library = request.get('library') or {}
        result = self.service.results.get(request['id'])
        status = request['status']
        return {
            'id': request['id'], 'label': request_label(request),
            'media': request['media'], 'season': request.get('season'), 'status': status,
            'status_label': STATUS_LABELS[status], 'short_label': STATUS_SHORT[status],
            'todo': status in TODO, 'can_close': status in ACTIVE and status not in TODO,
            'whole_series': is_whole_series(request),
            'requesters': [self._person(k) for k in request['requesters']],
            'approver': request.get('approver') or '', 'reason': request.get('reason') or '',
            'error': (request.get('error') or {}).get('text', ''), 'created': request['created'],
            'stage': STAGE_OF[request['status']],
            'library': library_summary(library) if library else '', 'seasons': request_seasons(request),
            'missing_seasons': missing_seasons(library),
            'sids': request.get('sids', []), 'downloads': len(request.get('hashes', [])),
            'search': result['state'] if result else '',
            'can_download': status in CAN_DOWNLOAD, 'can_subscribe': status in CAN_SUBSCRIBE,
        }

    def _requester_view(self, key, record, counts):
        """求片人的页面数据；counts 是预先统计好的每人求片次数。"""
        return {'key': key, 'code': record['code'], 'name': record.get('name') or '', 'status': record['status'],
                'channel': record['addr']['channel'], 'source': record['addr']['source'],
                'userid': record['addr']['userid'], 'created': record.get('created'), 'requests': counts.get(key, 0),
                'notices': self.store.notices_of(key, self.service.settings.notices)}

    @staticmethod
    def _stages(requests):
        """流水线各阶段的数量，并标出哪些阶段属于“等你处理”。"""
        counts = Counter(STAGE_OF[r['status']] for r in requests)
        return [{'key': key, 'label': label, 'count': counts.get(key, 0), 'todo': key in TODO_STAGES}
                for key, label, _ in STAGES]

    @staticmethod
    def _entry_view(entry):
        """一条资源的页面数据（不含上下文对象）。"""
        return {'index': entry['index'], 'top': entry['top'], 'score': entry['score'],
                'reasons': [{'rule': name, 'effect': effect} for name, effect in entry['reasons']],
                'resource': entry['resource']}

    def _request_or_fail(self, rid):
        """按编号取请求，返回 (请求, None)；找不到时返回 (None, 失败响应)。"""
        request = self.store.request(rid)
        return (request, None) if request else (None, fail('找不到请求 #%s' % rid))

    @staticmethod
    def _outcome(done, message):
        """流程操作的 (是否成功, 提示) 转成接口响应。"""
        return ok(None, message) if done else fail(message)

    # ---------- 读取 ----------

    def overview(self, now, since=''):
        """页面首屏数据：请求、求片人、管理员、绑定码、方案列表与统计。since 是页面上次拿到的数据版本（tag），
        没有变化时只回一个“没变”，省得每次轮询都重新整理和传输全部请求。绑定码过期不改数据，所以有没有
        有效的绑定码也算在版本里。只读取，不生成绑定码。"""
        bind = self.store.bind_state(now)
        tag = '%d-%d' % (self.store.rev, bool(bind.get('code')))
        if since == tag:
            return ok({'unchanged': True, 'tag': tag})
        requests = sorted(self.store.requests(), key=lambda r: r['id'], reverse=True)
        views = [self.request_view(r) for r in requests]
        counts = Counter(k for r in requests for k in r['requesters'])
        requesters = sorted(self.store.requesters(), key=lambda i: i[1].get('created') or 0)
        settings = self.service.settings
        return ok({
            'tag': tag,
            'requests': views,
            'stages': self._stages(requests),
            'requesters': [self._requester_view(k, r, counts) for k, r in requesters],
            'owner': self._owner_view(),
            # 多次猜错后锁定：没有码，要管理员点“换个绑定码”才生成
            'bind': {'code': bind.get('code', ''), 'expires': bind.get('expires', 0), 'locked': bool(bind.get('locked')),
                     'command': '%s绑定审批 %s 你的名字' % (settings.prefix, bind['code']) if bind.get('code') else ''},
            'schemes': [{'id': s['id'], 'name': s['name']} for s in self.service.schemes()],
            'counts': {'todo': sum(1 for v in views if v['todo']),
                       'applying': sum(1 for _, r in requesters if r['status'] == APPLYING)},
            'prefix': settings.prefix, 'notice_types': NOTICE_TYPES,
        })

    def stats(self, now, since=''):
        """状态面板：各阶段数量、近 30 天概况、每日求片数、等待处理的请求、求片人排行与最近动态。
        数据版本和日期都没变（since 与 tag 相同）时只回一个“没变”；跨天时按日统计要滚动，所以日期也算在版本里。"""
        tag = '%d-%s' % (self.store.rev, datetime.fromtimestamp(now).strftime('%Y%m%d'))
        if since == tag:
            return ok({'unchanged': True, 'tag': tag})
        requests = self.store.requests()
        window_start = now - WINDOW_DAYS * 86400
        recent = [r for r in requests if r['created'] >= window_start]
        decided = [r['decided_at'] - r['created'] for r in recent if r.get('decided_at')]
        done = sum(1 for r in recent if STAGE_OF[r['status']] == 'done')
        finished = sum(1 for r in recent if r['status'] not in ACTIVE)
        # 按服务器本地时区逐日取零点（考虑夏令时）并给出日期标签，页面上的日期以服务器时区为准
        midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
        days = [midnight - timedelta(days=i) for i in range(13, -1, -1)]
        bounds = [d.timestamp() for d in days] + [(midnight + timedelta(days=1)).timestamp()]
        per_day = [0] * len(days)
        for request in requests:  # 一次遍历分桶
            if bounds[0] <= request['created'] < bounds[-1]:
                per_day[next(i for i in range(len(days)) if request['created'] < bounds[i + 1])] += 1
        daily = [{'day': bounds[i], 'label': days[i].strftime('%m-%d'), 'count': per_day[i]} for i in range(len(days))]
        ranking = Counter(k for r in recent for k in r['requesters'])
        people = Counter(r['status'] for _, r in self.store.requesters())
        waiting = sorted((r for r in requests if r['status'] in TODO), key=lambda r: r['created'])
        latest = max((r for r in requests if r['media'].get('poster')), key=lambda r: r['created'], default=None)
        return ok({
            'tag': tag,
            'stages': self._stages(requests),
            'window': {'days': WINDOW_DAYS, 'requests': len(recent), 'done': done, 'finished': finished,
                       'decide_minutes': round(sum(decided) / len(decided) / 60) if decided else None},
            'daily': daily,
            'waiting': [self.request_view(r) for r in waiting[:WAITING_LIMIT]], 'waiting_total': len(waiting),
            'latest': self.request_view(latest) if latest else None,
            'ranking': [dict(self._person(k), count=c) for k, c in ranking.most_common(5)],
            'activity': list(reversed(self.store.data['activity'][-ACTIVITY_SHOWN:])),
            'people': {'requesters': people[ALLOWED], 'applying': people[APPLYING]},
        })

    def resources(self, rid, keyword='', dropped=False):
        """请求的资源搜索状态与排好序的结果；被规则排除的只给数量，页面要看时（dropped）才返回。
        带 keyword（关键词或 /正则/）时只返回匹配的资源序号，页面在已有的列表里筛，不再重传全部资源。"""
        request, error = self._request_or_fail(rid)
        if error:
            return error
        result = self.service.results.get(request['id'])
        if not result:
            return ok({'state': ''})
        if keyword:
            problem = keyword_problem(keyword)
            if problem:
                return fail(problem)
            matched = filter_entries(result['entries'] + result['dropped'], keyword)
            return ok({'state': result['state'], 'indexes': [e['index'] for e in matched]})
        if dropped:
            return ok({'state': result['state'],
                       'dropped': [self._entry_view(e) for e in result['dropped'][:RESOURCE_LIMIT]]})
        return ok({'state': result['state'], 'error': result.get('error') or '', 'scheme_id': result['scheme_id'],
                   'scheme_name': result['scheme_name'], 'total': len(result['items']), 'kept': len(result['entries']),
                   'dropped_count': len(result['dropped']),
                   'entries': [self._entry_view(e) for e in result['entries'][:RESOURCE_LIMIT]]})

    @staticmethod
    def settings_meta():
        """设置页需要的整数项名称与范围、通知类型（与后端校验同一份定义）。"""
        return {'numbers': {key: {'label': label, 'low': low, 'high': high}
                            for key, (label, _, low, high) in NUMBERS.items()},
                'notices': NOTICE_TYPES}

    def schemes(self, rule_groups):
        """规则方案与编辑器需要的字段、比较方式、动作、排序键、预设和 MoviePilot 规则组。"""
        return ok({'schemes': self.service.schemes(),
                   'fields': [{'key': k, 'label': v[0], 'kind': v[1]} for k, v in FIELDS.items()],
                   'ops': {kind: [{'key': k, 'label': v} for k, v in ops.items()] for kind, ops in OPS.items()},
                   'actions': [{'key': k, 'label': v} for k, v in ACTIONS.items()],
                   'order_keys': [{'key': k, 'label': v} for k, v in ORDER_KEYS.items()],
                   'presets': [{'key': k, 'label': v} for k, v in PRESETS.items()],
                   'rule_groups': rule_groups})

    # ---------- 操作 ----------

    def search(self, rid, scheme_id, actor):
        """开始搜索资源（必要时先批准下载）。"""
        request, error = self._request_or_fail(rid)
        return error or self._outcome(*self.service.start_search(None, actor, request, scheme_id or None))

    def preview(self, rid, raw_scheme):
        """用页面上还没保存的方案给已搜到的资源排一次序，返回保留与排除的结果。"""
        request = self.store.request(rid)
        result = self.service.results.get(request['id']) if request else None
        if not result or result['state'] != 'done':
            return fail('先搜索这个请求的资源，再预览方案效果')
        try:
            scheme = normalize_scheme(raw_scheme)
        except RuleError as error:
            return fail(str(error))
        regroup = scheme['rule_groups'] != result['rule_groups']
        kept, dropped = rank(scheme, result['items'])
        return ok({'entries': [self._entry_view(e) for e in kept[:PREVIEW_LIMIT]], 'kept': len(kept),
                   'dropped': len(dropped), 'total': len(result['items'])},
                  '方案的 MoviePilot 规则组与本次搜索不同，预览只按插件规则计算，正式使用需重新搜索' if regroup else '')

    def apply_scheme(self, rid, scheme_id, actor):
        """改用另一个已保存的方案：规则组相同时直接重新排序，不同时（或还没有可用的搜索结果）按新方案重新搜索。"""
        request, error = self._request_or_fail(rid)
        if error:
            return error
        scheme = self.service.scheme_by_id(scheme_id)
        if scheme is None:
            return fail('找不到这个方案')
        if self.service.rerank(request, scheme):
            return ok(None, '已按方案“%s”重新排序' % scheme['name'])
        return self._outcome(*self.service.start_search(None, actor, request, scheme['id']))

    def download(self, rid, index, actor):
        """下载搜索结果中原始序号为 index 的资源。"""
        request = self.store.request(rid)
        result = self.service.results.get(request['id']) if request else None
        if not result or result['state'] != 'done':
            return fail('搜索结果已过期，请重新搜索')
        entry = next((e for e in result['entries'] + result['dropped'] if e['index'] == index), None)
        if entry is None:
            return fail('找不到这条资源，请刷新后再试')
        return self._outcome(*self.service.download(None, actor, request, entry))

    def subscribe(self, rid, seasons, params, enable, actor):
        """建订阅：电影不需要季；剧集至少选一季（已指定季的请求只能订那一季）。"""
        request, error = self._request_or_fail(rid)
        if error:
            return error
        if not is_tv(request['media']):
            seasons = [None]
        elif request.get('season') is not None:
            seasons = [request['season']]
        else:
            available = set(request_seasons(request))
            seasons = sorted({int(s) for s in seasons or [] if int(s) in available})
            if not seasons:
                return fail('请选择要订阅的季')
        clean = {}
        for key in ('quality', 'resolution', 'effect', 'include', 'exclude', 'downloader', 'save_path'):
            value = str((params or {}).get(key) or '').strip()
            if value:
                clean[key] = value
        sites = [int(s) for s in (params or {}).get('sites') or [] if str(s).isdecimal()]
        groups = [str(g) for g in (params or {}).get('filter_groups') or [] if str(g).strip()]
        if sites:
            clean['sites'] = sites
        if groups:
            clean['filter_groups'] = groups
        if (params or {}).get('best_version'):
            clean['best_version'] = 1
        return self._outcome(*self.service.subscribe(None, actor, request, seasons, clean, bool(enable)))

    def reject(self, rid, reason, actor):
        """拒绝请求。"""
        request, error = self._request_or_fail(rid)
        return error or self._outcome(*self.service.reject(None, actor, request, (reason or '').strip()))

    def close(self, rid, actor):
        """手动结束一个还在进行的请求。"""
        request, error = self._request_or_fail(rid)
        return error or self._outcome(*self.service.close(actor, request))

    def requester(self, key, action, name, notices, actor):
        """求片人操作：允许、拒绝、移除、改备注名与通知开关。"""
        record = self.store.requester(key)
        if record is None:
            return fail('找不到这个求片人')
        if action in ('allow', 'block'):
            return self._outcome(*self.service.decide_requester(None, actor, record['code'], action == 'allow',
                                                                name or ''))
        with self.store.lock:
            if action == 'remove':
                self.store.data['requesters'].pop(key, None)
                message = '已移除'
            elif action == 'update':
                record['name'] = (name or '').strip()[:30]
                if isinstance(notices, dict):
                    # 只保存和默认值不同的开关，之后改默认值时没单独改过的项仍跟着默认值走
                    defaults = self.service.settings.notices
                    record['notices'] = {k: bool(v) for k, v in notices.items()
                                         if k in NOTICE_TYPES and bool(v) != defaults.get(k)}
                message = '已保存'
            else:
                return fail('未知操作')
            self.store.commit()
        self.service.log.info(fmt('求片人', '页面%s' % message, actor, subject=record.get('name') or record['code']))
        return ok(None, message)

    def _owner_view(self):
        """管理员的名字与可以在聊天里回指令的账号。"""
        owner = self.store.data['owner']
        accounts = [{'key': Addr.from_dict(a['addr']).key, 'channel': a['addr']['channel'], 'source': a['addr']['source'],
                     'userid': a['addr']['userid'], 'bound': a.get('bound')} for a in owner['accounts']]
        return {'name': self.store.display_name(OWNER_KEY), 'accounts': accounts}

    def owner(self, action, name, key, actor):
        """管理员：改名，或解除某个聊天账号的绑定。"""
        with self.store.lock:
            owner = self.store.data['owner']
            if action == 'rename' and (name or '').strip():
                owner['name'] = name.strip()[:30]
                message = '已改名'
            elif action == 'unbind' and key and self.store.unbind_owner(key):
                message = '已解除绑定'
            else:
                return fail('账号不存在或操作不对')
            self.store.commit()
        self.service.log.info(fmt('管理员', '页面%s' % message, actor, key or ''))
        return ok(self._owner_view(), message)

    def renew_bind(self, now):
        """生成新的管理员绑定码（打开绑定对话框时没有有效的码，或管理员要换一个）。"""
        self.store.renew_bind_code(now)
        return ok(None, '已生成新的绑定码')

    def save_schemes(self, schemes, actor):
        """保存全部规则方案。"""
        done, message = self.service.save_schemes(schemes or [], actor)
        return ok(self.service.schemes(), message) if done else fail(message)

    @staticmethod
    def new_preset(key):
        """按预设生成一个新方案（不保存，由页面编辑后保存）。"""
        if key not in PRESETS:
            return fail('没有这个预设')
        return ok(preset(key))
