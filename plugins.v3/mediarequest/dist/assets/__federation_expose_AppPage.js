import { importShared } from './__federation_fn_import.js';
import { _ as _export_sfc, t as timeAgo, p as pubTime, i as initial, s as sizeText, a as pluginBase, n as names, b as posterUrl, c as call, d as clone, u as useHost, q as qualityOptions, r as resolutionOptions, e as effectOptions, f as stylesReady, g as formatTime, h as stageMeta } from './_plugin-vue_export-helper.js';
import { S as StatusPanel, P as Pipeline } from './StatusPanel.js';
import { S as SettingsForm } from './SettingsForm.js';

const {toDisplayString:_toDisplayString$4,normalizeClass:_normalizeClass$2,openBlock:_openBlock$5,createElementBlock:_createElementBlock$5,createCommentVNode:_createCommentVNode$4,unref:_unref$4,createTextVNode:_createTextVNode$4,Fragment:_Fragment$4,createElementVNode:_createElementVNode$4,renderList:_renderList$4,resolveComponent:_resolveComponent$4,createVNode:_createVNode$5,createBlock:_createBlock$4,mergeProps:_mergeProps$2,withCtx:_withCtx$4,withModifiers:_withModifiers,resolveDynamicComponent:_resolveDynamicComponent,withKeys:_withKeys$1} = await importShared('vue');


const _hoisted_1$5 = ["title"];
const _hoisted_2$4 = { class: "mr-torrent__site" };
const _hoisted_3$4 = ["src"];
const _hoisted_4$4 = {
  key: 0,
  class: "mr-torrent__peers num"
};
const _hoisted_5$3 = { class: "mr-torrent__title" };
const _hoisted_6$3 = {
  key: 1,
  class: "mr-tag mr-tone--primary me-1"
};
const _hoisted_7$3 = {
  key: 0,
  class: "mr-torrent__desc"
};
const _hoisted_8$3 = {
  key: 1,
  class: "mr-torrent__time"
};
const _hoisted_9$3 = { class: "mr-tags" };
const _hoisted_10$3 = {
  key: 0,
  class: "mr-rowitem__meta"
};
const _hoisted_11$3 = {
  key: 0,
  class: "mr-torrent__peers num"
};
const _hoisted_12$3 = { class: "mr-torrent__meta" };
const _hoisted_13$2 = {
  key: 0,
  class: "mr-torrent__spacer"
};

const {computed: computed$4} = await importShared('vue');

// 资源列表里的一条资源（卡片或列表行，同 MoviePilot 搜索结果页的样式），另外标出规则得分与原因。

const _sfc_main$5 = {
  __name: 'TorrentEntry',
  props: {
  entry: { type: Object, required: true },
  layout: { type: String, default: 'card' }, // card 或 row
  icon: { type: String, default: '' },       // 站点图标，没有时显示站点首字
  disabled: { type: Boolean, default: false },
},
  emits: ['pick'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const card = computed$4(() => props.layout === 'card');
const published = computed$4(() => timeAgo(pubTime(props.entry.resource)));
// 做种与下载人数：卡片放在顶部站点那一行，列表行放在右侧
const peers = computed$4(() => [[props.entry.resource.seeders, 'mdi-arrow-up', 'success'],
  [props.entry.resource.peers, 'mdi-arrow-down', 'warning']].filter(([count]) => count));

// 促销角标：免费绿、折扣橙、上传加成主题色，其余中性（与 MoviePilot 一致）
function promoKind(r) {
  if (!r.promo) return ''
  if (r.down === 0) return 'success'
  if (typeof r.down === 'number' && r.down < 1) return 'warning'
  if (typeof r.up === 'number' && r.up > 1) return 'primary'
  return 'muted'
}

// 标签行：顺序与配色同 MoviePilot（平台/分辨率蓝、质量主题色、编码橙、制作组绿、H&R 红、其他中性）
function tagsOf(r) {
  const tags = [];
  if (r.web_source) tags.push([r.web_source, 'info']);
  if (r.edition) tags.push([r.edition, 'primary']);
  if (r.resolution) tags.push([r.resolution, 'info']);
  if (r.video) tags.push([r.video, 'warning']);
  if (r.team) tags.push([r.team, 'success'])
  ;(r.label_list || []).forEach(l => tags.push([l, 'muted']));
  if (r.hr) tags.push(['H&R', 'error']);
  if (r.freedate) tags.push([r.freedate, 'warning']);
  return tags
}

const scoreColor = e => (e.score > 0 ? 'primary' : e.score < 0 ? 'error' : undefined);
const scoreText = e => (e.score > 0 ? `+${e.score}` : String(e.score));
const pick = () => !props.disabled && emit('pick');

return (_ctx, _cache) => {
  const _component_VIcon = _resolveComponent$4("VIcon");
  const _component_VChip = _resolveComponent$4("VChip");
  const _component_VTooltip = _resolveComponent$4("VTooltip");
  const _component_VBtn = _resolveComponent$4("VBtn");

  return (_openBlock$5(), _createBlock$4(_resolveDynamicComponent(card.value ? 'VCard' : 'div'), _mergeProps$2({
    class: card.value ? 'mr-torrent' : 'mr-rowitem'
  }, card.value ? { variant: 'flat', disabled: __props.disabled } : { role: 'button', tabindex: 0 }, {
    onClick: pick,
    onKeyup: _withKeys$1(pick, ["enter"])
  }), {
    default: _withCtx$4(() => [
      (promoKind(__props.entry.resource))
        ? (_openBlock$5(), _createElementBlock$5("span", {
            key: 0,
            class: _normalizeClass$2(["mr-promo", `mr-tone--${promoKind(__props.entry.resource)}`])
          }, _toDisplayString$4(__props.entry.resource.promo), 3))
        : _createCommentVNode$4("", true),
      _createElementVNode$4("div", {
        class: _normalizeClass$2(card.value ? 'mr-torrent__head' : 'mr-rowitem__site'),
        title: __props.entry.resource.site
      }, [
        _createElementVNode$4("span", _hoisted_2$4, [
          (__props.icon)
            ? (_openBlock$5(), _createElementBlock$5("img", {
                key: 0,
                src: __props.icon,
                alt: "",
                class: _normalizeClass$2(["mr-site-icon", { 'mr-site-icon--lg': !card.value }])
              }, null, 10, _hoisted_3$4))
            : (_openBlock$5(), _createElementBlock$5("span", {
                key: 1,
                class: _normalizeClass$2(["mr-site-icon mr-site-icon--text", { 'mr-site-icon--lg': !card.value }])
              }, _toDisplayString$4(_unref$4(initial)(__props.entry.resource.site)), 3)),
          (card.value)
            ? (_openBlock$5(), _createElementBlock$5(_Fragment$4, { key: 2 }, [
                _createTextVNode$4(_toDisplayString$4(__props.entry.resource.site), 1)
              ], 64))
            : _createCommentVNode$4("", true)
        ]),
        (card.value)
          ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_4$4, [
              (_openBlock$5(true), _createElementBlock$5(_Fragment$4, null, _renderList$4(peers.value, ([count, arrow, color]) => {
                return (_openBlock$5(), _createElementBlock$5("span", { key: arrow }, [
                  _createVNode$5(_component_VIcon, {
                    icon: arrow,
                    size: "14",
                    color: color
                  }, null, 8, ["icon", "color"]),
                  _createTextVNode$4(_toDisplayString$4(count), 1)
                ]))
              }), 128))
            ]))
          : _createCommentVNode$4("", true)
      ], 10, _hoisted_1$5),
      _createElementVNode$4("div", {
        class: _normalizeClass$2(card.value ? 'mr-torrent__body' : 'mr-rowitem__main')
      }, [
        _createElementVNode$4("div", _hoisted_5$3, [
          (__props.entry.top)
            ? (_openBlock$5(), _createBlock$4(_component_VIcon, {
                key: 0,
                icon: "mdi-pin",
                size: "14",
                color: "warning",
                class: "me-1",
                title: "规则置顶"
              }))
            : _createCommentVNode$4("", true),
          (__props.entry.resource.episodes)
            ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_6$3, _toDisplayString$4(__props.entry.resource.episodes), 1))
            : _createCommentVNode$4("", true),
          _createTextVNode$4(" " + _toDisplayString$4(__props.entry.resource.title), 1)
        ]),
        (__props.entry.resource.description)
          ? (_openBlock$5(), _createElementBlock$5("div", _hoisted_7$3, _toDisplayString$4(__props.entry.resource.description), 1))
          : _createCommentVNode$4("", true),
        (card.value && __props.entry.resource.pubdate)
          ? (_openBlock$5(), _createElementBlock$5("div", _hoisted_8$3, [
              _createVNode$5(_component_VIcon, {
                icon: "mdi-clock-outline",
                size: "14"
              }),
              _createTextVNode$4(_toDisplayString$4(published.value), 1)
            ]))
          : _createCommentVNode$4("", true),
        _createElementVNode$4("div", _hoisted_9$3, [
          (!card.value)
            ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_10$3, [
                _createTextVNode$4(_toDisplayString$4(__props.entry.resource.site), 1),
                (__props.entry.resource.pubdate)
                  ? (_openBlock$5(), _createElementBlock$5(_Fragment$4, { key: 0 }, [
                      _createTextVNode$4(" · " + _toDisplayString$4(published.value), 1)
                    ], 64))
                  : _createCommentVNode$4("", true)
              ]))
            : _createCommentVNode$4("", true),
          (_openBlock$5(true), _createElementBlock$5(_Fragment$4, null, _renderList$4(tagsOf(__props.entry.resource), ([text, tone], i) => {
            return (_openBlock$5(), _createElementBlock$5("span", {
              key: i,
              class: _normalizeClass$2(["mr-tag", `mr-tone--${tone}`])
            }, _toDisplayString$4(text), 3))
          }), 128))
        ])
      ], 2),
      _createElementVNode$4("div", {
        class: _normalizeClass$2(card.value ? 'mr-torrent__dock' : 'mr-rowitem__side')
      }, [
        (!card.value)
          ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_11$3, [
              (_openBlock$5(true), _createElementBlock$5(_Fragment$4, null, _renderList$4(peers.value, ([count, arrow, color]) => {
                return (_openBlock$5(), _createElementBlock$5("span", { key: arrow }, [
                  _createVNode$5(_component_VIcon, {
                    icon: arrow,
                    size: "14",
                    color: color
                  }, null, 8, ["icon", "color"]),
                  _createTextVNode$4(_toDisplayString$4(count), 1)
                ]))
              }), 128))
            ]))
          : _createCommentVNode$4("", true),
        _createElementVNode$4("div", _hoisted_12$3, [
          _createVNode$5(_component_VTooltip, {
            location: "top",
            disabled: !__props.entry.reasons.length
          }, {
            activator: _withCtx$4(({ props: tip }) => [
              _createVNode$5(_component_VChip, _mergeProps$2(tip, {
                size: "x-small",
                color: scoreColor(__props.entry),
                variant: "tonal",
                label: ""
              }), {
                default: _withCtx$4(() => [
                  _createTextVNode$4("第 " + _toDisplayString$4(__props.entry.rank) + " · " + _toDisplayString$4(scoreText(__props.entry)) + " 分", 1)
                ]),
                _: 1
              }, 16, ["color"])
            ]),
            default: _withCtx$4(() => [
              (_openBlock$5(true), _createElementBlock$5(_Fragment$4, null, _renderList$4(__props.entry.reasons, (reason, i) => {
                return (_openBlock$5(), _createElementBlock$5("div", { key: i }, _toDisplayString$4(reason.rule) + "：" + _toDisplayString$4(reason.effect), 1))
              }), 128))
            ]),
            _: 1
          }, 8, ["disabled"]),
          (card.value)
            ? (_openBlock$5(), _createElementBlock$5("span", _hoisted_13$2))
            : _createCommentVNode$4("", true),
          _createVNode$5(_component_VChip, {
            color: "primary",
            size: "x-small",
            variant: "tonal",
            label: "",
            class: "num"
          }, {
            default: _withCtx$4(() => [
              _createTextVNode$4(_toDisplayString$4(_unref$4(sizeText)(__props.entry.resource.size)), 1)
            ]),
            _: 1
          }),
          (__props.entry.resource.page_url)
            ? (_openBlock$5(), _createBlock$4(_component_VBtn, {
                key: 1,
                icon: "mdi-information-outline",
                size: "small",
                variant: "text",
                color: "primary",
                href: __props.entry.resource.page_url,
                target: "_blank",
                rel: "noopener",
                "aria-label": "查看详情",
                onClick: _cache[0] || (_cache[0] = _withModifiers(() => {}, ["stop"]))
              }, null, 8, ["href"]))
            : _createCommentVNode$4("", true)
        ])
      ], 2)
    ]),
    _: 1
  }, 16, ["class"]))
}
}

};
const TorrentEntry = /*#__PURE__*/_export_sfc(_sfc_main$5, [['__scopeId',"data-v-89038b97"]]);

const {useModel:_useModel$1,mergeModels:_mergeModels$1} = await importShared('vue');

const {unref:_unref$3,openBlock:_openBlock$4,createElementBlock:_createElementBlock$4,createCommentVNode:_createCommentVNode$3,toDisplayString:_toDisplayString$3,createTextVNode:_createTextVNode$3,resolveComponent:_resolveComponent$3,withCtx:_withCtx$3,createVNode:_createVNode$4,createBlock:_createBlock$3,createElementVNode:_createElementVNode$3,mergeProps:_mergeProps$1,renderList:_renderList$3,Fragment:_Fragment$3} = await importShared('vue');


const _hoisted_1$4 = ["src"];
const _hoisted_2$3 = { class: "mr-res__controls" };
const _hoisted_3$3 = { class: "mr-filter__bar" };
const _hoisted_4$3 = { class: "mr-filter__dims" };
const _hoisted_5$2 = { class: "d-flex pa-2 pb-0" };
const _hoisted_6$2 = {
  key: 0,
  class: "mr-filter__picked"
};
const _hoisted_7$2 = { class: "me-1" };
const _hoisted_8$2 = { class: "text-caption text-medium-emphasis mb-3" };
const _hoisted_9$2 = {
  key: 0,
  class: "mr-res__empty"
};
const _hoisted_10$2 = {
  key: 0,
  class: "mr-cards"
};
const _hoisted_11$2 = { class: "mb-1" };
const _hoisted_12$2 = { class: "text-caption text-medium-emphasis" };

const {computed: computed$3,nextTick: nextTick$1,onBeforeUnmount: onBeforeUnmount$1,reactive,ref: ref$3,watch: watch$3} = await importShared('vue');

const PAGE = 60;            // 资源多时先渲染这么多张，滚到底再接着加

