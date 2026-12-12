import { importShared } from './__federation_fn_import.js';
import { _ as _export_sfc, h as stageMeta, k as activityView, l as durationText, f as stylesReady, b as posterUrl, n as names, t as timeAgo, g as formatTime, i as initial, c as call, a as pluginBase } from './_plugin-vue_export-helper.js';

const {renderList:_renderList$1,Fragment:_Fragment$1,openBlock:_openBlock$1,createElementBlock:_createElementBlock$1,unref:_unref$1,toDisplayString:_toDisplayString$1,createElementVNode:_createElementVNode$1,normalizeClass:_normalizeClass$1,normalizeStyle:_normalizeStyle$1} = await importShared('vue');


const _hoisted_1$1 = ["aria-pressed", "onClick"];
const _hoisted_2$1 = { class: "mr-pipeline__count" };
const _hoisted_3$1 = { class: "mr-pipeline__label" };

const {computed: computed$1} = await importShared('vue');


const _sfc_main$1 = {
  __name: 'Pipeline',
  props: {
  stages: { type: Array, default: () => [] },
  // 选中的阶段；空字符串为不筛选。interactive 为假时只展示
  modelValue: { type: String, default: '' },
  interactive: { type: Boolean, default: false },
  // 放在深色横幅上时用浅色文字
  onDark: { type: Boolean, default: false },
},
  emits: ['update:modelValue', 'pick'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const total = computed$1(() => props.stages.reduce((sum, s) => sum + s.count, 0));

/** 每段的宽度权重：按数量占比，空的段也留出能放下文字的最小宽度。 */
const weight = stage => (total.value ? Math.max(stage.count / total.value, 0.12) : 1);

function pick(key) {
  if (!props.interactive) return emit('pick', key)
  emit('update:modelValue', props.modelValue === key ? '' : key);
}
// 选中的阶段；todo 表示所有等你处理的阶段（由后端在 stages 里标出）
const picked = key => props.modelValue === key || (props.modelValue === 'todo' && props.stages.some(s => s.key === key && s.todo));

return (_ctx, _cache) => {
  return (_openBlock$1(), _createElementBlock$1("div", {
    class: _normalizeClass$1(["mr-pipeline", { 'mr-pipeline--dark': __props.onDark }])
  }, [
    (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(__props.stages, (stage) => {
      return (_openBlock$1(), _createElementBlock$1("button", {
        key: stage.key,
        type: "button",
        class: _normalizeClass$1(["mr-pipeline__stage", [`text-${_unref$1(stageMeta)[stage.key].color}`, { 'is-active': picked(stage.key), 'is-dim': __props.modelValue && !picked(stage.key), 'is-empty': !stage.count }]]),
        style: _normalizeStyle$1({ flexGrow: weight(stage) }),
        "aria-pressed": __props.interactive ? picked(stage.key) : undefined,
        onClick: $event => (pick(stage.key))
      }, [
        _createElementVNode$1("span", _hoisted_2$1, _toDisplayString$1(stage.count), 1),
        _createElementVNode$1("span", _hoisted_3$1, _toDisplayString$1(stage.label), 1),
        _cache[0] || (_cache[0] = _createElementVNode$1("span", { class: "mr-pipeline__bar" }, null, -1))
      ], 14, _hoisted_1$1))
    }), 128))
  ], 2))
}
}

};
const Pipeline = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-44a2cee1"]]);