const _sfc_main$4 = {
  __name: 'ResourceDialog',
  props: /*@__PURE__*/_mergeModels$1({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  request: { type: Object, default: null },
  schemes: { type: Array, default: () => [] },
}, {
    "modelValue": { type: Boolean, default: false },
    "modelModifiers": {},
  }),
  emits: /*@__PURE__*/_mergeModels$1(['notify', 'changed'], ["update:modelValue"]),
  setup(__props, { emit: __emit }) {

const props = __props;
const open = _useModel$1(__props, "modelValue");
const emit = __emit;

const base = computed$3(() => pluginBase(props.pluginId));
const state = ref$3({ state: '' });
const dropped = ref$3(null);  // 被规则排除的资源：第一次切过去看时才读取，null 表示还没读
const keyword = ref$3('');
const schemeId = ref$3('');
const showDropped = ref$3(false);
const busy = ref$3(false);
const confirmEntry = ref$3(null);
const matched = ref$3(null);  // 关键词筛选命中的资源序号（Set）；没写关键词时为 null
let pollTimer = null;
let filterTimer = null;
const limit = ref$3(PAGE);
const sentinel = ref$3(null);
let observer = null;

// ---------- 与 MoviePilot 搜索结果页一致的筛选、排序与视图 ----------

// 筛选维度：取值都从当前结果里聚合，同一维度内取并集、不同维度取交集
const dimensions = [
  { key: 'site', label: '站点', icon: 'mdi-server-network', values: r => [r.site] },
  { key: 'season', label: '季', icon: 'mdi-television-classic', values: r => [r.episodes] },
  { key: 'webSource', label: '源', icon: 'mdi-television-play', values: r => [r.web_source] },
  { key: 'subtitle', label: '字幕', icon: 'mdi-subtitles-outline', values: r => (r.label_list || []).filter(l => l === '中字' || l === '特效') },
  { key: 'promo', label: '促销状态', icon: 'mdi-gift-outline', values: r => [r.promo] },
  { key: 'video', label: '视频编码', icon: 'mdi-video-vintage', values: r => [r.video] },
  { key: 'edition', label: '质量', icon: 'mdi-quality-high', values: r => [r.edition] },
  { key: 'resolution', label: '分辨率', icon: 'mdi-monitor-screenshot', values: r => [r.resolution] },
  { key: 'team', label: '制作组', icon: 'mdi-account-group-outline', values: r => [r.team] },
];
const picked = reactive(Object.fromEntries(dimensions.map(d => [d.key, []])));
const sortOptions = [
  { key: 'default', label: '规则排序' },
  { key: 'site', label: '站点' },
  { key: 'size', label: '大小' },
  { key: 'seeders', label: '做种数' },
  { key: 'pubdate', label: '发布时间' },
];
const sortKey = ref$3(localStorage.getItem('MRTorrentsSortField') || 'default');
const sortDesc = ref$3(localStorage.getItem('MRTorrentsSortType') !== 'asc');
const viewType = ref$3(localStorage.getItem('MRTorrentsViewType') === 'row' ? 'row' : 'card');
watch$3(sortKey, v => localStorage.setItem('MRTorrentsSortField', v));
watch$3(sortDesc, v => localStorage.setItem('MRTorrentsSortType', v ? 'desc' : 'asc'));
watch$3(viewType, v => localStorage.setItem('MRTorrentsViewType', v));

const schemeItems = computed$3(() => [{ title: '自动选择', value: '' }, ...props.schemes.map(s => ({ title: s.name, value: s.id }))]);
const collator = new Intl.Collator('zh');
// 每条资源的规则排名与各维度取值只在结果变化时算一次；关键词筛选、维度筛选都在这份上面做
const annotated = computed$3(() =>
  ((showDropped.value ? dropped.value : state.value.entries) || []).map((e, i) => ({
    ...e,
    rank: i + 1,
    dims: Object.fromEntries(dimensions.map(d => [d.key, d.values(e.resource).filter(Boolean)])),
  })),
);
const source = computed$3(() => (matched.value ? annotated.value.filter(e => matched.value.has(e.index)) : annotated.value));
const pickedSets = computed$3(() => Object.fromEntries(dimensions.map(d => [d.key, new Set(picked[d.key])])));
// 资源不满足的筛选维度（没选值的维度都算满足）
const failedDims = entry => dimensions.filter(d => pickedSets.value[d.key].size && !entry.dims[d.key].some(v => pickedSets.value[d.key].has(v)));
const checked = computed$3(() => source.value.map(entry => ({ entry, failed: failedDims(entry) })));

// 每个维度的可选值只看满足其他维度条件的资源：全都满足的资源给每个维度提供取值，只差一个维度的只给那个维度。
// 已选的值始终保留，方便取消
const options = computed$3(() => {
  const found = Object.fromEntries(dimensions.map(d => [d.key, new Set(picked[d.key])]));
  for (const { entry, failed } of checked.value) {
    if (failed.length > 1) continue
    for (const d of failed.length ? failed : dimensions) entry.dims[d.key].forEach(v => found[d.key].add(v));
  }
  return Object.fromEntries(dimensions.map(d => [d.key, [...found[d.key]].sort((a, b) => collator.compare(String(a), String(b)))]))
});
const pickedCount = computed$3(() => dimensions.reduce((n, d) => n + picked[d.key].length, 0));

const visible = computed$3(() => {
  const list = checked.value.filter(c => !c.failed.length).map(c => c.entry);
  if (sortKey.value === 'default') return sortDesc.value ? list : [...list].reverse()
  const value = {
    site: e => e.resource.site || '',
    size: e => e.resource.size || 0,
    seeders: e => e.resource.seeders || 0,
    pubdate: e => pubTime(e.resource),
  }[sortKey.value];
  const sign = sortDesc.value ? -1 : 1;
  return [...list].sort((a, b) => {
    const x = value(a);
    const y = value(b);
    return (typeof x === 'string' ? collator.compare(x, y) : x - y) * sign
  })
});

function clearPicked() {
  dimensions.forEach(d => (picked[d.key] = []));
}

// 站点图标：与 MoviePilot 用同一个接口，按站点缓存并合并同时发出的请求
const icons = ref$3({});
const iconRequested = new Set();
async function loadIcons(entries) {
  const ids = [...new Set(entries.map(e => e.resource.site_id))].filter(id => id != null && id !== '' && !iconRequested.has(id));
  if (!ids.length) return
  ids.forEach(id => iconRequested.add(id));
  const found = await Promise.all(
    ids.map(id =>
      props.api
        .get(`site/icon/${id}`)
        .then(res => res?.icon ?? res?.data?.icon ?? '')
        .catch(() => ''),
    ),
  );
  icons.value = { ...icons.value, ...Object.fromEntries(ids.map((id, i) => [id, found[i]])) };
}
const siteIcon = id => icons.value[id] || '';
watch$3(annotated, list => loadIcons(list));

// 渐进渲染：筛选、排序或切换视图后从头显示，滚到列表底部的占位元素时再加一批
const rendered = computed$3(() => visible.value.slice(0, limit.value));
watch$3([visible, viewType], () => (limit.value = PAGE));
// 加完一批后重新观察：重新观察必定回调一次，占位元素仍在可视区就接着加，不必等再次滚动
watch$3(sentinel, element => {
  observer?.disconnect();
  if (!element) return
  observer = new IntersectionObserver(async items => {
    if (!items.some(item => item.isIntersecting) || limit.value >= visible.value.length) return
    limit.value += PAGE;
    await nextTick$1();
    if (sentinel.value === element) {
      observer.unobserve(element);
      observer.observe(element);
    }
  });
  observer.observe(element);
});

// ---------- 数据读取与操作 ----------

// 读取搜索状态与结果；还在搜索时每 2 秒再查一次。
// 每次读取编号，只采用最后一次发出的结果：快速换方案、重新搜索或关掉再打开别的请求时，晚到的旧结果不会覆盖新的。
let loadSeq = 0;
async function load() {
  if (!props.request) return
  const seq = ++loadSeq;
  const rid = props.request.id;
  try {
    const { data } = await call(props.api, 'get', `${base.value}/resources`, { rid });
    if (seq !== loadSeq || !open.value || props.request?.id !== rid) return
    state.value = data || { state: '' };
    dropped.value = null;  // 结果可能已重排，排除的也要重新读
    if (data?.scheme_id && !schemeId.value) schemeId.value = data.scheme_id;
    if (data?.state === 'done') {
      if (keyword.value) loadMatches();
      if (showDropped.value) loadDropped();
    }
  } catch (error) {
    if (seq !== loadSeq) return
    emit('notify', error.message, 'error');
  }
  clearTimeout(pollTimer);
  if (open.value && state.value.state === 'searching') pollTimer = setTimeout(load, 2000);
}

let droppedSeq = 0;
async function loadDropped() {
  const seq = ++droppedSeq;
  try {
    const { data } = await call(props.api, 'get', `${base.value}/resources`, { rid: props.request.id, dropped: true });
    if (seq === droppedSeq) dropped.value = data.dropped || [];
  } catch (error) {
    if (seq === droppedSeq) emit('notify', error.message, 'error');
  }
}

function toggleDropped() {
  showDropped.value = !showDropped.value;
  clearPicked();
  if (showDropped.value && !dropped.value) loadDropped();
}

// 关键词或 /正则/ 筛选：服务端只回命中的资源序号，在已有的列表里筛，不重传全部资源。
let matchSeq = 0;
async function loadMatches() {
  const text = (keyword.value || '').trim();
  const seq = ++matchSeq;
  if (!text) return (matched.value = null)
  try {
    const { data } = await call(props.api, 'get', `${base.value}/resources`, { rid: props.request.id, keyword: text });
    if (seq === matchSeq) matched.value = new Set(data.indexes || []);
  } catch (error) {
    if (seq === matchSeq) emit('notify', error.message, 'error');
  }
}

// 开始搜索（还在待审批的请求会同时批准下载）。
async function search() {
  busy.value = true;
  try {
    await call(props.api, 'post', `${base.value}/search`, { rid: props.request.id, scheme_id: schemeId.value });
    state.value = { state: 'searching' };
    clearPicked();
    emit('changed');
    clearTimeout(pollTimer);
    pollTimer = setTimeout(load, 1500);
  } catch (error) {
    emit('notify', error.message, 'error');
  } finally {
    busy.value = false;
  }
}

// 换方案：规则组相同时服务端直接重排，否则按新方案重新搜索；读取一次后自动跟上搜索进度。
async function changeScheme(value) {
  schemeId.value = value;
  if (state.value.state !== 'done' || !value) return
  try {
    const { message } = await call(props.api, 'post', `${base.value}/apply_scheme`, { rid: props.request.id, scheme_id: value });
    emit('notify', message, 'success');
    load();
  } catch (error) {
    emit('notify', error.message, 'error');
  }
}

async function download() {
  const entry = confirmEntry.value;
  confirmEntry.value = null;
  busy.value = true;
  try {
    const { message } = await call(props.api, 'post', `${base.value}/download`, { rid: props.request.id, index: entry.index });
    emit('notify', message || '已提交下载', 'success');
    emit('changed');
  } catch (error) {
    emit('notify', error.message, 'error');
  } finally {
    busy.value = false;
  }
}

watch$3(open, value => {
  if (value) {
    schemeId.value = '';
    keyword.value = '';
    matched.value = null;
    showDropped.value = false;
    dropped.value = null;
    clearPicked();
    load();
  } else clearTimeout(pollTimer);
});
watch$3(keyword, () => {
  clearTimeout(filterTimer);
  filterTimer = setTimeout(loadMatches, 400);
});
onBeforeUnmount$1(() => {
  clearTimeout(pollTimer);
  clearTimeout(filterTimer);
  observer?.disconnect();
});

return (_ctx, _cache) => {
  const _component_VCardTitle = _resolveComponent$3("VCardTitle");
  const _component_VCardSubtitle = _resolveComponent$3("VCardSubtitle");
  const _component_VBtn = _resolveComponent$3("VBtn");
  const _component_VCardItem = _resolveComponent$3("VCardItem");
  const _component_VDivider = _resolveComponent$3("VDivider");
  const _component_VSelect = _resolveComponent$3("VSelect");
  const _component_VTextField = _resolveComponent$3("VTextField");
  const _component_VSpacer = _resolveComponent$3("VSpacer");
  const _component_VAlert = _resolveComponent$3("VAlert");
  const _component_VProgressCircular = _resolveComponent$3("VProgressCircular");
  const _component_VCard = _resolveComponent$3("VCard");
  const _component_VChip = _resolveComponent$3("VChip");
  const _component_VIcon = _resolveComponent$3("VIcon");
  const _component_VListItem = _resolveComponent$3("VListItem");
  const _component_VList = _resolveComponent$3("VList");
  const _component_VMenu = _resolveComponent$3("VMenu");
  const _component_VChipGroup = _resolveComponent$3("VChipGroup");
  const _component_VCardText = _resolveComponent$3("VCardText");
  const _component_VBtnToggle = _resolveComponent$3("VBtnToggle");
  const _component_VCardActions = _resolveComponent$3("VCardActions");
  const _component_VDialog = _resolveComponent$3("VDialog");

  return (_openBlock$4(), _createBlock$3(_component_VDialog, {
    modelValue: open.value,
    "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((open).value = $event)),
    "max-width": "90rem",
    scrollable: "",
    fullscreen: _ctx.$vuetify.display.smAndDown
  }, {
    default: _withCtx$3(() => [
      (__props.request)
        ? (_openBlock$4(), _createBlock$3(_component_VCard, {
            key: 0,
            class: "mr-res"
          }, {
            default: _withCtx$3(() => [
              _createVNode$4(_component_VCardItem, null, {
                prepend: _withCtx$3(() => [
                  (__props.request.media.poster)
                    ? (_openBlock$4(), _createElementBlock$4("img", {
                        key: 0,
                        src: _unref$3(posterUrl)(__props.request.media.poster),
                        alt: "",
                        class: "mr-dialog-poster"
                      }, null, 8, _hoisted_1$4))
                    : _createCommentVNode$3("", true)
                ]),
                append: _withCtx$3(() => [
                  _createVNode$4(_component_VBtn, {
                    icon: "mdi-close",
                    variant: "text",
                    "aria-label": "关闭",
                    onClick: _cache[0] || (_cache[0] = $event => (open.value = false))
                  })
                ]),
                default: _withCtx$3(() => [
                  _createVNode$4(_component_VCardTitle, null, {
                    default: _withCtx$3(() => [
                      _createTextVNode$3("挑选资源：" + _toDisplayString$3(__props.request.label), 1)
                    ]),
                    _: 1
                  }),
                  _createVNode$4(_component_VCardSubtitle, null, {
                    default: _withCtx$3(() => [
                      _createTextVNode$3("#" + _toDisplayString$3(__props.request.id) + "，" + _toDisplayString$3(_unref$3(names)(__props.request)) + " 求的片", 1)
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              }),
              _createVNode$4(_component_VDivider),
              _createVNode$4(_component_VCardText, { class: "mr-res__body" }, {
                default: _withCtx$3(() => [
                  _createElementVNode$3("div", _hoisted_2$3, [
                    _createVNode$4(_component_VSelect, {
                      "model-value": schemeId.value,
                      items: schemeItems.value,
                      label: "规则方案",
                      density: "compact",
                      "hide-details": "",
                      class: "mr-res__scheme",
                      "onUpdate:modelValue": changeScheme
                    }, null, 8, ["model-value", "items"]),
                    _createVNode$4(_component_VTextField, {
                      modelValue: keyword.value,
                      "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((keyword).value = $event)),
                      placeholder: "关键词或 /正则/",
                      "prepend-inner-icon": "mdi-magnify",
                      density: "compact",
                      clearable: "",
                      "hide-details": "",
                      class: "mr-res__keyword"
                    }, null, 8, ["modelValue"]),
                    _createVNode$4(_component_VSpacer),
                    (state.value.dropped_count || showDropped.value)
                      ? (_openBlock$4(), _createBlock$3(_component_VBtn, {
                          key: 0,
                          variant: showDropped.value ? 'flat' : 'tonal',
                          color: "secondary",
                          size: "small",
                          onClick: toggleDropped
                        }, {
                          default: _withCtx$3(() => [
                            _createTextVNode$3(_toDisplayString$3(showDropped.value ? '看保留的' : `被规则排除的 ${state.value.dropped_count} 个`), 1)
                          ]),
                          _: 1
                        }, 8, ["variant"]))
                      : _createCommentVNode$3("", true),
                    _createVNode$4(_component_VBtn, {
                      color: "primary",
                      size: "small",
                      loading: busy.value || state.value.state === 'searching',
                      "prepend-icon": "mdi-magnify",
                      onClick: search
                    }, {
                      default: _withCtx$3(() => [
                        _createTextVNode$3(_toDisplayString$3(state.value.state ? '重新搜索' : '搜索资源'), 1)
                      ]),
                      _: 1
                    }, 8, ["loading"])
                  ]),
                  (!state.value.state)
                    ? (_openBlock$4(), _createBlock$3(_component_VAlert, {
                        key: 0,
                        type: "info",
                        variant: "tonal",
                        density: "compact"
                      }, {
                        default: _withCtx$3(() => [
                          _createTextVNode$3(" 还没有搜索。点“搜索资源”后按规则方案排序" + _toDisplayString$3(__props.request.status === 'pending' ? '，同时批准这条请求' : '') + "；方案选“自动选择”时按影片类型和分类匹配。 ", 1)
                        ]),
                        _: 1
                      }))
                    : (state.value.state === 'error')
                      ? (_openBlock$4(), _createBlock$3(_component_VAlert, {
                          key: 1,
                          type: "error",
                          variant: "tonal",
                          density: "compact",
                          text: `搜索失败：${state.value.error}`
                        }, null, 8, ["text"]))
                      : (state.value.state === 'searching')
                        ? (_openBlock$4(), _createBlock$3(_component_VCard, {
                            key: 2,
                            class: "mr-res__searching",
                            variant: "flat"
                          }, {
                            default: _withCtx$3(() => [
                              _createVNode$4(_component_VProgressCircular, {
                                indeterminate: "",
                                color: "primary",
                                size: "40",
                                width: "4"
                              }),
                              _cache[8] || (_cache[8] = _createElementVNode$3("div", null, [
                                _createElementVNode$3("div", { class: "font-weight-medium" }, "正在搜索各站点"),
                                _createElementVNode$3("div", { class: "text-caption text-medium-emphasis" }, "资源多时需要半分钟左右")
                              ], -1))
                            ]),
                            _: 1
                          }))
                        : (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 3 }, [
                            _createVNode$4(_component_VCard, {
                              class: "mr-filter",
                              variant: "flat"
                            }, {
                              default: _withCtx$3(() => [
                                _createElementVNode$3("div", _hoisted_3$3, [
                                  _createVNode$4(_component_VChip, {
                                    color: "primary",
                                    variant: "flat",
                                    size: "small",
                                    "prepend-icon": "mdi-magnify",
                                    class: "mr-filter__count"
                                  }, {
                                    default: _withCtx$3(() => [
                                      _createTextVNode$3(_toDisplayString$3(visible.value.length) + " 个资源", 1)
                                    ]),
                                    _: 1
                                  }),
                                  _createVNode$4(_component_VMenu, { transition: "slide-y-transition" }, {
                                    activator: _withCtx$3(({ props: menu }) => [
                                      _createVNode$4(_component_VBtn, _mergeProps$1(menu, {
                                        variant: "text",
                                        size: "small",
                                        class: "mr-filter__sort"
                                      }), {
                                        default: _withCtx$3(() => [
                                          _createVNode$4(_component_VIcon, {
                                            icon: sortDesc.value ? 'mdi-sort-descending' : 'mdi-sort-ascending',
                                            size: "18",
                                            class: "me-1"
                                          }, null, 8, ["icon"]),
                                          _createTextVNode$3(" " + _toDisplayString$3(sortOptions.find(o => o.key === sortKey.value)?.label) + " ", 1),
                                          _createVNode$4(_component_VIcon, {
                                            icon: "mdi-chevron-down",
                                            size: "16"
                                          })
                                        ]),
                                        _: 1
                                      }, 16)
                                    ]),
                                    default: _withCtx$3(() => [
                                      _createVNode$4(_component_VList, {
                                        density: "compact",
                                        "min-width": "140"
                                      }, {
                                        default: _withCtx$3(() => [
                                          _createVNode$4(_component_VListItem, {
                                            title: "降序",
                                            active: sortDesc.value,
                                            color: "primary",
                                            onClick: _cache[2] || (_cache[2] = $event => (sortDesc.value = true))
                                          }, null, 8, ["active"]),
                                          _createVNode$4(_component_VListItem, {
                                            title: "升序",
                                            active: !sortDesc.value,
                                            color: "primary",
                                            onClick: _cache[3] || (_cache[3] = $event => (sortDesc.value = false))
                                          }, null, 8, ["active"]),
                                          _createVNode$4(_component_VDivider, { class: "my-1" }),
                                          (_openBlock$4(), _createElementBlock$4(_Fragment$3, null, _renderList$3(sortOptions, (o) => {
                                            return _createVNode$4(_component_VListItem, {
                                              key: o.key,
                                              title: o.label,
                                              active: sortKey.value === o.key,
                                              color: "primary",
                                              onClick: $event => (sortKey.value = o.key)
                                            }, null, 8, ["title", "active", "onClick"])
                                          }), 64))
                                        ]),
                                        _: 1
                                      })
                                    ]),
                                    _: 1
                                  }),
                                  _cache[11] || (_cache[11] = _createElementVNode$3("span", { class: "mr-filter__divider" }, null, -1)),
                                  _createElementVNode$3("div", _hoisted_4$3, [
                                    (_openBlock$4(), _createElementBlock$4(_Fragment$3, null, _renderList$3(dimensions, (d) => {
                                      return (_openBlock$4(), _createElementBlock$4(_Fragment$3, {
                                        key: d.key
                                      }, [
                                        (options.value[d.key].length)
                                          ? (_openBlock$4(), _createBlock$3(_component_VMenu, {
                                              key: 0,
                                              "close-on-content-click": false
                                            }, {
                                              activator: _withCtx$3(({ props: menu }) => [
                                                _createVNode$4(_component_VBtn, _mergeProps$1({ ref_for: true }, menu, {
                                                  variant: "tonal",
                                                  size: "small",
                                                  color: "primary",
                                                  rounded: "pill",
                                                  "prepend-icon": d.icon
                                                }), {
                                                  default: _withCtx$3(() => [
                                                    _createTextVNode$3(_toDisplayString$3(d.label) + " ", 1),
                                                    (picked[d.key].length)
                                                      ? (_openBlock$4(), _createBlock$3(_component_VChip, {
                                                          key: 0,
                                                          size: "x-small",
                                                          color: "primary",
                                                          variant: "elevated",
                                                          class: "ms-1"
                                                        }, {
                                                          default: _withCtx$3(() => [
                                                            _createTextVNode$3(_toDisplayString$3(picked[d.key].length), 1)
                                                          ]),
                                                          _: 2
                                                        }, 1024))
                                                      : _createCommentVNode$3("", true)
                                                  ]),
                                                  _: 2
                                                }, 1040, ["prepend-icon"])
                                              ]),
                                              default: _withCtx$3(() => [
                                                _createVNode$4(_component_VCard, { "max-width": "20rem" }, {
                                                  default: _withCtx$3(() => [
                                                    _createElementVNode$3("div", _hoisted_5$2, [
                                                      _createVNode$4(_component_VBtn, {
                                                        variant: "text",
                                                        size: "small",
                                                        color: "primary",
                                                        onClick: $event => (picked[d.key] = [...options.value[d.key]])
                                                      }, {
                                                        default: _withCtx$3(() => [...(_cache[9] || (_cache[9] = [
                                                          _createTextVNode$3("全选", -1)
                                                        ]))]),
                                                        _: 1
                                                      }, 8, ["onClick"]),
                                                      _createVNode$4(_component_VBtn, {
                                                        variant: "text",
                                                        size: "small",
                                                        color: "error",
                                                        onClick: $event => (picked[d.key] = [])
                                                      }, {
                                                        default: _withCtx$3(() => [...(_cache[10] || (_cache[10] = [
                                                          _createTextVNode$3("清除", -1)
                                                        ]))]),
                                                        _: 1
                                                      }, 8, ["onClick"])
                                                    ]),
                                                    _createVNode$4(_component_VCardText, { class: "mr-filter__options" }, {
                                                      default: _withCtx$3(() => [
                                                        _createVNode$4(_component_VChipGroup, {
                                                          modelValue: picked[d.key],
                                                          "onUpdate:modelValue": $event => ((picked[d.key]) = $event),
                                                          column: "",
                                                          multiple: ""
                                                        }, {
                                                          default: _withCtx$3(() => [
                                                            (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(options.value[d.key], (v) => {
                                                              return (_openBlock$4(), _createBlock$3(_component_VChip, {
                                                                key: v,
                                                                value: v,
                                                                filter: "",
                                                                variant: "elevated",
                                                                size: "small",
                                                                class: "mr-filter__option"
                                                              }, {
                                                                default: _withCtx$3(() => [
                                                                  _createTextVNode$3(_toDisplayString$3(v), 1)
                                                                ]),
                                                                _: 2
                                                              }, 1032, ["value"]))
                                                            }), 128))
                                                          ]),
                                                          _: 2
                                                        }, 1032, ["modelValue", "onUpdate:modelValue"])
                                                      ]),
                                                      _: 2
                                                    }, 1024)
                                                  ]),
                                                  _: 2
                                                }, 1024)
                                              ]),
                                              _: 2
                                            }, 1024))
                                          : _createCommentVNode$3("", true)
                                      ], 64))
                                    }), 64))
                                  ]),
                                  _createVNode$4(_component_VBtnToggle, {
                                    modelValue: viewType.value,
                                    "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((viewType).value = $event)),
                                    mandatory: "",
                                    density: "compact",
                                    variant: "text",
                                    class: "mr-filter__view"
                                  }, {
                                    default: _withCtx$3(() => [
                                      _createVNode$4(_component_VBtn, {
                                        value: "card",
                                        icon: "mdi-view-grid-outline",
                                        size: "small",
                                        "aria-label": "卡片视图"
                                      }),
                                      _createVNode$4(_component_VBtn, {
                                        value: "row",
                                        icon: "mdi-view-list-outline",
                                        size: "small",
                                        "aria-label": "列表视图"
                                      })
                                    ]),
                                    _: 1
                                  }, 8, ["modelValue"])
                                ]),
                                (pickedCount.value)
                                  ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_6$2, [
                                      (_openBlock$4(), _createElementBlock$4(_Fragment$3, null, _renderList$3(dimensions, (d) => {
                                        return (_openBlock$4(), _createElementBlock$4(_Fragment$3, {
                                          key: d.key
                                        }, [
                                          (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(picked[d.key], (v) => {
                                            return (_openBlock$4(), _createBlock$3(_component_VChip, {
                                              key: `${d.key}-${v}`,
                                              color: "primary",
                                              size: "small",
                                              variant: "elevated",
                                              closable: "",
                                              "prepend-icon": d.icon,
                                              "onClick:close": $event => (picked[d.key] = picked[d.key].filter(x => x !== v))
                                            }, {
                                              default: _withCtx$3(() => [
                                                _createElementVNode$3("strong", _hoisted_7$2, _toDisplayString$3(d.label) + ":", 1),
                                                _createTextVNode$3(_toDisplayString$3(v), 1)
                                              ]),
                                              _: 2
                                            }, 1032, ["prepend-icon", "onClick:close"]))
                                          }), 128))
                                        ], 64))
                                      }), 64)),
                                      _createVNode$4(_component_VSpacer),
                                      _createVNode$4(_component_VBtn, {
                                        variant: "text",
                                        color: "error",
                                        size: "small",
                                        "prepend-icon": "mdi-close-circle-outline",
                                        onClick: clearPicked
                                      }, {
                                        default: _withCtx$3(() => [...(_cache[12] || (_cache[12] = [
                                          _createTextVNode$3("清除筛选", -1)
                                        ]))]),
                                        _: 1
                                      })
                                    ]))
                                  : _createCommentVNode$3("", true)
                              ]),
                              _: 1
                            }),
                            _createElementVNode$3("div", _hoisted_8$2, " 方案“" + _toDisplayString$3(state.value.scheme_name) + "”：共搜到 " + _toDisplayString$3(state.value.total) + " 个，保留 " + _toDisplayString$3(state.value.kept) + " 个，规则排除 " + _toDisplayString$3(state.value.dropped_count) + " 个。 点资源下载，得分旁的数字是规则排名，悬停查看加减分原因。 ", 1),
                            (!visible.value.length)
                              ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_9$2, [
                                  _createVNode$4(_component_VIcon, {
                                    icon: pickedCount.value ? 'mdi-filter-off-outline' : 'mdi-database-search-outline',
                                    size: "40"
                                  }, null, 8, ["icon"]),
                                  _cache[14] || (_cache[14] = _createElementVNode$3("div", null, "没有符合条件的资源", -1)),
                                  (pickedCount.value)
                                    ? (_openBlock$4(), _createBlock$3(_component_VBtn, {
                                        key: 0,
                                        color: "primary",
                                        variant: "tonal",
                                        size: "small",
                                        onClick: clearPicked
                                      }, {
                                        default: _withCtx$3(() => [...(_cache[13] || (_cache[13] = [
                                          _createTextVNode$3("清除筛选", -1)
                                        ]))]),
                                        _: 1
                                      }))
                                    : _createCommentVNode$3("", true)
                                ]))
                              : (_openBlock$4(), _createElementBlock$4(_Fragment$3, { key: 1 }, [
                                  (viewType.value === 'card')
                                    ? (_openBlock$4(), _createElementBlock$4("div", _hoisted_10$2, [
                                        (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(rendered.value, (e) => {
                                          return (_openBlock$4(), _createBlock$3(TorrentEntry, {
                                            key: e.index,
                                            entry: e,
                                            layout: "card",
                                            icon: siteIcon(e.resource.site_id),
                                            disabled: busy.value,
                                            onPick: $event => (confirmEntry.value = e)
                                          }, null, 8, ["entry", "icon", "disabled", "onPick"]))
                                        }), 128))
                                      ]))
                                    : (_openBlock$4(), _createBlock$3(_component_VCard, {
                                        key: 1,
                                        class: "mr-rows",
                                        variant: "flat"
                                      }, {
                                        default: _withCtx$3(() => [
                                          (_openBlock$4(true), _createElementBlock$4(_Fragment$3, null, _renderList$3(rendered.value, (e) => {
                                            return (_openBlock$4(), _createBlock$3(TorrentEntry, {
                                              key: e.index,
                                              entry: e,
                                              layout: "row",
                                              icon: siteIcon(e.resource.site_id),
                                              disabled: busy.value,
                                              onPick: $event => (confirmEntry.value = e)
                                            }, null, 8, ["entry", "icon", "disabled", "onPick"]))
                                          }), 128))
                                        ]),
                                        _: 1
                                      })),
                                  (rendered.value.length < visible.value.length)
                                    ? (_openBlock$4(), _createElementBlock$4("div", {
                                        key: 2,
                                        ref_key: "sentinel",
                                        ref: sentinel,
                                        class: "mr-res__more"
                                      }, " 已显示 " + _toDisplayString$3(rendered.value.length) + " / " + _toDisplayString$3(visible.value.length) + " 个，继续往下滚动加载 ", 513))
                                    : _createCommentVNode$3("", true)
                                ], 64))
                          ], 64))
                ]),
                _: 1
              })
            ]),
            _: 1
          }))
        : _createCommentVNode$3("", true),
      _createVNode$4(_component_VDialog, {
        "model-value": !!confirmEntry.value,
        "max-width": "36rem",
        "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => (confirmEntry.value = null))
      }, {
        default: _withCtx$3(() => [
          (confirmEntry.value)
            ? (_openBlock$4(), _createBlock$3(_component_VCard, {
                key: 0,
                title: "下载这个资源？"
              }, {
                default: _withCtx$3(() => [
                  _createVNode$4(_component_VCardText, null, {
                    default: _withCtx$3(() => [
                      _createElementVNode$3("div", _hoisted_11$2, "【" + _toDisplayString$3(confirmEntry.value.resource.site) + "】" + _toDisplayString$3(confirmEntry.value.resource.title), 1),
                      _createElementVNode$3("div", _hoisted_12$2, _toDisplayString$3(_unref$3(sizeText)(confirmEntry.value.resource.size)) + "，做种 " + _toDisplayString$3(confirmEntry.value.resource.seeders) + "；将以求片人的名义下载，入库后按通知设置通知求片人。 ", 1)
                    ]),
                    _: 1
                  }),
                  _createVNode$4(_component_VCardActions, null, {
                    default: _withCtx$3(() => [
                      _createVNode$4(_component_VSpacer),
                      _createVNode$4(_component_VBtn, {
                        onClick: _cache[5] || (_cache[5] = $event => (confirmEntry.value = null))
                      }, {
                        default: _withCtx$3(() => [...(_cache[15] || (_cache[15] = [
                          _createTextVNode$3("取消", -1)
                        ]))]),
                        _: 1
                      }),
                      _createVNode$4(_component_VBtn, {
                        color: "primary",
                        variant: "flat",
                        onClick: download
                      }, {
                        default: _withCtx$3(() => [...(_cache[16] || (_cache[16] = [
                          _createTextVNode$3("下载", -1)
                        ]))]),
                        _: 1
                      })
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              }))
            : _createCommentVNode$3("", true)
        ]),
        _: 1
      }, 8, ["model-value"])
    ]),
    _: 1
  }, 8, ["modelValue", "fullscreen"]))
}
}

};
const ResourceDialog = /*#__PURE__*/_export_sfc(_sfc_main$4, [['__scopeId',"data-v-e497efbf"]]);

const {resolveComponent:_resolveComponent$2,openBlock:_openBlock$3,createBlock:_createBlock$2,createCommentVNode:_createCommentVNode$2,renderList:_renderList$2,Fragment:_Fragment$2,createElementBlock:_createElementBlock$3,toDisplayString:_toDisplayString$2,createElementVNode:_createElementVNode$2,createTextVNode:_createTextVNode$2,normalizeClass:_normalizeClass$1,mergeProps:_mergeProps,withCtx:_withCtx$2,createVNode:_createVNode$3,unref:_unref$2} = await importShared('vue');


const _hoisted_1$3 = { key: 1 };
const _hoisted_2$2 = { class: "mr-schemebar" };
const _hoisted_3$2 = {
  class: "mr-schemebar__list",
  role: "tablist",
  "aria-label": "规则方案"
};
const _hoisted_4$2 = ["aria-selected", "onClick"];
const _hoisted_5$1 = { class: "mr-rules" };
const _hoisted_6$1 = { class: "mr-rule" };
const _hoisted_7$1 = ["onClick"];
const _hoisted_8$1 = { class: "mr-rule__name" };
const _hoisted_9$1 = { class: "mr-rule__when" };
const _hoisted_10$1 = { key: 0 };
const _hoisted_11$1 = { key: 1 };
const _hoisted_12$1 = { class: "mr-rule__tools" };
const _hoisted_13$1 = {
  key: 0,
  class: "mr-rule__form"
};
const _hoisted_14$1 = { class: "mr-order" };
const _hoisted_15$1 = {
  key: 0,
  class: "mr-order__then"
};
const _hoisted_16$1 = {
  key: 0,
  class: "text-medium-emphasis text-body-2"
};
const _hoisted_17$1 = {
  key: 1,
  class: "d-flex ga-2 align-center"
};
const _hoisted_18$1 = { class: "text-caption text-medium-emphasis my-2" };
const _hoisted_19$1 = { class: "text-medium-emphasis" };
const _hoisted_20$1 = { key: 1 };
const _hoisted_21$1 = ["title"];
const _hoisted_22$1 = { class: "text-end" };
const _hoisted_23$1 = { class: "text-caption text-medium-emphasis" };
const _hoisted_24$1 = { class: "mr-savebar" };
const _hoisted_25$1 = {
  key: 0,
  class: "mr-savebar__hint"
};

const {computed: computed$2,onMounted: onMounted$1,ref: ref$2,watch: watch$2} = await importShared('vue');


const _sfc_main$3 = {
  __name: 'RuleEditor',
  props: {
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  requests: { type: Array, default: () => [] },
},
  emits: ['notify', 'saved'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const base = computed$2(() => pluginBase(props.pluginId));
const meta = ref$2(null);
const schemes = ref$2([]);
const savedJson = ref$2('');
const current = ref$2(0);
const saving = ref$2(false);
const importText = ref$2('');
const importOpen = ref$2(false);
const previewRid = ref$2(null);
const preview = ref$2(null);
const previewing = ref$2(false);
const editing = ref$2(null); // 正在编辑的规则 ID；其他规则以一句话显示

const scheme = computed$2(() => schemes.value[current.value]);
const dirty = computed$2(() => JSON.stringify(schemes.value) !== savedJson.value);
const fieldMap = computed$2(() => Object.fromEntries((meta.value?.fields || []).map(f => [f.key, f])));
const groupItems = computed$2(() => (meta.value?.rule_groups || []).map(g => ({ title: g.media_type ? `${g.name}（${g.media_type}）` : g.name, value: g.name })));
const previewItems = computed$2(() => props.requests.filter(r => r.search === 'done').map(r => ({ title: `#${r.id} ${r.label}`, value: r.id })));
const matchItems = [{ title: '全部满足', value: 'all' }, { title: '任一满足', value: 'any' }];
const typeItems = ['电影', '电视剧'];

/** 新规则的随机 ID。 */
const newId = () => Math.random().toString(16).slice(2, 10);

async function load() {
  try {
    const { data } = await call(props.api, 'get', `${base.value}/schemes`);
    meta.value = data;
    schemes.value = clone(data.schemes);
    savedJson.value = JSON.stringify(schemes.value);
    current.value = Math.min(current.value, schemes.value.length - 1);
  } catch (error) {
    emit('notify', error.message, 'error');
  }
}

// 保存全部方案；服务端校验不通过时提示具体哪条规则有误。
async function save() {
  saving.value = true;
  try {
    const { data, message } = await call(props.api, 'post', `${base.value}/schemes`, { schemes: schemes.value });
    schemes.value = clone(data);
    savedJson.value = JSON.stringify(schemes.value);
    emit('notify', message, 'success');
    emit('saved');
  } catch (error) {
    emit('notify', error.message, 'error');
  } finally {
    saving.value = false;
  }
}

async function addPreset(key) {
  try {
    const { data } = await call(props.api, 'get', `${base.value}/preset`, { key });
    schemes.value.push(data);
    current.value = schemes.value.length - 1;
  } catch (error) {
    emit('notify', error.message, 'error');
  }
}

function duplicate() {
  const copy = clone(scheme.value);
  copy.id = newId();
  copy.name = `${copy.name} 副本`;
  copy.rules.forEach(rule => (rule.id = newId()));
  schemes.value.splice(current.value + 1, 0, copy);
  current.value += 1;
}

function removeScheme() {
  if (schemes.value.length <= 1) return emit('notify', '至少保留一个方案', 'warning')
  schemes.value.splice(current.value, 1);
  current.value = Math.max(0, current.value - 1);
}

function move(list, index, step) {
  const target = index + step;
  if (target < 0 || target >= list.length) return
  const [item] = list.splice(index, 1);
  list.splice(target, 0, item);
}

function addRule() {
  const rule = { id: newId(), name: '新规则', enabled: true, match: 'all', action: 'score', score: 10, conditions: [{ field: 'title', op: 'contains', value: '' }] };
  scheme.value.rules.push(rule);
  editing.value = rule.id;
}

/** 一条条件读成一句话，例如“做种数 小于等于 0”。 */
function conditionText(condition) {
  const field = fieldMap.value[condition.field];
  if (!field) return ''
  const op = (meta.value?.ops?.[field.kind] || []).find(o => o.key === condition.op);
  if (field.kind === 'bool') return condition.op === 'is_true' ? field.label : `不是${field.label}`
  if (['empty', 'not_empty'].includes(condition.op)) return `${field.label}${op?.label || ''}`
  const label = (op?.label || '').replace(/（.*）/, '');
  return `${field.label} ${label} ${condition.value}`
}

/** 规则的动作标记：文字与颜色。 */
function actionBadge(rule) {
  if (rule.action === 'exclude') return { text: '排除', color: 'error' }
  if (rule.action === 'require') return { text: '不满足就排除', color: 'warning' }
  if (rule.action === 'top') return { text: '置顶', color: 'primary' }
  const score = Number(rule.score) || 0;
  return { text: `${score > 0 ? '+' : ''}${score} 分`, color: score >= 0 ? 'success' : 'error' }
}

const orderLabel = key => (meta.value?.order_keys || []).find(k => k.key === key)?.label || key;

function addCondition(rule) {
  rule.conditions.push({ field: 'title', op: 'contains', value: '' });
}

/** 条件可选的比较方式（随属性类型变化）。 */
function opsOf(field) {
  const kind = fieldMap.value[field]?.kind || 'text';
  return (meta.value?.ops?.[kind] || []).map(op => ({ title: op.label, value: op.key }))
}

// 换了属性后，比较方式不适用时改成该类型的第一个。
function fieldChanged(condition) {
  const ops = opsOf(condition.field);
  if (!ops.some(op => op.value === condition.op)) condition.op = ops[0]?.value;
  if (fieldMap.value[condition.field]?.kind === 'bool') condition.value = '';
}

/** 这个条件是否需要填写值。 */
const needsValue = condition => fieldMap.value[condition.field]?.kind !== 'bool' && !['empty', 'not_empty'].includes(condition.op);

function addOrder() {
  const used = scheme.value.order.map(o => o.key);
  const key = (meta.value?.order_keys || []).find(k => !used.includes(k.key))?.key;
  if (key) scheme.value.order.push({ key, desc: true });
}

// 用当前（未保存的）方案给某个请求已搜到的资源排一次序。
let previewSeq = 0;
async function runPreview() {
  if (!previewRid.value) return
  const seq = ++previewSeq;
  const forScheme = current.value;
  previewing.value = true;
  try {
    const { data, message } = await call(props.api, 'post', `${base.value}/preview`, { rid: previewRid.value, scheme: scheme.value });
    if (seq !== previewSeq || current.value !== forScheme) return  // 期间换了方案或又点了一次，丢掉旧结果
    preview.value = data;
    if (message) emit('notify', message, 'info');
  } catch (error) {
    emit('notify', error.message, 'error');
  } finally {
    previewing.value = false;
  }
}

// 导出当前方案为 JSON 文件，方便分享。
function exportScheme() {
  const blob = new Blob([JSON.stringify(scheme.value, null, 2)], { type: 'application/json' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = `求片审批方案-${scheme.value.name}.json`;
  link.click();
  URL.revokeObjectURL(link.href);
}

// 导入的方案补齐编辑器要用的字段（手写或只拷了一部分的 JSON 也能打开），ID 重新生成；取值是否有效由保存时服务端校验。
const asList = value => (Array.isArray(value) ? value : []);
function normalizeImported(item) {
  if (!item?.name || !Array.isArray(item.rules)) throw new Error('不是有效的方案 JSON')
  return {
    id: newId(),
    name: String(item.name),
    types: asList(item.types),
    categories: asList(item.categories),
    rule_groups: asList(item.rule_groups),
    rules: item.rules.map(rule => ({
      id: newId(),
      name: String(rule?.name || ''),
      enabled: rule?.enabled !== false,
      match: rule?.match === 'any' ? 'any' : 'all',
      action: rule?.action || 'score',
      score: Number(rule?.score) || 0,
      conditions: asList(rule?.conditions).map(c => ({ field: c?.field || 'title', op: c?.op || 'contains', value: String(c?.value ?? '') })),
    })),
    order: asList(item.order).filter(o => o?.key).map(o => ({ key: o.key, desc: o.desc !== false })),
  }
}

// 导入一个或多个方案（粘贴 JSON）。
function importSchemes() {
  try {
    const parsed = JSON.parse(importText.value);
    const list = (Array.isArray(parsed) ? parsed : [parsed]).map(normalizeImported);
    schemes.value.push(...list);
    current.value = schemes.value.length - 1;
    importOpen.value = false;
    importText.value = '';
    emit('notify', `已导入 ${list.length} 个方案，检查后点“保存”生效`, 'success');
  } catch (error) {
    emit('notify', error.message, 'error');
  }
}

watch$2(current, () => (preview.value = null));
onMounted$1(load);

return (_ctx, _cache) => {
  const _component_VSkeletonLoader = _resolveComponent$2("VSkeletonLoader");
  const _component_VBtn = _resolveComponent$2("VBtn");
  const _component_VListSubheader = _resolveComponent$2("VListSubheader");
  const _component_VListItem = _resolveComponent$2("VListItem");
  const _component_VList = _resolveComponent$2("VList");
  const _component_VMenu = _resolveComponent$2("VMenu");
  const _component_VDivider = _resolveComponent$2("VDivider");
  const _component_VIcon = _resolveComponent$2("VIcon");
  const _component_VTooltip = _resolveComponent$2("VTooltip");
  const _component_VTextField = _resolveComponent$2("VTextField");
  const _component_VCol = _resolveComponent$2("VCol");
  const _component_VSelect = _resolveComponent$2("VSelect");
  const _component_VCombobox = _resolveComponent$2("VCombobox");
  const _component_VRow = _resolveComponent$2("VRow");
  const _component_VSwitch = _resolveComponent$2("VSwitch");
  const _component_VChip = _resolveComponent$2("VChip");
  const _component_VExpansionPanelTitle = _resolveComponent$2("VExpansionPanelTitle");
  const _component_VTable = _resolveComponent$2("VTable");
  const _component_VExpansionPanelText = _resolveComponent$2("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent$2("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent$2("VExpansionPanels");
  const _component_VTextarea = _resolveComponent$2("VTextarea");
  const _component_VCardText = _resolveComponent$2("VCardText");
  const _component_VSpacer = _resolveComponent$2("VSpacer");
  const _component_VCardActions = _resolveComponent$2("VCardActions");
  const _component_VCard = _resolveComponent$2("VCard");
  const _component_VDialog = _resolveComponent$2("VDialog");

  return (_openBlock$3(), _createElementBlock$3(_Fragment$2, null, [
    (!meta.value)
      ? (_openBlock$3(), _createBlock$2(_component_VSkeletonLoader, {
          key: 0,
          type: "article"
        }))
      : (_openBlock$3(), _createElementBlock$3("div", _hoisted_1$3, [
          _createElementVNode$2("div", _hoisted_2$2, [
            _createElementVNode$2("div", _hoisted_3$2, [
              (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(schemes.value, (item, i) => {
                return (_openBlock$3(), _createElementBlock$3("button", {
                  key: item.id,
                  type: "button",
                  role: "tab",
                  "aria-selected": i === current.value,
                  class: _normalizeClass$1({ 'is-active': i === current.value }),
                  onClick: $event => (current.value = i)
                }, [
                  _createTextVNode$2(_toDisplayString$2(item.name) + " ", 1),
                  _createElementVNode$2("small", null, _toDisplayString$2(item.types?.length ? item.types.join('、') : '全部类型') + _toDisplayString$2(item.categories?.length ? `，${item.categories.join('、')}` : ''), 1)
                ], 10, _hoisted_4$2))
              }), 128))
            ]),
            _createVNode$3(_component_VMenu, null, {
              activator: _withCtx$2(({ props: menu }) => [
                _createVNode$3(_component_VBtn, _mergeProps(menu, {
                  variant: "text",
                  size: "small",
                  color: "primary",
                  "prepend-icon": "mdi-plus"
                }), {
                  default: _withCtx$2(() => [...(_cache[11] || (_cache[11] = [
                    _createTextVNode$2("新建", -1)
                  ]))]),
                  _: 1
                }, 16)
              ]),
              default: _withCtx$2(() => [
                _createVNode$3(_component_VList, { density: "compact" }, {
                  default: _withCtx$2(() => [
                    _createVNode$3(_component_VListSubheader, null, {
                      default: _withCtx$2(() => [...(_cache[12] || (_cache[12] = [
                        _createTextVNode$2("从预设新建", -1)
                      ]))]),
                      _: 1
                    }),
                    (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(meta.value.presets, (p) => {
                      return (_openBlock$3(), _createBlock$2(_component_VListItem, {
                        key: p.key,
                        title: p.label,
                        onClick: $event => (addPreset(p.key))
                      }, null, 8, ["title", "onClick"]))
                    }), 128))
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode$3(_component_VMenu, null, {
              activator: _withCtx$2(({ props: menu }) => [
                _createVNode$3(_component_VBtn, _mergeProps(menu, {
                  icon: "mdi-dots-horizontal",
                  variant: "text",
                  size: "small",
                  "aria-label": "更多操作"
                }), null, 16)
              ]),
              default: _withCtx$2(() => [
                _createVNode$3(_component_VList, { density: "compact" }, {
                  default: _withCtx$2(() => [
                    _createVNode$3(_component_VListItem, {
                      "prepend-icon": "mdi-content-copy",
                      title: "复制当前方案",
                      onClick: duplicate
                    }),
                    _createVNode$3(_component_VListItem, {
                      "prepend-icon": "mdi-arrow-left",
                      title: "往前移",
                      disabled: current.value === 0,
                      onClick: _cache[0] || (_cache[0] = $event => {move(schemes.value, current.value, -1); current.value = Math.max(0, current.value - 1);})
                    }, null, 8, ["disabled"]),
                    _createVNode$3(_component_VListItem, {
                      "prepend-icon": "mdi-arrow-right",
                      title: "往后移",
                      disabled: current.value === schemes.value.length - 1,
                      onClick: _cache[1] || (_cache[1] = $event => {move(schemes.value, current.value, 1); current.value = Math.min(schemes.value.length - 1, current.value + 1);})
                    }, null, 8, ["disabled"]),
                    _createVNode$3(_component_VListItem, {
                      "prepend-icon": "mdi-import",
                      title: "导入方案",
                      onClick: _cache[2] || (_cache[2] = $event => (importOpen.value = true))
                    }),
                    _createVNode$3(_component_VListItem, {
                      "prepend-icon": "mdi-export",
                      title: "导出当前方案",
                      onClick: exportScheme
                    }),
                    _createVNode$3(_component_VDivider),
                    _createVNode$3(_component_VListItem, {
                      "prepend-icon": "mdi-delete-outline",
                      title: "删除当前方案",
                      "base-color": "error",
                      onClick: removeScheme
                    })
                  ]),
                  _: 1
                })
              ]),
              _: 1
            }),
            _createVNode$3(_component_VTooltip, {
              location: "bottom",
              "max-width": "320"
            }, {
              activator: _withCtx$2(({ props: tip }) => [
                _createVNode$3(_component_VIcon, _mergeProps(tip, {
                  icon: "mdi-help-circle-outline",
                  size: "16",
                  class: "mr-schemebar__help"
                }), null, 16)
              ]),
              default: _withCtx$2(() => [
                _cache[13] || (_cache[13] = _createTextVNode$2(" 搜索资源时按影片自动选方案：类型和分类都对上的优先，其次只对上类型的，都没有时用排在最前的方案。 ", -1))
              ]),
              _: 1
            })
          ]),
          (scheme.value)
            ? (_openBlock$3(), _createElementBlock$3(_Fragment$2, { key: 0 }, [
                _createVNode$3(_component_VRow, {
                  dense: "",
                  class: "mb-5"
                }, {
                  default: _withCtx$2(() => [
                    _createVNode$3(_component_VCol, {
                      cols: "12",
                      sm: "6",
                      md: "3"
                    }, {
                      default: _withCtx$2(() => [
                        _createVNode$3(_component_VTextField, {
                          modelValue: scheme.value.name,
                          "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((scheme.value.name) = $event)),
                          label: "方案名称",
                          density: "compact",
                          "hide-details": ""
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode$3(_component_VCol, {
                      cols: "12",
                      sm: "6",
                      md: "3"
                    }, {
                      default: _withCtx$2(() => [
                        _createVNode$3(_component_VSelect, {
                          modelValue: scheme.value.types,
                          "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((scheme.value.types) = $event)),
                          items: typeItems,
                          label: "适用类型",
                          placeholder: "全部类型",
                          "persistent-placeholder": "",
                          multiple: "",
                          chips: "",
                          density: "compact",
                          "hide-details": ""
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode$3(_component_VCol, {
                      cols: "12",
                      sm: "6",
                      md: "3"
                    }, {
                      default: _withCtx$2(() => [
                        _createVNode$3(_component_VCombobox, {
                          modelValue: scheme.value.categories,
                          "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((scheme.value.categories) = $event)),
                          label: "适用分类",
                          placeholder: "全部分类，输入后回车",
                          "persistent-placeholder": "",
                          multiple: "",
                          chips: "",
                          "closable-chips": "",
                          density: "compact",
                          "hide-details": ""
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode$3(_component_VCol, {
                      cols: "12",
                      sm: "6",
                      md: "3"
                    }, {
                      default: _withCtx$2(() => [
                        _createVNode$3(_component_VSelect, {
                          modelValue: scheme.value.rule_groups,
                          "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((scheme.value.rule_groups) = $event)),
                          items: groupItems.value,
                          label: "叠加规则组",
                          placeholder: "不叠加",
                          "persistent-placeholder": "",
                          multiple: "",
                          chips: "",
                          density: "compact",
                          "hide-details": "",
                          title: "先按 MoviePilot 的优先级规则组过滤再排序"
                        }, null, 8, ["modelValue", "items"])
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }),
                _cache[22] || (_cache[22] = _createElementVNode$2("header", { class: "mr-section__head" }, [
                  _createElementVNode$2("div", null, [
                    _createElementVNode$2("h3", null, "规则"),
                    _createElementVNode$2("p", null, "从上到下依次判断。命中“排除”或不满足“必须满足”的资源会被去掉，“加减分”累计得分，“置顶”的排在最前。")
                  ])
                ], -1)),
                _createElementVNode$2("ol", _hoisted_5$1, [
                  (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(scheme.value.rules, (rule, ri) => {
                    return (_openBlock$3(), _createElementBlock$3("li", {
                      key: rule.id,
                      class: _normalizeClass$1({ 'is-off': !rule.enabled, 'is-editing': editing.value === rule.id })
                    }, [
                      _createElementVNode$2("div", _hoisted_6$1, [
                        _createVNode$3(_component_VSwitch, {
                          modelValue: rule.enabled,
                          "onUpdate:modelValue": $event => ((rule.enabled) = $event),
                          color: "primary",
                          inset: "",
                          "hide-details": "",
                          density: "compact",
                          class: "mr-rule__switch",
                          "aria-label": `启用规则 ${rule.name}`
                        }, null, 8, ["modelValue", "onUpdate:modelValue", "aria-label"]),
                        _createElementVNode$2("div", {
                          class: "mr-rule__text",
                          onClick: $event => (editing.value = editing.value === rule.id ? null : rule.id)
                        }, [
                          _createElementVNode$2("div", _hoisted_8$1, _toDisplayString$2(rule.name || '未命名规则'), 1),
                          _createElementVNode$2("div", _hoisted_9$1, [
                            (rule.conditions.length)
                              ? (_openBlock$3(true), _createElementBlock$3(_Fragment$2, { key: 0 }, _renderList$2(rule.conditions, (condition, ci) => {
                                  return (_openBlock$3(), _createElementBlock$3("span", { key: ci }, [
                                    ci
                                      ? (_openBlock$3(), _createElementBlock$3("em", _hoisted_10$1, _toDisplayString$2(rule.match === 'any' ? '或' : '且'), 1))
                                      : _createCommentVNode$2("", true),
                                    _createTextVNode$2(_toDisplayString$2(conditionText(condition)), 1)
                                  ]))
                                }), 128))
                              : (_openBlock$3(), _createElementBlock$3("span", _hoisted_11$1, "所有资源"))
                          ])
                        ], 8, _hoisted_7$1),
                        _createVNode$3(_component_VChip, {
                          color: actionBadge(rule).color,
                          size: "small",
                          label: "",
                          variant: "tonal",
                          class: "mr-rule__badge"
                        }, {
                          default: _withCtx$2(() => [
                            _createTextVNode$2(_toDisplayString$2(actionBadge(rule).text), 1)
                          ]),
                          _: 2
                        }, 1032, ["color"]),
                        _createElementVNode$2("div", _hoisted_12$1, [
                          _createVNode$3(_component_VBtn, {
                            icon: "mdi-pencil-outline",
                            size: "small",
                            variant: "text",
                            color: editing.value === rule.id ? 'primary' : undefined,
                            "aria-label": "编辑",
                            onClick: $event => (editing.value = editing.value === rule.id ? null : rule.id)
                          }, null, 8, ["color", "onClick"]),
                          _createVNode$3(_component_VBtn, {
                            icon: "mdi-chevron-up",
                            size: "small",
                            variant: "text",
                            "aria-label": "上移",
                            disabled: ri === 0,
                            onClick: $event => (move(scheme.value.rules, ri, -1))
                          }, null, 8, ["disabled", "onClick"]),
                          _createVNode$3(_component_VBtn, {
                            icon: "mdi-chevron-down",
                            size: "small",
                            variant: "text",
                            "aria-label": "下移",
                            disabled: ri === scheme.value.rules.length - 1,
                            onClick: $event => (move(scheme.value.rules, ri, 1))
                          }, null, 8, ["disabled", "onClick"]),
                          _createVNode$3(_component_VBtn, {
                            icon: "mdi-delete-outline",
                            size: "small",
                            variant: "text",
                            color: "error",
                            "aria-label": "删除",
                            onClick: $event => (scheme.value.rules.splice(ri, 1))
                          }, null, 8, ["onClick"])
                        ])
                      ]),
                      (editing.value === rule.id)
                        ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_13$1, [
                            _createVNode$3(_component_VRow, { dense: "" }, {
                              default: _withCtx$2(() => [
                                _createVNode$3(_component_VCol, {
                                  cols: "12",
                                  md: "4"
                                }, {
                                  default: _withCtx$2(() => [
                                    _createVNode$3(_component_VTextField, {
                                      modelValue: rule.name,
                                      "onUpdate:modelValue": $event => ((rule.name) = $event),
                                      label: "规则名称",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue", "onUpdate:modelValue"])
                                  ]),
                                  _: 2
                                }, 1024),
                                _createVNode$3(_component_VCol, {
                                  cols: "6",
                                  md: "3"
                                }, {
                                  default: _withCtx$2(() => [
                                    _createVNode$3(_component_VSelect, {
                                      modelValue: rule.action,
                                      "onUpdate:modelValue": $event => ((rule.action) = $event),
                                      items: meta.value.actions.map(a => ({ title: a.label, value: a.key })),
                                      label: "动作",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue", "onUpdate:modelValue", "items"])
                                  ]),
                                  _: 2
                                }, 1024),
                                (rule.action === 'score')
                                  ? (_openBlock$3(), _createBlock$2(_component_VCol, {
                                      key: 0,
                                      cols: "6",
                                      md: "2"
                                    }, {
                                      default: _withCtx$2(() => [
                                        _createVNode$3(_component_VTextField, {
                                          modelValue: rule.score,
                                          "onUpdate:modelValue": $event => ((rule.score) = $event),
                                          modelModifiers: { number: true },
                                          type: "number",
                                          label: "分数",
                                          density: "compact",
                                          "hide-details": ""
                                        }, null, 8, ["modelValue", "onUpdate:modelValue"])
                                      ]),
                                      _: 2
                                    }, 1024))
                                  : _createCommentVNode$2("", true),
                                _createVNode$3(_component_VCol, {
                                  cols: "6",
                                  md: "3"
                                }, {
                                  default: _withCtx$2(() => [
                                    _createVNode$3(_component_VSelect, {
                                      modelValue: rule.match,
                                      "onUpdate:modelValue": $event => ((rule.match) = $event),
                                      items: matchItems,
                                      label: "多个条件时",
                                      density: "compact",
                                      "hide-details": ""
                                    }, null, 8, ["modelValue", "onUpdate:modelValue"])
                                  ]),
                                  _: 2
                                }, 1024)
                              ]),
                              _: 2
                            }, 1024),
                            (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(rule.conditions, (condition, ci) => {
                              return (_openBlock$3(), _createBlock$2(_component_VRow, {
                                key: ci,
                                dense: "",
                                align: "center"
                              }, {
                                default: _withCtx$2(() => [
                                  _createVNode$3(_component_VCol, {
                                    cols: "12",
                                    sm: "4"
                                  }, {
                                    default: _withCtx$2(() => [
                                      _createVNode$3(_component_VSelect, {
                                        modelValue: condition.field,
                                        "onUpdate:modelValue": [$event => ((condition.field) = $event), $event => (fieldChanged(condition))],
                                        items: meta.value.fields.map(f => ({ title: f.label, value: f.key })),
                                        label: ci ? '' : '属性',
                                        density: "compact",
                                        "hide-details": ""
                                      }, null, 8, ["modelValue", "onUpdate:modelValue", "items", "label"])
                                    ]),
                                    _: 2
                                  }, 1024),
                                  _createVNode$3(_component_VCol, {
                                    cols: "12",
                                    sm: "3"
                                  }, {
                                    default: _withCtx$2(() => [
                                      _createVNode$3(_component_VSelect, {
                                        modelValue: condition.op,
                                        "onUpdate:modelValue": $event => ((condition.op) = $event),
                                        items: opsOf(condition.field),
                                        label: ci ? '' : '比较',
                                        density: "compact",
                                        "hide-details": ""
                                      }, null, 8, ["modelValue", "onUpdate:modelValue", "items", "label"])
                                    ]),
                                    _: 2
                                  }, 1024),
                                  _createVNode$3(_component_VCol, {
                                    cols: "10",
                                    sm: "4"
                                  }, {
                                    default: _withCtx$2(() => [
                                      (needsValue(condition))
                                        ? (_openBlock$3(), _createBlock$2(_component_VTextField, {
                                            key: 0,
                                            modelValue: condition.value,
                                            "onUpdate:modelValue": $event => ((condition.value) = $event),
                                            label: ci ? '' : '值',
                                            density: "compact",
                                            "hide-details": "",
                                            placeholder: condition.op?.includes('regex') ? '正则，不区分大小写' : condition.op === 'between' ? '如 2-10' : ''
                                          }, null, 8, ["modelValue", "onUpdate:modelValue", "label", "placeholder"]))
                                        : _createCommentVNode$2("", true)
                                    ]),
                                    _: 2
                                  }, 1024),
                                  _createVNode$3(_component_VCol, {
                                    cols: "2",
                                    sm: "1"
                                  }, {
                                    default: _withCtx$2(() => [
                                      _createVNode$3(_component_VBtn, {
                                        icon: "mdi-close",
                                        size: "small",
                                        variant: "text",
                                        "aria-label": "删除条件",
                                        onClick: $event => (rule.conditions.splice(ci, 1))
                                      }, null, 8, ["onClick"])
                                    ]),
                                    _: 2
                                  }, 1024)
                                ]),
                                _: 2
                              }, 1024))
                            }), 128)),
                            _createVNode$3(_component_VBtn, {
                              size: "small",
                              variant: "text",
                              "prepend-icon": "mdi-plus",
                              class: "mt-1",
                              onClick: $event => (addCondition(rule))
                            }, {
                              default: _withCtx$2(() => [...(_cache[14] || (_cache[14] = [
                                _createTextVNode$2("添加条件", -1)
                              ]))]),
                              _: 1
                            }, 8, ["onClick"])
                          ]))
                        : _createCommentVNode$2("", true)
                    ], 2))
                  }), 128))
                ]),
                _createVNode$3(_component_VBtn, {
                  variant: "text",
                  color: "primary",
                  size: "small",
                  "prepend-icon": "mdi-plus",
                  class: "mb-6",
                  onClick: addRule
                }, {
                  default: _withCtx$2(() => [...(_cache[15] || (_cache[15] = [
                    _createTextVNode$2("添加规则", -1)
                  ]))]),
                  _: 1
                }),
                _cache[23] || (_cache[23] = _createElementVNode$2("header", { class: "mr-section__head" }, [
                  _createElementVNode$2("div", null, [
                    _createElementVNode$2("h3", null, "排序"),
                    _createElementVNode$2("p", null, "置顶的先排，其余按这条链依次比较，前一项相同才看下一项。")
                  ])
                ], -1)),
                _createElementVNode$2("div", _hoisted_14$1, [
                  (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(scheme.value.order, (item, oi) => {
                    return (_openBlock$3(), _createElementBlock$3("div", {
                      key: oi,
                      class: "mr-order__item"
                    }, [
                      oi
                        ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_15$1, "然后"))
                        : _createCommentVNode$2("", true),
                      _createVNode$3(_component_VSelect, {
                        modelValue: item.key,
                        "onUpdate:modelValue": $event => ((item.key) = $event),
                        items: meta.value.order_keys.filter(k => k.key === item.key || !scheme.value.order.some(o => o.key === k.key)).map(k => ({ title: k.label, value: k.key })),
                        density: "compact",
                        "hide-details": "",
                        variant: "plain",
                        class: "mr-order__key"
                      }, null, 8, ["modelValue", "onUpdate:modelValue", "items"]),
                      _createVNode$3(_component_VBtn, {
                        size: "small",
                        variant: "tonal",
                        "prepend-icon": item.desc ? 'mdi-sort-descending' : 'mdi-sort-ascending',
                        onClick: $event => (item.desc = !item.desc)
                      }, {
                        default: _withCtx$2(() => [
                          _createTextVNode$2(_toDisplayString$2(item.desc ? '高到低' : '低到高'), 1)
                        ]),
                        _: 2
                      }, 1032, ["prepend-icon", "onClick"]),
                      _createVNode$3(_component_VBtn, {
                        icon: "mdi-close",
                        size: "x-small",
                        variant: "text",
                        "aria-label": `移除排序项 ${orderLabel(item.key)}`,
                        onClick: $event => (scheme.value.order.splice(oi, 1))
                      }, null, 8, ["aria-label", "onClick"])
                    ]))
                  }), 128)),
                  _createVNode$3(_component_VBtn, {
                    size: "small",
                    variant: "text",
                    "prepend-icon": "mdi-plus",
                    onClick: addOrder
                  }, {
                    default: _withCtx$2(() => [...(_cache[16] || (_cache[16] = [
                      _createTextVNode$2("添加排序项", -1)
                    ]))]),
                    _: 1
                  })
                ]),
                _createVNode$3(_component_VExpansionPanels, {
                  variant: "accordion",
                  class: "mb-4"
                }, {
                  default: _withCtx$2(() => [
                    _createVNode$3(_component_VExpansionPanel, {
                      elevation: "0",
                      class: "mr-preview"
                    }, {
                      default: _withCtx$2(() => [
                        _createVNode$3(_component_VExpansionPanelTitle, null, {
                          default: _withCtx$2(() => [
                            _createVNode$3(_component_VIcon, {
                              icon: "mdi-eye-outline",
                              size: "18",
                              class: "me-2"
                            }),
                            _cache[17] || (_cache[17] = _createTextVNode$2("预览效果 ", -1)),
                            _cache[18] || (_cache[18] = _createElementVNode$2("span", { class: "text-caption text-medium-emphasis ms-3" }, "用某个请求已搜到的资源试算当前方案，不需要先保存", -1))
                          ]),
                          _: 1
                        }),
                        _createVNode$3(_component_VExpansionPanelText, null, {
                          default: _withCtx$2(() => [
                            (!previewItems.value.length)
                              ? (_openBlock$3(), _createElementBlock$3("div", _hoisted_16$1, "先在某个请求里搜索一次资源，就能用它的结果预览。"))
                              : (_openBlock$3(), _createElementBlock$3("div", _hoisted_17$1, [
                                  _createVNode$3(_component_VSelect, {
                                    modelValue: previewRid.value,
                                    "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((previewRid).value = $event)),
                                    items: previewItems.value,
                                    label: "用哪个请求的搜索结果",
                                    density: "compact",
                                    "hide-details": "",
                                    style: {"max-width":"28rem"}
                                  }, null, 8, ["modelValue", "items"]),
                                  _createVNode$3(_component_VBtn, {
                                    color: "primary",
                                    variant: "tonal",
                                    loading: previewing.value,
                                    disabled: !previewRid.value,
                                    onClick: runPreview
                                  }, {
                                    default: _withCtx$2(() => [...(_cache[19] || (_cache[19] = [
                                      _createTextVNode$2("预览", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["loading", "disabled"])
                                ])),
                            (preview.value)
                              ? (_openBlock$3(), _createElementBlock$3(_Fragment$2, { key: 2 }, [
                                  _createElementVNode$2("div", _hoisted_18$1, "共 " + _toDisplayString$2(preview.value.total) + " 个，保留 " + _toDisplayString$2(preview.value.kept) + " 个，排除 " + _toDisplayString$2(preview.value.dropped) + " 个；下面是排在最前的 " + _toDisplayString$2(preview.value.entries.length) + " 个。", 1),
                                  _createVNode$3(_component_VTable, { density: "compact" }, {
                                    default: _withCtx$2(() => [
                                      _createElementVNode$2("tbody", null, [
                                        (_openBlock$3(true), _createElementBlock$3(_Fragment$2, null, _renderList$2(preview.value.entries, (entry, i) => {
                                          return (_openBlock$3(), _createElementBlock$3("tr", {
                                            key: entry.index
                                          }, [
                                            _createElementVNode$2("td", _hoisted_19$1, [
                                              (entry.top)
                                                ? (_openBlock$3(), _createBlock$2(_component_VIcon, {
                                                    key: 0,
                                                    icon: "mdi-pin",
                                                    size: "small",
                                                    color: "warning"
                                                  }))
                                                : (_openBlock$3(), _createElementBlock$3("span", _hoisted_20$1, _toDisplayString$2(i + 1), 1))
                                            ]),
                                            _createElementVNode$2("td", null, _toDisplayString$2(entry.resource.site), 1),
                                            _createElementVNode$2("td", {
                                              class: "text-truncate",
                                              style: {"max-width":"30rem"},
                                              title: entry.resource.title
                                            }, _toDisplayString$2(entry.resource.title), 9, _hoisted_21$1),
                                            _createElementVNode$2("td", null, _toDisplayString$2(_unref$2(sizeText)(entry.resource.size)), 1),
                                            _createElementVNode$2("td", _hoisted_22$1, _toDisplayString$2(entry.score > 0 ? '+' : '') + _toDisplayString$2(entry.score), 1),
                                            _createElementVNode$2("td", _hoisted_23$1, _toDisplayString$2(entry.reasons.map(r => `${r.rule} ${r.effect}`).join('；')), 1)
                                          ]))
                                        }), 128))
                                      ])
                                    ]),
                                    _: 1
                                  })
                                ], 64))
                              : _createCommentVNode$2("", true)
                          ]),
                          _: 1
                        })
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }),
                _createElementVNode$2("div", _hoisted_24$1, [
                  (dirty.value)
                    ? (_openBlock$3(), _createElementBlock$3("span", _hoisted_25$1, "有未保存的修改"))
                    : _createCommentVNode$2("", true),
                  (dirty.value)
                    ? (_openBlock$3(), _createBlock$2(_component_VBtn, {
                        key: 1,
                        variant: "text",
                        onClick: load
                      }, {
                        default: _withCtx$2(() => [...(_cache[20] || (_cache[20] = [
                          _createTextVNode$2("放弃", -1)
                        ]))]),
                        _: 1
                      }))
                    : _createCommentVNode$2("", true),
                  _createVNode$3(_component_VBtn, {
                    color: "primary",
                    loading: saving.value,
                    disabled: !dirty.value,
                    "prepend-icon": "mdi-content-save",
                    onClick: save
                  }, {
                    default: _withCtx$2(() => [...(_cache[21] || (_cache[21] = [
                      _createTextVNode$2("保存方案", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading", "disabled"])
                ])
              ], 64))
            : _createCommentVNode$2("", true)
        ])),
    _createVNode$3(_component_VDialog, {
      modelValue: importOpen.value,
      "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((importOpen).value = $event)),
      "max-width": "40rem"
    }, {
      default: _withCtx$2(() => [
        _createVNode$3(_component_VCard, { title: "导入方案" }, {
          default: _withCtx$2(() => [
            _createVNode$3(_component_VCardText, null, {
              default: _withCtx$2(() => [
                _createVNode$3(_component_VTextarea, {
                  modelValue: importText.value,
                  "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((importText).value = $event)),
                  label: "粘贴导出的方案 JSON（单个方案或方案数组）",
                  rows: "10"
                }, null, 8, ["modelValue"])
              ]),
              _: 1
            }),
            _createVNode$3(_component_VCardActions, null, {
              default: _withCtx$2(() => [
                _createVNode$3(_component_VSpacer),
                _createVNode$3(_component_VBtn, {
                  onClick: _cache[9] || (_cache[9] = $event => (importOpen.value = false))
                }, {
                  default: _withCtx$2(() => [...(_cache[24] || (_cache[24] = [
                    _createTextVNode$2("取消", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode$3(_component_VBtn, {
                  color: "primary",
                  variant: "flat",
                  onClick: importSchemes
                }, {
                  default: _withCtx$2(() => [...(_cache[25] || (_cache[25] = [
                    _createTextVNode$2("导入", -1)
                  ]))]),
                  _: 1
                })
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }, 8, ["modelValue"])
  ], 64))
}
}

};
const RuleEditor = /*#__PURE__*/_export_sfc(_sfc_main$3, [['__scopeId',"data-v-f1b3cc21"]]);

const {useModel:_useModel,mergeModels:_mergeModels} = await importShared('vue');

const {unref:_unref$1,openBlock:_openBlock$2,createElementBlock:_createElementBlock$2,createCommentVNode:_createCommentVNode$1,toDisplayString:_toDisplayString$1,createTextVNode:_createTextVNode$1,resolveComponent:_resolveComponent$1,withCtx:_withCtx$1,createVNode:_createVNode$2,createElementVNode:_createElementVNode$1,renderList:_renderList$1,Fragment:_Fragment$1,createBlock:_createBlock$1} = await importShared('vue');


const _hoisted_1$2 = ["src"];
const _hoisted_2$1 = {
  key: 0,
  class: "mb-4"
};
const _hoisted_3$1 = {
  key: 0,
  class: "text-caption ms-1"
};
const _hoisted_4$1 = { class: "d-flex ga-2" };

const {computed: computed$1,ref: ref$1,watch: watch$1} = await importShared('vue');


const _sfc_main$2 = {
  __name: 'SubscribeDialog',
  props: /*@__PURE__*/_mergeModels({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  request: { type: Object, default: null },
  ruleGroups: { type: Array, default: () => [] },
  hostSdk: { type: Object, default: null },
}, {
    "modelValue": { type: Boolean, default: false },
    "modelModifiers": {},
  }),
  emits: /*@__PURE__*/_mergeModels(['notify', 'changed'], ["update:modelValue"]),
  setup(__props, { emit: __emit }) {

const props = __props;
const open = _useModel(__props, "modelValue");
const emit = __emit;
const host = useHost(props);

const base = computed$1(() => pluginBase(props.pluginId));
const form = ref$1({});
const seasons = ref$1([]);
const sites = ref$1([]);
const downloaders = ref$1([]);
const paths = ref$1([]);
const saving = ref$1(false);

const wholeShow = computed$1(() => !!props.request?.whole_series);
const groupItems = computed$1(() =>
  props.ruleGroups
    .filter(g => !g.media_type || g.media_type === props.request?.media?.type)
    .map(g => ({ title: g.category ? `${g.name}（${g.category}）` : g.name, value: g.name })),
);

// 读取 MoviePilot 的站点、下载器与保存目录，作为订阅参数的选项；这些很少变，页面打开期间只读一次。
let optionsLoaded = false;
async function loadOptions() {
  if (optionsLoaded) return
  optionsLoaded = true;
  const fetch = async url => {
    try {
      const result = await props.api.get(url);
      return Array.isArray(result) ? result : result?.data || []
    } catch {
      return []
    }
  };
  const [siteList, clients, dirs] = await Promise.all([fetch('site/'), fetch('download/clients'), host.downloadPaths(props.api).catch(() => [])]);
  sites.value = siteList.filter(s => s.is_active !== false).map(s => ({ title: s.name, value: s.id }));
  downloaders.value = [{ title: '默认', value: '' }, ...clients.map(c => ({ title: c.name, value: c.name }))];
  paths.value = [...new Set(dirs)].map(path => ({ title: path, value: path }));
}

async function submit() {
  saving.value = true;
  try {
    const { enable, ...params } = form.value;
    const { message } = await call(props.api, 'post', `${base.value}/subscribe`, { rid: props.request.id, seasons: seasons.value, params, enable });
    emit('notify', message || '正在建订阅', 'success');
    emit('changed');
    open.value = false;
  } catch (error) {
    emit('notify', error.message, 'error');
  } finally {
    saving.value = false;
  }
}

watch$1(open, value => {
  if (!value || !props.request) return
  form.value = {
    quality: '', resolution: '', effect: '', include: '', exclude: '', sites: [], filter_groups: [],
    downloader: '', save_path: '', best_version: false, enable: true,
  };
  // 整部剧默认选最新的一个缺失季（没有缺失信息时选最新一季）
  const candidates = props.request.missing_seasons?.length ? props.request.missing_seasons : props.request.seasons;
  seasons.value = wholeShow.value ? candidates.slice(-1) : [];
  loadOptions();
});

return (_ctx, _cache) => {
  const _component_VCardTitle = _resolveComponent$1("VCardTitle");
  const _component_VCardSubtitle = _resolveComponent$1("VCardSubtitle");
  const _component_VBtn = _resolveComponent$1("VBtn");
  const _component_VCardItem = _resolveComponent$1("VCardItem");
  const _component_VDivider = _resolveComponent$1("VDivider");
  const _component_VChip = _resolveComponent$1("VChip");
  const _component_VChipGroup = _resolveComponent$1("VChipGroup");
  const _component_VSelect = _resolveComponent$1("VSelect");
  const _component_VCol = _resolveComponent$1("VCol");
  const _component_VAutocomplete = _resolveComponent$1("VAutocomplete");
  const _component_VTextField = _resolveComponent$1("VTextField");
  const _component_VCombobox = _resolveComponent$1("VCombobox");
  const _component_VSwitch = _resolveComponent$1("VSwitch");
  const _component_VRow = _resolveComponent$1("VRow");
  const _component_VCardText = _resolveComponent$1("VCardText");
  const _component_VSpacer = _resolveComponent$1("VSpacer");
  const _component_VCardActions = _resolveComponent$1("VCardActions");
  const _component_VCard = _resolveComponent$1("VCard");
  const _component_VDialog = _resolveComponent$1("VDialog");

  return (_openBlock$2(), _createBlock$1(_component_VDialog, {
    modelValue: open.value,
    "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((open).value = $event)),
    "max-width": "56rem",
    scrollable: ""
  }, {
    default: _withCtx$1(() => [
      (__props.request)
        ? (_openBlock$2(), _createBlock$1(_component_VCard, { key: 0 }, {
            default: _withCtx$1(() => [
              _createVNode$2(_component_VCardItem, null, {
                prepend: _withCtx$1(() => [
                  (__props.request.media.poster)
                    ? (_openBlock$2(), _createElementBlock$2("img", {
                        key: 0,
                        src: _unref$1(posterUrl)(__props.request.media.poster),
                        alt: "",
                        class: "mr-dialog-poster"
                      }, null, 8, _hoisted_1$2))
                    : _createCommentVNode$1("", true)
                ]),
                append: _withCtx$1(() => [
                  _createVNode$2(_component_VBtn, {
                    icon: "mdi-close",
                    variant: "text",
                    "aria-label": "关闭",
                    onClick: _cache[0] || (_cache[0] = $event => (open.value = false))
                  })
                ]),
                default: _withCtx$1(() => [
                  _createVNode$2(_component_VCardTitle, null, {
                    default: _withCtx$1(() => [
                      _createTextVNode$1("建订阅：" + _toDisplayString$1(__props.request.label), 1)
                    ]),
                    _: 1
                  }),
                  _createVNode$2(_component_VCardSubtitle, null, {
                    default: _withCtx$1(() => [
                      _createTextVNode$1("以求片人“" + _toDisplayString$1(__props.request.requesters[0]?.name) + "”的名义订阅；参数与 MoviePilot 订阅编辑页一致，留空使用 MoviePilot 的默认订阅设置。", 1)
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              }),
              _createVNode$2(_component_VDivider),
              _createVNode$2(_component_VCardText, null, {
                default: _withCtx$1(() => [
                  (wholeShow.value)
                    ? (_openBlock$2(), _createElementBlock$2("div", _hoisted_2$1, [
                        _cache[21] || (_cache[21] = _createElementVNode$1("div", { class: "text-subtitle-2 mb-1" }, "要订阅的季（每季建一个订阅）", -1)),
                        _createVNode$2(_component_VChipGroup, {
                          modelValue: seasons.value,
                          "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((seasons).value = $event)),
                          multiple: "",
                          column: "",
                          "selected-class": "text-primary"
                        }, {
                          default: _withCtx$1(() => [
                            (_openBlock$2(true), _createElementBlock$2(_Fragment$1, null, _renderList$1(__props.request.seasons, (s) => {
                              return (_openBlock$2(), _createBlock$1(_component_VChip, {
                                key: s,
                                value: s,
                                filter: "",
                                variant: "outlined"
                              }, {
                                default: _withCtx$1(() => [
                                  _createTextVNode$1(" 第" + _toDisplayString$1(s) + "季", 1),
                                  (__props.request.missing_seasons.includes(s))
                                    ? (_openBlock$2(), _createElementBlock$2("span", _hoisted_3$1, "（缺）"))
                                    : _createCommentVNode$1("", true)
                                ]),
                                _: 2
                              }, 1032, ["value"]))
                            }), 128))
                          ]),
                          _: 1
                        }, 8, ["modelValue"]),
                        _createElementVNode$1("div", _hoisted_4$1, [
                          _createVNode$2(_component_VBtn, {
                            size: "small",
                            variant: "text",
                            onClick: _cache[2] || (_cache[2] = $event => (seasons.value = [...__props.request.seasons]))
                          }, {
                            default: _withCtx$1(() => [...(_cache[18] || (_cache[18] = [
                              _createTextVNode$1("全选", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode$2(_component_VBtn, {
                            size: "small",
                            variant: "text",
                            onClick: _cache[3] || (_cache[3] = $event => (seasons.value = [...__props.request.missing_seasons]))
                          }, {
                            default: _withCtx$1(() => [...(_cache[19] || (_cache[19] = [
                              _createTextVNode$1("只选缺的", -1)
                            ]))]),
                            _: 1
                          }),
                          _createVNode$2(_component_VBtn, {
                            size: "small",
                            variant: "text",
                            onClick: _cache[4] || (_cache[4] = $event => (seasons.value = __props.request.seasons.slice(-1)))
                          }, {
                            default: _withCtx$1(() => [...(_cache[20] || (_cache[20] = [
                              _createTextVNode$1("只选最新", -1)
                            ]))]),
                            _: 1
                          })
                        ])
                      ]))
                    : _createCommentVNode$1("", true),
                  _createVNode$2(_component_VRow, { dense: "" }, {
                    default: _withCtx$1(() => [
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "4"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSelect, {
                            density: "compact",
                            modelValue: form.value.quality,
                            "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((form.value.quality) = $event)),
                            items: _unref$1(qualityOptions),
                            label: "质量"
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "4"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSelect, {
                            density: "compact",
                            modelValue: form.value.resolution,
                            "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((form.value.resolution) = $event)),
                            items: _unref$1(resolutionOptions),
                            label: "分辨率"
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "4"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSelect, {
                            density: "compact",
                            modelValue: form.value.effect,
                            "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((form.value.effect) = $event)),
                            items: _unref$1(effectOptions),
                            label: "特效"
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, { cols: "12" }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VAutocomplete, {
                            density: "compact",
                            modelValue: form.value.sites,
                            "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((form.value.sites) = $event)),
                            items: sites.value,
                            label: "订阅站点",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            hint: "不选则使用全部订阅站点",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VTextField, {
                            density: "compact",
                            modelValue: form.value.include,
                            "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((form.value.include) = $event)),
                            label: "包含（正则）",
                            hint: "标题须匹配的关键词或正则",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VTextField, {
                            density: "compact",
                            modelValue: form.value.exclude,
                            "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((form.value.exclude) = $event)),
                            label: "排除（正则）",
                            hint: "标题匹配就跳过",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, { cols: "12" }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSelect, {
                            density: "compact",
                            modelValue: form.value.filter_groups,
                            "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((form.value.filter_groups) = $event)),
                            items: groupItems.value,
                            label: "优先级规则组",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            hint: "不选则使用 MoviePilot 的默认规则组",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSelect, {
                            density: "compact",
                            modelValue: form.value.downloader,
                            "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((form.value.downloader) = $event)),
                            items: downloaders.value,
                            label: "下载器"
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VCombobox, {
                            density: "compact",
                            modelValue: form.value.save_path,
                            "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((form.value.save_path) = $event)),
                            items: paths.value,
                            label: "保存目录",
                            hint: "留空自动选择",
                            "persistent-hint": "",
                            "return-object": false
                          }, null, 8, ["modelValue", "items"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSwitch, {
                            modelValue: form.value.best_version,
                            "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((form.value.best_version) = $event)),
                            label: "洗版",
                            color: "primary",
                            inset: "",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode$2(_component_VCol, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx$1(() => [
                          _createVNode$2(_component_VSwitch, {
                            modelValue: form.value.enable,
                            "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((form.value.enable) = $event)),
                            label: form.value.enable ? '建好后立即启用' : '建成暂停状态，稍后在订阅页启用',
                            color: "primary",
                            inset: "",
                            "hide-details": ""
                          }, null, 8, ["modelValue", "label"])
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  })
                ]),
                _: 1
              }),
              _createVNode$2(_component_VDivider),
              _createVNode$2(_component_VCardActions, null, {
                default: _withCtx$1(() => [
                  _createVNode$2(_component_VSpacer),
                  _createVNode$2(_component_VBtn, {
                    onClick: _cache[16] || (_cache[16] = $event => (open.value = false))
                  }, {
                    default: _withCtx$1(() => [...(_cache[22] || (_cache[22] = [
                      _createTextVNode$1("取消", -1)
                    ]))]),
                    _: 1
                  }),
                  _createVNode$2(_component_VBtn, {
                    color: "primary",
                    variant: "flat",
                    loading: saving.value,
                    disabled: wholeShow.value && !seasons.value.length,
                    onClick: submit
                  }, {
                    default: _withCtx$1(() => [...(_cache[23] || (_cache[23] = [
                      _createTextVNode$1(" 建订阅 ", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading", "disabled"])
                ]),
                _: 1
              })
            ]),
            _: 1
          }))
        : _createCommentVNode$1("", true)
    ]),
    _: 1
  }, 8, ["modelValue"]))
}
}

};
const SubscribeDialog = /*#__PURE__*/_export_sfc(_sfc_main$2, [['__scopeId',"data-v-3ad48ee1"]]);

const {resolveComponent:_resolveComponent,openBlock:_openBlock$1,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createVNode:_createVNode$1,createElementVNode:_createElementVNode,renderList:_renderList,Fragment:_Fragment,createElementBlock:_createElementBlock$1,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,unref:_unref,normalizeClass:_normalizeClass,normalizeStyle:_normalizeStyle,withKeys:_withKeys} = await importShared('vue');


const _hoisted_1$1 = {
  key: 1,
  class: "mr-bench"
};
const _hoisted_2 = { class: "mr-bench__head" };
const _hoisted_3 = { class: "mr-bench__title" };
const _hoisted_4 = { class: "mr-toolbar" };
const _hoisted_5 = { class: "mr-toolbar__count" };
const _hoisted_6 = {
  key: 0,
  class: "mr-blank"
};
const _hoisted_7 = { key: 0 };
const _hoisted_8 = { key: 1 };
const _hoisted_9 = {
  key: 1,
  class: "mr-table mr-panel"
};
const _hoisted_10 = { class: "mr-list" };
const _hoisted_11 = { class: "mr-row__poster" };
const _hoisted_12 = ["src", "alt"];
const _hoisted_13 = { class: "mr-row__main" };
const _hoisted_14 = { class: "mr-row__title" };
const _hoisted_15 = { class: "mr-row__id" };
const _hoisted_16 = { class: "mr-row__meta" };
const _hoisted_17 = { class: "mr-tag" };
const _hoisted_18 = {
  key: 0,
  class: "mr-tag"
};
const _hoisted_19 = { class: "mr-people" };
const _hoisted_20 = ["title"];
const _hoisted_21 = { class: "mr-row__progress" };
const _hoisted_22 = { class: "mr-progress__label" };
const _hoisted_23 = ["aria-label"];
const _hoisted_24 = ["title"];
const _hoisted_25 = {
  key: 1,
  class: "mr-progress__label mr-progress__label--closed"
};
const _hoisted_26 = { class: "mr-row__info" };
const _hoisted_27 = ["title"];
const _hoisted_28 = { key: 1 };
const _hoisted_29 = { key: 2 };
const _hoisted_30 = { key: 3 };
const _hoisted_31 = { key: 4 };
const _hoisted_32 = {
  key: 5,
  class: "mr-row__none"
};
const _hoisted_33 = { class: "mr-row__actions" };
const _hoisted_34 = { class: "mr-settings" };
const _hoisted_35 = {
  class: "mr-settings__nav mr-panel",
  "aria-label": "设置分类"
};
const _hoisted_36 = ["onClick"];
const _hoisted_37 = { class: "mr-settings__body mr-panel" };
const _hoisted_38 = { class: "mr-section__head" };
const _hoisted_39 = {
  key: 0,
  class: "mr-accounts"
};
const _hoisted_40 = { class: "mr-accounts__main" };
const _hoisted_41 = { key: 0 };
const _hoisted_42 = {
  key: 1,
  class: "mr-section__empty"
};
const _hoisted_43 = { class: "mr-section__head" };
const _hoisted_44 = { class: "mr-count" };
const _hoisted_45 = {
  key: 0,
  class: "mr-section__empty"
};
const _hoisted_46 = {
  key: 1,
  class: "mr-people-list"
};
const _hoisted_47 = { class: "mr-people-list__main" };
const _hoisted_48 = { class: "mr-people-list__name" };
const _hoisted_49 = { class: "mr-row__id" };
const _hoisted_50 = { class: "mr-people-list__meta" };
const _hoisted_51 = { class: "mr-people-list__actions" };
const _hoisted_52 = {
  key: 1,
  class: "text-medium-emphasis"
};
const _hoisted_53 = { class: "mr-bind" };
const _hoisted_54 = { class: "text-caption text-medium-emphasis mt-2" };

const {computed,nextTick,onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');


const _sfc_main$1 = {
  __name: 'Workbench',
  props: {
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
},
  setup(__props) {

const props = __props;
const host = useHost(props);

const base = computed(() => pluginBase(props.pluginId));
// 从状态面板或链接跳进来时带的 stage、rid
const query = new URLSearchParams((window.location.hash.split('?')[1] || ''));
const tab = ref(query.get('stage') || query.get('rid') ? 'requests' : 'overview');
const tabs = [
  { value: 'overview', label: '概览', icon: 'mdi-view-dashboard-outline' },
  { value: 'requests', label: '请求', icon: 'mdi-movie-search-outline' },
  { value: 'settings', label: '设置', icon: 'mdi-cog-outline' },
];
const stage = ref(query.get('stage') || '');
const focusId = ref(Number(query.get('rid')) || null);
const keyword = ref('');
const overview = ref(null);
const loadError = ref('');
const loading = ref(false);
const refreshKey = ref(0);
const ruleGroups = ref([]);
const notify = host.notify;

const resourceOpen = ref(false);
const subscribeOpen = ref(false);
const target = ref(null);
const personEdit = ref(null);
// 确认对话框（拒绝、结束跟踪、允许、改名、解除绑定、移除共用）：{title, text, field, hint, value, ok, color, run(value)}
const ask = ref(null);
const bindOpen = ref(false);
let bindTimer = null;
const settingsView = ref('general');
const settingsNav = [
  { key: 'general', label: '常规', icon: 'mdi-tune-variant' },
  { key: 'owner', label: '管理员', icon: 'mdi-shield-account-outline' },
  { key: 'requesters', label: '求片人', icon: 'mdi-account-multiple-outline' },
  { key: 'rules', label: '资源规则', icon: 'mdi-sort-variant' },
];
// 常见消息渠道的图标，其他渠道用通用聊天图标
const channelIcons = { telegram: 'mdi-send', 微信: 'mdi-wechat', wechat: 'mdi-wechat', slack: 'mdi-slack', discord: 'mdi-discord', qq: 'mdi-qqchat' };
const channelIcon = name => channelIcons[(name || '').toLowerCase()] || 'mdi-message-text-outline';
const styled = ref(false);
let timer = null;

const requests = computed(() => overview.value?.requests || []);
const stages = computed(() => overview.value?.stages || []);
const visible = computed(() => {
  const text = (keyword.value || '').trim().toLowerCase();  // 搜索框点清除时值是 null
  return requests.value.filter(r => {
    if (stage.value === 'todo' ? !r.todo : stage.value && r.stage !== stage.value) return false  // todo：所有等你处理的
    if (!text) return true
    return [r.label, names(r)].some(v => (v || '').toLowerCase().includes(text))
  })
});
const noticeTypes = computed(() => overview.value?.notice_types || {});
const todoCount = computed(() => overview.value?.counts.todo || 0);
const applying = computed(() => overview.value?.counts.applying || 0);

const stageLabel = key => stages.value.find(s => s.key === key)?.label || '';

// 请求的进度轨迹：求片、批准、下载或订阅、入库，依次对应流水线的前四个阶段
const steps = ['求片', '批准', '下载或订阅', '入库'];
const stepOf = key => stages.value.findIndex(s => s.key === key);

// 读取请求、求片人、管理员等数据。静默刷新（轮询、操作之后）带上已有的数据版本，没变化时服务端只回“没变”，
// 不重新传输、也不重新渲染列表；手动刷新总是重取。几次读取同时进行时只采用最后发出的那次，晚到的旧数据不会覆盖新的。
let loadSeq = 0;
async function load(silent = false) {
  const seq = ++loadSeq;
  if (!silent) loading.value = true;
  try {
    const since = silent ? overview.value?.tag : undefined;
    const { data } = await call(props.api, 'get', `${base.value}/overview`, since ? { since } : {});
    if (seq !== loadSeq) return
    if (!data?.unchanged) overview.value = data;
    loadError.value = '';
  } catch (error) {
    if (seq === loadSeq) loadError.value = error.message;
  } finally {
    if (!silent) loading.value = false;
  }
}

function refresh() {
  load();
  refreshKey.value++;
}

// 订阅对话框需要 MoviePilot 的规则组，读取一次即可。
async function loadRuleGroups() {
  try {
    ruleGroups.value = (await call(props.api, 'get', `${base.value}/schemes`, { only: 'rule_groups' })).data.rule_groups || [];
  } catch {
    ruleGroups.value = [];
  }
}

/** 调用一个操作接口，成功后提示并刷新。 */
async function act(path, payload, done) {
  try {
    const { message } = await call(props.api, 'post', `${base.value}/${path}`, payload);
    notify(message || '已完成', 'success');
    if (done) done();
    load(true);
    refreshKey.value++;
  } catch (error) {
    notify(error.message, 'error');
  }
}

// 状态面板里点了某个阶段或某条请求：切到请求列表并定位。
function openFromPanel(stageKey, rid) {
  stage.value = stageKey || '';
  focusId.value = rid || null;
  keyword.value = '';
  tab.value = 'requests';
}

function openResources(request) {
  target.value = request;
  resourceOpen.value = true;
}

function openSubscribe(request) {
  target.value = request;
  if (!ruleGroups.value.length) loadRuleGroups();
  subscribeOpen.value = true;
}

const closeAsk = () => (ask.value = null);

// 确认对话框的按钮：请求进行中不重复提交（回车和点击可能连着触发）
async function runAsk() {
  const current = ask.value;
  if (!current || current.busy) return
  current.busy = true;
  try {
    await current.run(current.value);
  } finally {
    current.busy = false;
  }
}

function askReject(request) {
  ask.value = { title: `拒绝 #${request.id} ${request.label}`, field: '原因（可不填，会告诉求片人）', value: '', ok: '拒绝', color: 'error',
    run: reason => act('reject', { rid: request.id, reason }, closeAsk) };
}

function askClose(request) {
  ask.value = { title: `结束 #${request.id}？`, text: '结束后不再跟踪这条请求的下载和订阅进度，也不再通知求片人。已建的订阅和下载不受影响。', ok: '结束',
    run: () => act('close', { rid: request.id }, closeAsk) };
}

function askAllow(person) {
  ask.value = { title: '允许求片', field: '备注名', hint: '求片记录和通知里显示的名字', value: person.name, ok: '允许',
    run: name => act('requester', { key: person.key, action: 'allow', name }, closeAsk) };
}

function askRename() {
  ask.value = { title: '管理员改名', field: '名字', value: overview.value.owner.name, ok: '保存',
    run: name => act('owner', { action: 'rename', name }, closeAsk) };
}

function askUnbind(account) {
  ask.value = { title: `解除绑定 ${account.source || account.channel} 的聊天账号？`, ok: '解除绑定', color: 'error',
    text: '解除后这个账号不能再回管理员指令；新求片照常按 MoviePilot 的通知设置发给你。',
    run: () => act('owner', { key: account.key, action: 'unbind' }, closeAsk) };
}

function askRemove(person) {
  ask.value = { title: `移除 ${person.name || person.code}？`, ok: '移除', color: 'error',
    text: '移除后此人再发求片会重新申请权限；历史求片记录保留。',
    run: () => act('requester', { key: person.key, action: 'remove' }, closeAsk) };
}

function editPerson(person) {
  personEdit.value = { key: person.key, name: person.name, code: person.code, notices: clone(person.notices) };
}

function savePerson() {
  const edit = personEdit.value;
  act('requester', { key: edit.key, action: 'update', name: edit.name, notices: edit.notices }, () => (personEdit.value = null));
}

// 绑定对话框打开时没有有效的绑定码（过期或从没生成过）就生成一个；多次猜错锁定后要管理员自己点“换个绑定码”。
let renewing = false;
async function ensureBindCode() {
  const bind = overview.value?.bind;
  const valid = bind?.code && bind.expires > Date.now() / 1000;
  if (!bindOpen.value || !bind || valid || bind.locked || renewing) return
  renewing = true;
  try {
    await call(props.api, 'post', `${base.value}/bind`, {});
    await load(true);
  } catch (error) {
    notify(error.message, 'error');
  } finally {
    renewing = false;
  }
}

// 绑定对话框打开时每 3 秒读一次；出现比打开时更晚的绑定时间（新账号或重新绑定的老账号）就提示并关闭。
watch(bindOpen, open => {
  clearInterval(bindTimer);
  if (!open) return
  ensureBindCode();
  const latest = () => Math.max(0, ...(overview.value?.owner.accounts || []).map(a => a.bound || 0));
  const before = latest();
  bindTimer = setInterval(async () => {
    await load(true);
    if (bindOpen.value && latest() > before) {
      const added = overview.value.owner.accounts.find(a => a.bound === latest());
      bindOpen.value = false;  // 先关，避免下一次轮询在提示前又触发一遍
      notify(`已绑定 ${added.source || added.channel} 的聊天账号`, 'success');
    } else ensureBindCode();
  }, 3000);
});

// 从状态面板跳来定位某条请求时，列表渲染出来后滚动到那一行，只滚一次，之后刷新不再把页面拉回去。
let scrolledTo = null;
watch([focusId, tab, styled, () => requests.value.length], async () => {
  if (!focusId.value || focusId.value === scrolledTo || tab.value !== 'requests') return
  await nextTick();
  const row = document.querySelector('.mr-row.is-focus');
  if (!row) return
  row.scrollIntoView({ block: 'center', behavior: 'smooth' });
  scrolledTo = focusId.value;
});

// 复制：http 访问时浏览器不提供 navigator.clipboard，退回到选中文字再复制；都不行时提示手动复制。
async function copy(text) {
  try {
    if (window.isSecureContext && navigator.clipboard) {
      await navigator.clipboard.writeText(text);
    } else {
      const area = document.createElement('textarea');
      area.value = text;
      area.setAttribute('readonly', '');
      area.style.position = 'fixed';
      area.style.opacity = '0';
      document.body.appendChild(area);
      area.select();
      const done = document.execCommand('copy');
      area.remove();
      if (!done) throw new Error('copy')
    }
    notify('已复制', 'success');
  } catch {
    notify('复制失败，请手动选中这句话复制', 'error');
  }
}

onMounted(() => {
  stylesReady().then(() => (styled.value = true));
  load();
  timer = setInterval(() => document.visibilityState === 'visible' && load(true), 15000);
});
onBeforeUnmount(() => {
  clearInterval(timer);
  clearInterval(bindTimer);
});

return (_ctx, _cache) => {
  const _component_VSkeletonLoader = _resolveComponent("VSkeletonLoader");
  const _component_VIcon = _resolveComponent("VIcon");
  const _component_VBadge = _resolveComponent("VBadge");
  const _component_VTab = _resolveComponent("VTab");
  const _component_VTabs = _resolveComponent("VTabs");
  const _component_VSpacer = _resolveComponent("VSpacer");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VWindowItem = _resolveComponent("VWindowItem");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VAvatar = _resolveComponent("VAvatar");
  const _component_VChip = _resolveComponent("VChip");
  const _component_VWindow = _resolveComponent("VWindow");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCardActions = _resolveComponent("VCardActions");
  const _component_VCard = _resolveComponent("VCard");
  const _component_VDialog = _resolveComponent("VDialog");
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VCol = _resolveComponent("VCol");
  const _component_VRow = _resolveComponent("VRow");
  const _component_VSnackbar = _resolveComponent("VSnackbar");

  return (!styled.value)
    ? (_openBlock$1(), _createBlock(_component_VSkeletonLoader, {
        key: 0,
        type: "heading, divider, article"
      }))
    : (_openBlock$1(), _createElementBlock$1("div", _hoisted_1$1, [
        _createElementVNode("header", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _createVNode$1(_component_VIcon, {
              icon: "mdi-movie-check-outline",
              color: "primary",
              size: "22"
            }),
            _cache[21] || (_cache[21] = _createElementVNode("h2", null, "求片审批", -1))
          ]),
          _createVNode$1(_component_VTabs, {
            modelValue: tab.value,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((tab).value = $event)),
            color: "primary",
            density: "compact",
            "show-arrows": "",
            class: "mr-bench__tabs"
          }, {
            default: _withCtx(() => [
              (_openBlock$1(), _createElementBlock$1(_Fragment, null, _renderList(tabs, (item) => {
                return _createVNode$1(_component_VTab, {
                  key: item.value,
                  value: item.value,
                  "prepend-icon": item.icon
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(item.label) + " ", 1),
                    (item.value === 'requests' && todoCount.value)
                      ? (_openBlock$1(), _createBlock(_component_VBadge, {
                          key: 0,
                          content: todoCount.value,
                          color: "warning",
                          inline: ""
                        }, null, 8, ["content"]))
                      : _createCommentVNode("", true),
                    (item.value === 'settings' && applying.value)
                      ? (_openBlock$1(), _createBlock(_component_VBadge, {
                          key: 1,
                          content: applying.value,
                          color: "error",
                          inline: ""
                        }, null, 8, ["content"]))
                      : _createCommentVNode("", true)
                  ]),
                  _: 2
                }, 1032, ["value", "prepend-icon"])
              }), 64))
            ]),
            _: 1
          }, 8, ["modelValue"]),
          _createVNode$1(_component_VSpacer),
          _createVNode$1(_component_VBtn, {
            icon: "mdi-refresh",
            variant: "text",
            density: "comfortable",
            loading: loading.value,
            "aria-label": "刷新",
            onClick: refresh
          }, null, 8, ["loading"])
        ]),
        (loadError.value)
          ? (_openBlock$1(), _createBlock(_component_VAlert, {
              key: 0,
              type: "error",
              variant: "tonal",
              density: "compact",
              text: loadError.value,
              class: "mb-4"
            }, null, 8, ["text"]))
          : _createCommentVNode("", true),
        _createVNode$1(_component_VWindow, {
          modelValue: tab.value,
          "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((tab).value = $event)),
          class: "mr-bench__body"
        }, {
          default: _withCtx(() => [
            _createVNode$1(_component_VWindowItem, { value: "overview" }, {
              default: _withCtx(() => [
                _createVNode$1(StatusPanel, {
                  api: __props.api,
                  "plugin-id": __props.pluginId,
                  "auto-refresh": tab.value === 'overview',
                  "refresh-key": refreshKey.value,
                  onOpen: openFromPanel
                }, null, 8, ["api", "plugin-id", "auto-refresh", "refresh-key"])
              ]),
              _: 1
            }),
            _createVNode$1(_component_VWindowItem, { value: "requests" }, {
              default: _withCtx(() => [
                (!overview.value)
                  ? (_openBlock$1(), _createBlock(_component_VSkeletonLoader, {
                      key: 0,
                      type: "list-item-avatar-three-line@3"
                    }))
                  : (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 1 }, [
                      _createVNode$1(Pipeline, {
                        modelValue: stage.value,
                        "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((stage).value = $event)),
                        stages: stages.value,
                        interactive: "",
                        class: "mr-requests__pipeline"
                      }, null, 8, ["modelValue", "stages"]),
                      _createElementVNode("div", _hoisted_4, [
                        _createVNode$1(_component_VTextField, {
                          modelValue: keyword.value,
                          "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((keyword).value = $event)),
                          placeholder: "按片名或求片人查找",
                          "prepend-inner-icon": "mdi-magnify",
                          density: "compact",
                          variant: "solo-filled",
                          flat: "",
                          "hide-details": "",
                          clearable: "",
                          class: "mr-toolbar__search"
                        }, null, 8, ["modelValue"]),
                        _createElementVNode("span", _hoisted_5, _toDisplayString(stage.value === 'todo' ? '等你处理' : stage.value ? stageLabel(stage.value) : '全部') + " " + _toDisplayString(visible.value.length) + " 条 ", 1),
                        (stage.value || keyword.value)
                          ? (_openBlock$1(), _createBlock(_component_VBtn, {
                              key: 0,
                              variant: "text",
                              size: "small",
                              onClick: _cache[3] || (_cache[3] = $event => {stage.value = ''; keyword.value = '';})
                            }, {
                              default: _withCtx(() => [...(_cache[22] || (_cache[22] = [
                                _createTextVNode("显示全部", -1)
                              ]))]),
                              _: 1
                            }))
                          : _createCommentVNode("", true)
                      ]),
                      (!visible.value.length)
                        ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_6, [
                            _createVNode$1(_component_VIcon, {
                              icon: "mdi-movie-open-outline",
                              size: "22"
                            }),
                            (!requests.value.length)
                              ? (_openBlock$1(), _createElementBlock$1("p", _hoisted_7, "还没有人求片。在消息机器人里发“" + _toDisplayString(overview.value.prefix) + "求片 片名”，请求就会出现在这里。", 1))
                              : (_openBlock$1(), _createElementBlock$1("p", _hoisted_8, "没有符合条件的请求。"))
                          ]))
                        : (_openBlock$1(), _createElementBlock$1("div", _hoisted_9, [
                            _cache[27] || (_cache[27] = _createElementVNode("div", {
                              class: "mr-table__head",
                              "aria-hidden": "true"
                            }, [
                              _createElementVNode("span"),
                              _createElementVNode("span", null, "片名与求片人"),
                              _createElementVNode("span", null, "进度"),
                              _createElementVNode("span", null, "处理情况"),
                              _createElementVNode("span")
                            ], -1)),
                            _createElementVNode("ol", _hoisted_10, [
                              (_openBlock$1(true), _createElementBlock$1(_Fragment, null, _renderList(visible.value, (request) => {
                                return (_openBlock$1(), _createElementBlock$1("li", {
                                  key: request.id,
                                  class: _normalizeClass(["mr-row", { 'is-focus': request.id === focusId.value }])
                                }, [
                                  _createElementVNode("div", _hoisted_11, [
                                    (request.media.poster)
                                      ? (_openBlock$1(), _createElementBlock$1("img", {
                                          key: 0,
                                          src: _unref(posterUrl)(request.media.poster),
                                          alt: request.label,
                                          loading: "lazy"
                                        }, null, 8, _hoisted_12))
                                      : (_openBlock$1(), _createBlock(_component_VIcon, {
                                          key: 1,
                                          icon: "mdi-movie-open-outline"
                                        }))
                                  ]),
                                  _createElementVNode("div", _hoisted_13, [
                                    _createElementVNode("div", _hoisted_14, [
                                      _createElementVNode("h3", null, _toDisplayString(request.label), 1),
                                      _createElementVNode("span", _hoisted_15, "#" + _toDisplayString(request.id), 1)
                                    ]),
                                    _createElementVNode("div", _hoisted_16, [
                                      _createElementVNode("span", _hoisted_17, _toDisplayString(request.media.type), 1),
                                      (request.media.category)
                                        ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_18, _toDisplayString(request.media.category), 1))
                                        : _createCommentVNode("", true),
                                      _createElementVNode("span", _hoisted_19, [
                                        (_openBlock$1(true), _createElementBlock$1(_Fragment, null, _renderList(request.requesters.slice(0, 3), (person) => {
                                          return (_openBlock$1(), _createBlock(_component_VAvatar, {
                                            key: person.key,
                                            size: "18",
                                            color: "primary",
                                            variant: "tonal",
                                            class: "mr-people__avatar"
                                          }, {
                                            default: _withCtx(() => [
                                              _createTextVNode(_toDisplayString(_unref(initial)(person.name)), 1)
                                            ]),
                                            _: 2
                                          }, 1024))
                                        }), 128)),
                                        _createTextVNode(" " + _toDisplayString(_unref(names)(request)), 1)
                                      ]),
                                      _createElementVNode("time", {
                                        title: _unref(formatTime)(request.created)
                                      }, _toDisplayString(_unref(timeAgo)(request.created)), 9, _hoisted_20)
                                    ])
                                  ]),
                                  _createElementVNode("div", _hoisted_21, [
                                    (request.stage !== 'closed')
                                      ? (_openBlock$1(), _createElementBlock$1("div", {
                                          key: 0,
                                          class: "mr-progress",
                                          style: _normalizeStyle({ '--track': `rgb(var(--v-theme-${_unref(stageMeta)[request.stage].color}))` })
                                        }, [
                                          _createElementVNode("span", _hoisted_22, _toDisplayString(request.status_label), 1),
                                          _createElementVNode("ol", {
                                            class: "mr-track",
                                            "aria-label": `进度：第 ${stepOf(request.stage) + 1} 步，共 ${steps.length} 步`
                                          }, [
                                            (_openBlock$1(), _createElementBlock$1(_Fragment, null, _renderList(steps, (step, i) => {
                                              return _createElementVNode("li", {
                                                key: step,
                                                title: step,
                                                class: _normalizeClass({ 'is-done': i < stepOf(request.stage), 'is-current': i === stepOf(request.stage) })
                                              }, [...(_cache[23] || (_cache[23] = [
                                                _createElementVNode("span", { class: "mr-track__dot" }, null, -1)
                                              ]))], 10, _hoisted_24)
                                            }), 64))
                                          ], 8, _hoisted_23)
                                        ], 4))
                                      : (_openBlock$1(), _createElementBlock$1("span", _hoisted_25, _toDisplayString(request.status_label), 1))
                                  ]),
                                  _createElementVNode("div", _hoisted_26, [
                                    (request.error)
                                      ? (_openBlock$1(), _createElementBlock$1("span", {
                                          key: 0,
                                          class: "mr-row__error",
                                          title: request.error
                                        }, [
                                          _createVNode$1(_component_VIcon, {
                                            icon: "mdi-alert-circle-outline",
                                            size: "14"
                                          }),
                                          _createTextVNode(_toDisplayString(request.error), 1)
                                        ], 8, _hoisted_27))
                                      : _createCommentVNode("", true),
                                    (request.reason)
                                      ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_28, "原因：" + _toDisplayString(request.reason), 1))
                                      : _createCommentVNode("", true),
                                    (request.approver)
                                      ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_29, "由 " + _toDisplayString(request.approver) + " 处理", 1))
                                      : _createCommentVNode("", true),
                                    (request.library)
                                      ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_30, "媒体库：" + _toDisplayString(request.library), 1))
                                      : _createCommentVNode("", true),
                                    (request.downloads || request.sids.length)
                                      ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_31, _toDisplayString([request.downloads ? `${request.downloads} 个下载` : '', request.sids.length ? `订阅 ${request.sids.join('、')}` : ''].filter(Boolean).join('，')), 1))
                                      : _createCommentVNode("", true),
                                    (!request.approver && !request.library && !request.reason && !request.error)
                                      ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_32, "—"))
                                      : _createCommentVNode("", true)
                                  ]),
                                  _createElementVNode("div", _hoisted_33, [
                                    (request.can_download)
                                      ? (_openBlock$1(), _createBlock(_component_VBtn, {
                                          key: 0,
                                          color: "primary",
                                          variant: "tonal",
                                          size: "small",
                                          "prepend-icon": "mdi-magnify",
                                          onClick: $event => (openResources(request))
                                        }, {
                                          default: _withCtx(() => [
                                            _createTextVNode(_toDisplayString(request.search === 'done' ? '看资源' : '挑资源'), 1)
                                          ]),
                                          _: 2
                                        }, 1032, ["onClick"]))
                                      : _createCommentVNode("", true),
                                    (request.can_subscribe)
                                      ? (_openBlock$1(), _createBlock(_component_VBtn, {
                                          key: 1,
                                          color: "primary",
                                          variant: "tonal",
                                          size: "small",
                                          "prepend-icon": "mdi-rss",
                                          onClick: $event => (openSubscribe(request))
                                        }, {
                                          default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                                            _createTextVNode("订阅", -1)
                                          ]))]),
                                          _: 1
                                        }, 8, ["onClick"]))
                                      : _createCommentVNode("", true),
                                    (request.todo)
                                      ? (_openBlock$1(), _createBlock(_component_VBtn, {
                                          key: 2,
                                          variant: "text",
                                          size: "small",
                                          color: "error",
                                          onClick: $event => (askReject(request))
                                        }, {
                                          default: _withCtx(() => [...(_cache[25] || (_cache[25] = [
                                            _createTextVNode("拒绝", -1)
                                          ]))]),
                                          _: 1
                                        }, 8, ["onClick"]))
                                      : _createCommentVNode("", true),
                                    (request.can_close)
                                      ? (_openBlock$1(), _createBlock(_component_VBtn, {
                                          key: 3,
                                          variant: "text",
                                          size: "small",
                                          onClick: $event => (askClose(request))
                                        }, {
                                          default: _withCtx(() => [...(_cache[26] || (_cache[26] = [
                                            _createTextVNode("结束跟踪", -1)
                                          ]))]),
                                          _: 1
                                        }, 8, ["onClick"]))
                                      : _createCommentVNode("", true)
                                  ])
                                ], 2))
                              }), 128))
                            ])
                          ]))
                    ], 64))
              ]),
              _: 1
            }),
            _createVNode$1(_component_VWindowItem, { value: "settings" }, {
              default: _withCtx(() => [
                _createElementVNode("div", _hoisted_34, [
                  _createElementVNode("nav", _hoisted_35, [
                    (_openBlock$1(), _createElementBlock$1(_Fragment, null, _renderList(settingsNav, (item) => {
                      return _createElementVNode("button", {
                        key: item.key,
                        type: "button",
                        class: _normalizeClass({ 'is-active': settingsView.value === item.key }),
                        onClick: $event => (settingsView.value = item.key)
                      }, [
                        _createVNode$1(_component_VIcon, {
                          icon: item.icon,
                          size: "18"
                        }, null, 8, ["icon"]),
                        _createTextVNode(_toDisplayString(item.label) + " ", 1),
                        (item.key === 'requesters' && applying.value)
                          ? (_openBlock$1(), _createBlock(_component_VBadge, {
                              key: 0,
                              content: applying.value,
                              color: "error",
                              inline: "",
                              class: "ms-auto"
                            }, null, 8, ["content"]))
                          : _createCommentVNode("", true)
                      ], 10, _hoisted_36)
                    }), 64))
                  ]),
                  _createElementVNode("div", _hoisted_37, [
                    (settingsView.value === 'general')
                      ? (_openBlock$1(), _createBlock(SettingsForm, {
                          key: 0,
                          api: __props.api,
                          "plugin-id": __props.pluginId,
                          onNotify: _unref(notify),
                          onSaved: _cache[4] || (_cache[4] = $event => (load(true)))
                        }, null, 8, ["api", "plugin-id", "onNotify"]))
                      : (settingsView.value === 'owner' && overview.value)
                        ? (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 1 }, [
                            _createElementVNode("header", _hoisted_38, [
                              _cache[28] || (_cache[28] = _createElementVNode("div", null, [
                                _createElementVNode("h3", null, "管理员"),
                                _createElementVNode("p", null, " 新求片和求片权限申请作为“插件”类消息发出，由 MoviePilot 按各渠道勾选的消息类型发给你，不需要在这里设置。 想在某个渠道里直接回指令处理，就把你在那个渠道的聊天账号绑定一次；各渠道和这个页面共用同一份处理进度。 ")
                              ], -1)),
                              _createVNode$1(_component_VBtn, {
                                variant: "tonal",
                                size: "small",
                                "append-icon": "mdi-pencil-outline",
                                title: "改名",
                                onClick: askRename
                              }, {
                                default: _withCtx(() => [
                                  _createTextVNode(_toDisplayString(overview.value.owner.name), 1)
                                ]),
                                _: 1
                              })
                            ]),
                            (overview.value.owner.accounts.length)
                              ? (_openBlock$1(), _createElementBlock$1("ul", _hoisted_39, [
                                  (_openBlock$1(true), _createElementBlock$1(_Fragment, null, _renderList(overview.value.owner.accounts, (account) => {
                                    return (_openBlock$1(), _createElementBlock$1("li", {
                                      key: account.key
                                    }, [
                                      _createVNode$1(_component_VIcon, {
                                        icon: channelIcon(account.channel),
                                        size: "20",
                                        class: "mr-accounts__icon"
                                      }, null, 8, ["icon"]),
                                      _createElementVNode("div", _hoisted_40, [
                                        _createElementVNode("strong", null, [
                                          _createTextVNode(_toDisplayString(account.channel), 1),
                                          (account.source && account.source !== account.channel)
                                            ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_41, "（" + _toDisplayString(account.source) + "）", 1))
                                            : _createCommentVNode("", true)
                                        ]),
                                        _createElementVNode("span", null, "用户 ID " + _toDisplayString(account.userid) + "，" + _toDisplayString(_unref(formatTime)(account.bound)) + " 绑定", 1)
                                      ]),
                                      _createVNode$1(_component_VBtn, {
                                        icon: "mdi-link-variant-off",
                                        variant: "text",
                                        size: "small",
                                        color: "error",
                                        "aria-label": "解除绑定",
                                        title: "解除绑定",
                                        onClick: $event => (askUnbind(account))
                                      }, null, 8, ["onClick"])
                                    ]))
                                  }), 128))
                                ]))
                              : (_openBlock$1(), _createElementBlock$1("p", _hoisted_42, "还没有绑定聊天账号。新求片照常通过 MoviePilot 的通知发给你，在这个页面处理。")),
                            _createVNode$1(_component_VBtn, {
                              variant: "tonal",
                              size: "small",
                              color: "primary",
                              "prepend-icon": "mdi-plus",
                              class: "mt-3",
                              onClick: _cache[5] || (_cache[5] = $event => (bindOpen.value = true))
                            }, {
                              default: _withCtx(() => [...(_cache[29] || (_cache[29] = [
                                _createTextVNode("绑定聊天账号", -1)
                              ]))]),
                              _: 1
                            })
                          ], 64))
                        : (settingsView.value === 'requesters' && overview.value)
                          ? (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 2 }, [
                              _createElementVNode("header", _hoisted_43, [
                                _createElementVNode("div", null, [
                                  _createElementVNode("h3", null, [
                                    _cache[30] || (_cache[30] = _createTextVNode("求片人 ", -1)),
                                    _createElementVNode("span", _hoisted_44, _toDisplayString(overview.value.requesters.length), 1)
                                  ]),
                                  _createElementVNode("p", null, "陌生人第一次发“" + _toDisplayString(overview.value.prefix) + "求片”会出现在这里等你允许，也可以在机器人里回“" + _toDisplayString(overview.value.prefix) + "允许 R编号 备注名”。", 1)
                                ])
                              ]),
                              (!overview.value.requesters.length)
                                ? (_openBlock$1(), _createElementBlock$1("p", _hoisted_45, "还没有人求过片。"))
                                : (_openBlock$1(), _createElementBlock$1("ul", _hoisted_46, [
                                    (_openBlock$1(true), _createElementBlock$1(_Fragment, null, _renderList(overview.value.requesters, (person) => {
                                      return (_openBlock$1(), _createElementBlock$1("li", {
                                        key: person.key,
                                        class: _normalizeClass({ 'is-applying': person.status === 'pending' })
                                      }, [
                                        _createVNode$1(_component_VAvatar, {
                                          size: "32",
                                          color: person.status === 'blocked' ? 'secondary' : 'primary',
                                          variant: "tonal",
                                          class: "text-body-2"
                                        }, {
                                          default: _withCtx(() => [
                                            _createTextVNode(_toDisplayString(_unref(initial)(person.name || person.code)), 1)
                                          ]),
                                          _: 2
                                        }, 1032, ["color"]),
                                        _createElementVNode("div", _hoisted_47, [
                                          _createElementVNode("div", _hoisted_48, [
                                            _createTextVNode(_toDisplayString(person.name || '未起名') + " ", 1),
                                            _createElementVNode("span", _hoisted_49, _toDisplayString(person.code), 1),
                                            (person.status !== 'allowed')
                                              ? (_openBlock$1(), _createBlock(_component_VChip, {
                                                  key: 0,
                                                  size: "x-small",
                                                  color: person.status === 'pending' ? 'warning' : 'secondary',
                                                  label: ""
                                                }, {
                                                  default: _withCtx(() => [
                                                    _createTextVNode(_toDisplayString(person.status === 'pending' ? '申请求片' : '已拒绝'), 1)
                                                  ]),
                                                  _: 2
                                                }, 1032, ["color"]))
                                              : _createCommentVNode("", true)
                                          ]),
                                          _createElementVNode("div", _hoisted_50, _toDisplayString(person.channel) + "（" + _toDisplayString(person.source) + "），求片 " + _toDisplayString(person.requests) + " 次", 1)
                                        ]),
                                        _createElementVNode("div", _hoisted_51, [
                                          (person.status === 'pending')
                                            ? (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 0 }, [
                                                _createVNode$1(_component_VBtn, {
                                                  color: "primary",
                                                  variant: "flat",
                                                  size: "small",
                                                  onClick: $event => (askAllow(person))
                                                }, {
                                                  default: _withCtx(() => [...(_cache[31] || (_cache[31] = [
                                                    _createTextVNode("允许", -1)
                                                  ]))]),
                                                  _: 1
                                                }, 8, ["onClick"]),
                                                _createVNode$1(_component_VBtn, {
                                                  variant: "text",
                                                  color: "error",
                                                  size: "small",
                                                  onClick: $event => (act('requester', { key: person.key, action: 'block' }))
                                                }, {
                                                  default: _withCtx(() => [...(_cache[32] || (_cache[32] = [
                                                    _createTextVNode("拒绝", -1)
                                                  ]))]),
                                                  _: 1
                                                }, 8, ["onClick"])
                                              ], 64))
                                            : (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 1 }, [
                                                (person.status === 'blocked')
                                                  ? (_openBlock$1(), _createBlock(_component_VBtn, {
                                                      key: 0,
                                                      variant: "text",
                                                      size: "small",
                                                      onClick: $event => (askAllow(person))
                                                    }, {
                                                      default: _withCtx(() => [...(_cache[33] || (_cache[33] = [
                                                        _createTextVNode("改为允许", -1)
                                                      ]))]),
                                                      _: 1
                                                    }, 8, ["onClick"]))
                                                  : _createCommentVNode("", true),
                                                _createVNode$1(_component_VBtn, {
                                                  icon: "mdi-pencil-outline",
                                                  variant: "text",
                                                  size: "small",
                                                  "aria-label": "编辑",
                                                  title: "编辑",
                                                  onClick: $event => (editPerson(person))
                                                }, null, 8, ["onClick"]),
                                                _createVNode$1(_component_VBtn, {
                                                  icon: "mdi-delete-outline",
                                                  variant: "text",
                                                  size: "small",
                                                  color: "error",
                                                  "aria-label": "移除",
                                                  title: "移除",
                                                  onClick: $event => (askRemove(person))
                                                }, null, 8, ["onClick"])
                                              ], 64))
                                        ])
                                      ], 2))
                                    }), 128))
                                  ]))
                            ], 64))
                          : (settingsView.value === 'rules')
                            ? (_openBlock$1(), _createBlock(RuleEditor, {
                                key: 3,
                                api: __props.api,
                                "plugin-id": __props.pluginId,
                                requests: requests.value,
                                onNotify: _unref(notify),
                                onSaved: _cache[6] || (_cache[6] = $event => (load(true)))
                              }, null, 8, ["api", "plugin-id", "requests", "onNotify"]))
                            : _createCommentVNode("", true)
                  ])
                ])
              ]),
              _: 1
            })
          ]),
          _: 1
        }, 8, ["modelValue"]),
        _createVNode$1(ResourceDialog, {
          modelValue: resourceOpen.value,
          "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((resourceOpen).value = $event)),
          api: __props.api,
          "plugin-id": __props.pluginId,
          request: target.value,
          schemes: overview.value?.schemes || [],
          onNotify: _unref(notify),
          onChanged: _cache[9] || (_cache[9] = $event => (load(true)))
        }, null, 8, ["modelValue", "api", "plugin-id", "request", "schemes", "onNotify"]),
        _createVNode$1(SubscribeDialog, {
          modelValue: subscribeOpen.value,
          "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((subscribeOpen).value = $event)),
          api: __props.api,
          "plugin-id": __props.pluginId,
          "host-sdk": __props.hostSdk,
          request: target.value,
          "rule-groups": ruleGroups.value,
          onNotify: _unref(notify),
          onChanged: _cache[11] || (_cache[11] = $event => (load(true)))
        }, null, 8, ["modelValue", "api", "plugin-id", "host-sdk", "request", "rule-groups", "onNotify"]),
        _createVNode$1(_component_VDialog, {
          "model-value": !!ask.value,
          "max-width": "30rem",
          "onUpdate:modelValue": closeAsk
        }, {
          default: _withCtx(() => [
            (ask.value)
              ? (_openBlock$1(), _createBlock(_component_VCard, {
                  key: 0,
                  title: ask.value.title
                }, {
                  default: _withCtx(() => [
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx(() => [
                        (ask.value.field)
                          ? (_openBlock$1(), _createBlock(_component_VTextField, {
                              key: 0,
                              modelValue: ask.value.value,
                              "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((ask.value.value) = $event)),
                              label: ask.value.field,
                              hint: ask.value.hint,
                              "persistent-hint": !!ask.value.hint,
                              autofocus: "",
                              onKeyup: _withKeys(runAsk, ["enter"])
                            }, null, 8, ["modelValue", "label", "hint", "persistent-hint"]))
                          : (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 1 }, [
                              _createTextVNode(_toDisplayString(ask.value.text), 1)
                            ], 64))
                      ]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardActions, null, {
                      default: _withCtx(() => [
                        _createVNode$1(_component_VSpacer),
                        _createVNode$1(_component_VBtn, { onClick: closeAsk }, {
                          default: _withCtx(() => [...(_cache[34] || (_cache[34] = [
                            _createTextVNode("取消", -1)
                          ]))]),
                          _: 1
                        }),
                        _createVNode$1(_component_VBtn, {
                          color: ask.value.color || 'primary',
                          variant: "flat",
                          loading: ask.value.busy,
                          onClick: runAsk
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(ask.value.ok), 1)
                          ]),
                          _: 1
                        }, 8, ["color", "loading"])
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }, 8, ["title"]))
              : _createCommentVNode("", true)
          ]),
          _: 1
        }, 8, ["model-value"]),
        _createVNode$1(_component_VDialog, {
          "model-value": !!personEdit.value,
          "max-width": "40rem",
          "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => (personEdit.value = null))
        }, {
          default: _withCtx(() => [
            (personEdit.value)
              ? (_openBlock$1(), _createBlock(_component_VCard, {
                  key: 0,
                  title: `编辑 ${personEdit.value.code}`
                }, {
                  default: _withCtx(() => [
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx(() => [
                        _createVNode$1(_component_VTextField, {
                          modelValue: personEdit.value.name,
                          "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((personEdit.value.name) = $event)),
                          label: "备注名",
                          class: "mb-2"
                        }, null, 8, ["modelValue"]),
                        _cache[35] || (_cache[35] = _createElementVNode("div", { class: "text-subtitle-2 mb-1" }, "通知开关", -1)),
                        _createVNode$1(_component_VRow, { dense: "" }, {
                          default: _withCtx(() => [
                            (_openBlock$1(true), _createElementBlock$1(_Fragment, null, _renderList(noticeTypes.value, (label, key) => {
                              return (_openBlock$1(), _createBlock(_component_VCol, {
                                key: key,
                                cols: "6"
                              }, {
                                default: _withCtx(() => [
                                  _createVNode$1(_component_VSwitch, {
                                    modelValue: personEdit.value.notices[key],
                                    "onUpdate:modelValue": $event => ((personEdit.value.notices[key]) = $event),
                                    label: label,
                                    color: "primary",
                                    inset: "",
                                    "hide-details": "",
                                    density: "compact"
                                  }, null, 8, ["modelValue", "onUpdate:modelValue", "label"])
                                ]),
                                _: 2
                              }, 1024))
                            }), 128))
                          ]),
                          _: 1
                        })
                      ]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardActions, null, {
                      default: _withCtx(() => [
                        _createVNode$1(_component_VSpacer),
                        _createVNode$1(_component_VBtn, {
                          onClick: _cache[14] || (_cache[14] = $event => (personEdit.value = null))
                        }, {
                          default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
                            _createTextVNode("取消", -1)
                          ]))]),
                          _: 1
                        }),
                        _createVNode$1(_component_VBtn, {
                          color: "primary",
                          variant: "flat",
                          onClick: savePerson
                        }, {
                          default: _withCtx(() => [...(_cache[37] || (_cache[37] = [
                            _createTextVNode("保存", -1)
                          ]))]),
                          _: 1
                        })
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }, 8, ["title"]))
              : _createCommentVNode("", true)
          ]),
          _: 1
        }, 8, ["model-value"]),
        _createVNode$1(_component_VDialog, {
          modelValue: bindOpen.value,
          "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((bindOpen).value = $event)),
          "max-width": "30rem"
        }, {
          default: _withCtx(() => [
            (overview.value)
              ? (_openBlock$1(), _createBlock(_component_VCard, {
                  key: 0,
                  title: "绑定聊天账号"
                }, {
                  default: _withCtx(() => [
                    _createVNode$1(_component_VCardText, null, {
                      default: _withCtx(() => [
                        (overview.value.bind.locked)
                          ? (_openBlock$1(), _createBlock(_component_VAlert, {
                              key: 0,
                              type: "warning",
                              variant: "tonal",
                              density: "compact",
                              text: "有人多次输错绑定码，原来的绑定码已作废。点“换个绑定码”生成新的。"
                            }))
                          : (!overview.value.bind.code)
                            ? (_openBlock$1(), _createElementBlock$1("p", _hoisted_52, "正在生成绑定码……"))
                            : (_openBlock$1(), _createElementBlock$1(_Fragment, { key: 2 }, [
                                _cache[38] || (_cache[38] = _createElementVNode("p", { class: "mb-3" }, "用你自己的聊天账号，在要绑定的渠道里私聊机器人发送下面这句话（名字可以改）：", -1)),
                                _createElementVNode("div", _hoisted_53, [
                                  _createElementVNode("code", null, _toDisplayString(overview.value.bind.command), 1),
                                  _createVNode$1(_component_VBtn, {
                                    icon: "mdi-content-copy",
                                    variant: "text",
                                    size: "small",
                                    "aria-label": "复制",
                                    onClick: _cache[16] || (_cache[16] = $event => (copy(overview.value.bind.command)))
                                  })
                                ]),
                                _createElementVNode("p", _hoisted_54, _toDisplayString(_unref(formatTime)(overview.value.bind.expires)) + " 前有效，用一次后失效。每个渠道各发一次即可都绑上。绑定成功后这里会自动关闭。", 1)
                              ], 64))
                      ]),
                      _: 1
                    }),
                    _createVNode$1(_component_VCardActions, null, {
                      default: _withCtx(() => [
                        _createVNode$1(_component_VBtn, {
                          variant: "text",
                          "prepend-icon": "mdi-refresh",
                          onClick: _cache[17] || (_cache[17] = $event => (act('bind', {})))
                        }, {
                          default: _withCtx(() => [...(_cache[39] || (_cache[39] = [
                            _createTextVNode("换个绑定码", -1)
                          ]))]),
                          _: 1
                        }),
                        _createVNode$1(_component_VSpacer),
                        _createVNode$1(_component_VBtn, {
                          color: "primary",
                          variant: "flat",
                          onClick: _cache[18] || (_cache[18] = $event => (bindOpen.value = false))
                        }, {
                          default: _withCtx(() => [...(_cache[40] || (_cache[40] = [
                            _createTextVNode("完成", -1)
                          ]))]),
                          _: 1
                        })
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true)
          ]),
          _: 1
        }, 8, ["modelValue"]),
        _createVNode$1(_component_VSnackbar, {
          modelValue: _unref(host).fallback.show,
          "onUpdate:modelValue": _cache[20] || (_cache[20] = $event => ((_unref(host).fallback.show) = $event)),
          color: _unref(host).fallback.color,
          timeout: "3000",
          location: "top"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(_unref(host).fallback.text), 1)
          ]),
          _: 1
        }, 8, ["modelValue", "color"])
      ]))
}
}

};
const Workbench = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-db01db1a"]]);

const {createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "pa-4 pa-md-6" };


const _sfc_main = {
  __name: 'AppPage',
  props: {
  api: { type: Object, default: () => ({}) },
  navKey: { type: String, default: 'main' },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
},
  setup(__props) {



return (_ctx, _cache) => {
  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(Workbench, {
      api: __props.api,
      "plugin-id": __props.pluginId,
      "host-sdk": __props.hostSdk
    }, null, 8, ["api", "plugin-id", "host-sdk"])
  ]))
}
}

};

export { _sfc_main as default };