const {resolveComponent:_resolveComponent,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,unref:_unref,normalizeStyle:_normalizeStyle,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createVNode:_createVNode,createTextVNode:_createTextVNode,createElementBlock:_createElementBlock,renderList:_renderList,Fragment:_Fragment,withCtx:_withCtx,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = { class: "mr-hero mr-dash__hero" };
const _hoisted_2 = { class: "mr-hero__content" };
const _hoisted_3 = { class: "mr-hero__headline" };
const _hoisted_4 = { class: "mr-hero__sub" };
const _hoisted_5 = ["src", "alt"];
const _hoisted_6 = { class: "mr-tiles mr-dash__tiles" };
const _hoisted_7 = { key: 0 };
const _hoisted_8 = { class: "mr-panel mr-dash__waiting" };
const _hoisted_9 = {
  key: 0,
  class: "mr-count"
};
const _hoisted_10 = {
  key: 0,
  class: "mr-panel__empty"
};
const _hoisted_11 = {
  key: 1,
  class: "mr-shelf"
};
const _hoisted_12 = ["onClick"];
const _hoisted_13 = { class: "mr-poster__art" };
const _hoisted_14 = ["src", "alt"];
const _hoisted_15 = { class: "mr-poster__text" };
const _hoisted_16 = { class: "mr-poster__title" };
const _hoisted_17 = { class: "mr-poster__meta" };
const _hoisted_18 = { class: "mr-panel mr-dash__trend" };
const _hoisted_19 = { class: "mr-panel__total" };
const _hoisted_20 = ["aria-label"];
const _hoisted_21 = ["title"];
const _hoisted_22 = {
  key: 0,
  class: "mr-bars__num"
};
const _hoisted_23 = { class: "mr-bars__axis" };
const _hoisted_24 = { class: "mr-panel mr-dash__feed" };
const _hoisted_25 = {
  key: 0,
  class: "mr-panel__empty"
};
const _hoisted_26 = {
  key: 1,
  class: "mr-feed"
};
const _hoisted_27 = { key: 0 };
const _hoisted_28 = {
  key: 1,
  class: "mr-feed__title"
};
const _hoisted_29 = ["title"];
const _hoisted_30 = { class: "mr-panel mr-dash__rank" };
const _hoisted_31 = { class: "mr-panel__total" };
const _hoisted_32 = {
  key: 0,
  class: "mr-panel__empty"
};
const _hoisted_33 = {
  key: 1,
  class: "mr-ranking"
};
const _hoisted_34 = { class: "mr-ranking__name" };
const _hoisted_35 = { class: "mr-ranking__meter" };
const _hoisted_36 = { class: "mr-ranking__count" };

const {computed,onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');


const _sfc_main = {
  __name: 'StatusPanel',
  props: {
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  // 首页仪表盘用的紧凑版：只有横幅、指标和待处理
  compact: { type: Boolean, default: false },
  // 由外部传入刷新信号（数字变化即重新读取）
  refreshKey: { type: Number, default: 0 },
  autoRefresh: { type: Boolean, default: true },
},
  emits: ['open'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const stats = ref(null);
const styled = ref(false);
const error = ref('');
let timer = null;

const count = key => stats.value?.stages.find(s => s.key === key)?.count || 0;
const win = computed(() => stats.value?.window || {});
const doneRate = computed(() => (win.value.finished ? `${Math.round((win.value.done / win.value.finished) * 100)}%` : '—'));
const shelf = computed(() => (stats.value?.waiting || []).slice(0, props.compact ? 6 : undefined));
const feed = computed(() => (stats.value?.activity || []).map(item => ({ ...activityView(item), ts: item.ts })));
const maxDaily = computed(() => Math.max(1, ...(stats.value?.daily || []).map(d => d.count)));
const dailyTotal = computed(() => (stats.value?.daily || []).reduce((sum, d) => sum + d.count, 0));

// 横幅上的一句话：先说最需要处理的，再说正在进行的
const headline = computed(() => {
  if (count('pending')) return `${count('pending')} 部片等你审批`
  if (count('approved')) return `${count('approved')} 部片等你挑资源或建订阅`
  return '没有要处理的求片'
});
const subline = computed(() => {
  const parts = [];
  if (count('progress')) parts.push(`${count('progress')} 部在下载或追更`);
  parts.push(`近 ${win.value.days} 天入库 ${win.value.done || 0} 部`);
  return parts.join('，')
});
const tiles = computed(() => [
  { label: `近 ${win.value.days} 天求片`, value: win.value.requests ?? 0, icon: 'mdi-hand-wave-outline', color: 'primary' },
  { label: '平均处理用时', value: durationText(win.value.decide_minutes), icon: 'mdi-timer-outline', color: 'info' },
  { label: '入库率', value: doneRate.value, icon: 'mdi-filmstrip-box-multiple', color: 'success' },
  {
    label: '求片人', value: stats.value?.people.requesters ?? 0, icon: 'mdi-account-group-outline', color: 'warning',
    note: stats.value?.people.applying ? `${stats.value.people.applying} 人申请中` : '',
  },
]);

// 读取统计：带上已有数据的版本，没变化时服务端只回“没变”；静默失败时保留上一次的数据。
async function load() {
  try {
    const since = stats.value?.tag;
    const { data } = await call(props.api, 'get', `${pluginBase(props.pluginId)}/stats`, since ? { since } : {});
    if (!data?.unchanged) stats.value = data;
    error.value = '';
  } catch (failure) {
    if (!stats.value) error.value = failure.message;
  }
}

// autoRefresh 为假时（例如工作台切到了别的页签）不刷新，重新可见时立即读一次
watch(() => props.refreshKey, () => props.autoRefresh && load());
watch(() => props.autoRefresh, visible => visible && load());
onMounted(() => {
  stylesReady().then(() => (styled.value = true));
  load();
  timer = setInterval(() => props.autoRefresh && document.visibilityState === 'visible' && load(), 30000);
});
onBeforeUnmount(() => clearInterval(timer));

return (_ctx, _cache) => {
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VSkeletonLoader = _resolveComponent("VSkeletonLoader");
  const _component_VIcon = _resolveComponent("VIcon");
  const _component_VSpacer = _resolveComponent("VSpacer");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VAvatar = _resolveComponent("VAvatar");

  return (error.value)
    ? (_openBlock(), _createBlock(_component_VAlert, {
        key: 0,
        type: "error",
        variant: "tonal",
        density: "compact",
        text: error.value
      }, null, 8, ["text"]))
    : (!stats.value || !styled.value)
      ? (_openBlock(), _createBlock(_component_VSkeletonLoader, {
          key: 1,
          type: "heading, paragraph"
        }))
      : (_openBlock(), _createElementBlock("div", {
          key: 2,
          class: _normalizeClass(["mr-dash", { 'mr-dash--compact': __props.compact }])
        }, [
          _createElementVNode("div", _hoisted_1, [
            _createElementVNode("div", {
              class: "mr-hero__backdrop",
              style: _normalizeStyle(stats.value.latest ? { backgroundImage: `url(${_unref(posterUrl)(stats.value.latest.media.poster)})` } : {})
            }, null, 4),
            _createElementVNode("div", _hoisted_2, [
              _createElementVNode("p", _hoisted_3, _toDisplayString(headline.value), 1),
              _createElementVNode("p", _hoisted_4, _toDisplayString(subline.value), 1),
              _createVNode(Pipeline, {
                stages: stats.value.stages,
                "on-dark": "",
                class: "mr-hero__pipeline",
                onPick: _cache[0] || (_cache[0] = stage => emit('open', stage))
              }, null, 8, ["stages"])
            ]),
            (stats.value.latest && !__props.compact)
              ? (_openBlock(), _createElementBlock("button", {
                  key: 0,
                  type: "button",
                  class: "mr-hero__latest",
                  onClick: _cache[1] || (_cache[1] = $event => (emit('open', stats.value.latest.stage, stats.value.latest.id)))
                }, [
                  _createElementVNode("img", {
                    src: _unref(posterUrl)(stats.value.latest.media.poster),
                    alt: stats.value.latest.label
                  }, null, 8, _hoisted_5),
                  _createElementVNode("span", null, [
                    _cache[3] || (_cache[3] = _createTextVNode(" 最新求片 ", -1)),
                    _createElementVNode("strong", null, _toDisplayString(stats.value.latest.media.title), 1),
                    _createTextVNode(" " + _toDisplayString(_unref(names)(stats.value.latest)) + "，" + _toDisplayString(_unref(timeAgo)(stats.value.latest.created)), 1)
                  ])
                ]))
              : _createCommentVNode("", true)
          ]),
          _createElementVNode("dl", _hoisted_6, [
            (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(tiles.value, (tile) => {
              return (_openBlock(), _createElementBlock("div", {
                key: tile.label,
                class: "mr-tile mr-panel"
              }, [
                _createElementVNode("dt", null, [
                  _createVNode(_component_VIcon, {
                    icon: tile.icon,
                    size: "16",
                    color: tile.color
                  }, null, 8, ["icon", "color"]),
                  _createTextVNode(" " + _toDisplayString(tile.label), 1)
                ]),
                _createElementVNode("dd", null, _toDisplayString(tile.value), 1),
                (tile.note)
                  ? (_openBlock(), _createElementBlock("small", _hoisted_7, _toDisplayString(tile.note), 1))
                  : _createCommentVNode("", true)
              ]))
            }), 128))
          ]),
          _createElementVNode("section", _hoisted_8, [
            _createElementVNode("header", null, [
              _cache[5] || (_cache[5] = _createElementVNode("h3", null, "等你处理", -1)),
              (shelf.value.length)
                ? (_openBlock(), _createElementBlock("span", _hoisted_9, _toDisplayString(stats.value.waiting_total), 1))
                : _createCommentVNode("", true),
              _createVNode(_component_VSpacer),
              (shelf.value.length)
                ? (_openBlock(), _createBlock(_component_VBtn, {
                    key: 1,
                    variant: "text",
                    size: "small",
                    color: "primary",
                    density: "comfortable",
                    onClick: _cache[2] || (_cache[2] = $event => (emit('open', 'todo')))
                  }, {
                    default: _withCtx(() => [...(_cache[4] || (_cache[4] = [
                      _createTextVNode("全部处理", -1)
                    ]))]),
                    _: 1
                  }))
                : _createCommentVNode("", true)
            ]),
            (!shelf.value.length)
              ? (_openBlock(), _createElementBlock("div", _hoisted_10, [
                  _createVNode(_component_VIcon, {
                    icon: "mdi-check-circle-outline",
                    size: "28",
                    color: "success"
                  }),
                  _cache[6] || (_cache[6] = _createElementVNode("span", null, "都处理完了，新的求片会出现在这里", -1))
                ]))
              : (_openBlock(), _createElementBlock("div", _hoisted_11, [
                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(shelf.value, (item) => {
                    return (_openBlock(), _createElementBlock("button", {
                      key: item.id,
                      type: "button",
                      class: "mr-poster",
                      onClick: $event => (emit('open', item.stage, item.id))
                    }, [
                      _createElementVNode("span", _hoisted_13, [
                        (item.media.poster)
                          ? (_openBlock(), _createElementBlock("img", {
                              key: 0,
                              src: _unref(posterUrl)(item.media.poster),
                              alt: item.label,
                              loading: "lazy"
                            }, null, 8, _hoisted_14))
                          : (_openBlock(), _createBlock(_component_VIcon, {
                              key: 1,
                              icon: "mdi-movie-open-outline",
                              size: "20"
                            }))
                      ]),
                      _createElementVNode("span", _hoisted_15, [
                        _createElementVNode("span", _hoisted_16, _toDisplayString(item.label), 1),
                        _createElementVNode("span", _hoisted_17, _toDisplayString(_unref(names)(item)) + "，" + _toDisplayString(_unref(timeAgo)(item.created)), 1),
                        _createElementVNode("span", {
                          class: _normalizeClass(["mr-poster__state", `text-${_unref(stageMeta)[item.stage].color}`])
                        }, _toDisplayString(item.short_label), 3)
                      ])
                    ], 8, _hoisted_12))
                  }), 128))
                ]))
          ]),
          (!__props.compact)
            ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                _createElementVNode("section", _hoisted_18, [
                  _createElementVNode("header", null, [
                    _cache[7] || (_cache[7] = _createElementVNode("h3", null, "近两周求片", -1)),
                    _createVNode(_component_VSpacer),
                    _createElementVNode("span", _hoisted_19, "共 " + _toDisplayString(dailyTotal.value) + " 次", 1)
                  ]),
                  _createElementVNode("div", {
                    class: "mr-bars",
                    role: "img",
                    "aria-label": `近两周共 ${dailyTotal.value} 次求片`
                  }, [
                    (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(stats.value.daily, (day) => {
                      return (_openBlock(), _createElementBlock("div", {
                        key: day.day,
                        class: "mr-bars__col",
                        title: `${day.label}：${day.count} 次`
                      }, [
                        (day.count)
                          ? (_openBlock(), _createElementBlock("span", _hoisted_22, _toDisplayString(day.count), 1))
                          : _createCommentVNode("", true),
                        _createElementVNode("span", {
                          class: _normalizeClass(["mr-bars__bar", { 'is-zero': !day.count }]),
                          style: _normalizeStyle({ height: `${Math.max(day.count / maxDaily.value, 0.04) * 100}%` })
                        }, null, 6)
                      ], 8, _hoisted_21))
                    }), 128))
                  ], 8, _hoisted_20),
                  _createElementVNode("div", _hoisted_23, [
                    _createElementVNode("span", null, _toDisplayString(stats.value.daily[0]?.label), 1),
                    _cache[8] || (_cache[8] = _createElementVNode("span", null, "今天", -1))
                  ])
                ]),
                _createElementVNode("section", _hoisted_24, [
                  _cache[10] || (_cache[10] = _createElementVNode("header", null, [
                    _createElementVNode("h3", null, "最近动态")
                  ], -1)),
                  (!feed.value.length)
                    ? (_openBlock(), _createElementBlock("div", _hoisted_25, [
                        _createVNode(_component_VIcon, {
                          icon: "mdi-timeline-clock-outline",
                          size: "28"
                        }),
                        _cache[9] || (_cache[9] = _createElementVNode("span", null, "求片、审批、下载、入库都会记在这里", -1))
                      ]))
                    : (_openBlock(), _createElementBlock("ol", _hoisted_26, [
                        (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(feed.value, (item, i) => {
                          return (_openBlock(), _createElementBlock("li", { key: i }, [
                            _createVNode(_component_VIcon, {
                              icon: item.icon,
                              size: "16",
                              class: "mr-feed__icon"
                            }, null, 8, ["icon"]),
                            _createElementVNode("p", null, [
                              (item.actor)
                                ? (_openBlock(), _createElementBlock("strong", _hoisted_27, _toDisplayString(item.actor), 1))
                                : _createCommentVNode("", true),
                              _createTextVNode(" " + _toDisplayString(item.action), 1),
                              (item.title)
                                ? (_openBlock(), _createElementBlock("span", _hoisted_28, "《" + _toDisplayString(item.title) + "》", 1))
                                : _createCommentVNode("", true)
                            ]),
                            _createElementVNode("time", {
                              title: _unref(formatTime)(item.ts)
                            }, _toDisplayString(_unref(timeAgo)(item.ts)), 9, _hoisted_29)
                          ]))
                        }), 128))
                      ]))
                ]),
                _createElementVNode("section", _hoisted_30, [
                  _createElementVNode("header", null, [
                    _cache[11] || (_cache[11] = _createElementVNode("h3", null, "谁求得最多", -1)),
                    _createVNode(_component_VSpacer),
                    _createElementVNode("span", _hoisted_31, "近 " + _toDisplayString(win.value.days) + " 天", 1)
                  ]),
                  (!stats.value.ranking.length)
                    ? (_openBlock(), _createElementBlock("div", _hoisted_32, [
                        _createVNode(_component_VIcon, {
                          icon: "mdi-account-star-outline",
                          size: "28"
                        }),
                        _cache[12] || (_cache[12] = _createElementVNode("span", null, "还没有人求片", -1))
                      ]))
                    : (_openBlock(), _createElementBlock("ol", _hoisted_33, [
                        (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(stats.value.ranking, (person, i) => {
                          return (_openBlock(), _createElementBlock("li", {
                            key: person.key
                          }, [
                            _createVNode(_component_VAvatar, {
                              size: "28",
                              color: "primary",
                              variant: "tonal",
                              class: "mr-ranking__avatar"
                            }, {
                              default: _withCtx(() => [
                                _createTextVNode(_toDisplayString(_unref(initial)(person.name)), 1)
                              ]),
                              _: 2
                            }, 1024),
                            _createElementVNode("span", _hoisted_34, _toDisplayString(person.name), 1),
                            _createElementVNode("span", _hoisted_35, [
                              _createElementVNode("span", {
                                style: _normalizeStyle({ width: `${(person.count / stats.value.ranking[0].count) * 100}%` }),
                                class: _normalizeClass({ 'is-first': i === 0 })
                              }, null, 6)
                            ]),
                            _createElementVNode("span", _hoisted_36, _toDisplayString(person.count) + " 次", 1)
                          ]))
                        }), 128))
                      ]))
                ])
              ], 64))
            : _createCommentVNode("", true)
        ], 2))
}
}

};
const StatusPanel = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-70fac346"]]);

export { Pipeline as P, StatusPanel as S };
