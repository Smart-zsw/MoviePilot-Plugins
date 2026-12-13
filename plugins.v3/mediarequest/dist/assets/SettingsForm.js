import { importShared } from './__federation_fn_import.js';
import { _ as _export_sfc, a as pluginBase, c as call, d as clone, j as unwrap, Q as QUIET } from './_plugin-vue_export-helper.js';

const {resolveComponent:_resolveComponent,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementVNode:_createElementVNode,createVNode:_createVNode,renderList:_renderList,Fragment:_Fragment,createElementBlock:_createElementBlock,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,withModifiers:_withModifiers} = await importShared('vue');


const _hoisted_1 = { class: "mr-group" };
const _hoisted_2 = { class: "mr-setting" };
const _hoisted_3 = { class: "mr-setting" };
const _hoisted_4 = { class: "mr-setting" };
const _hoisted_5 = { class: "mr-setting" };
const _hoisted_6 = { class: "mr-group" };
const _hoisted_7 = { class: "mr-group mr-group--wide" };
const _hoisted_8 = { class: "mr-hint" };
const _hoisted_9 = { class: "mr-switches" };
const _hoisted_10 = { class: "mr-form__actions" };

const {computed,onMounted,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'SettingsForm',
  props: {
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  // 在插件设置弹窗里时由宿主保存（emit submit）；在工作台里自己调用 MoviePilot 的保存接口
  hostSaves: { type: Boolean, default: false },
},
  emits: ['saved', 'notify', 'submit'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const strangerItems = [
  { title: '可以申请求片权限', value: 'apply' },
  { title: '忽略', value: 'ignore' },
];

const config = ref(null);
const meta = ref({ numbers: {}, notices: {} });  // 名称、范围与通知类型来自后端，和后端校验同一份定义
const saving = ref(false);
// 每个整数项在页面上的单位与说明；名称和范围取后端的
const limitText = {
  daily_limit: ['次', '0 为不限，管理员不受限'],
  pending_limit: ['条', '超过后要等处理完再求，0 为不限'],
  expire_days: ['天', '超过没处理自动过期并告诉求片人'],
  keep_days: ['天', '已结束的请求保留多久'],
  page_size: ['条', '在聊天里挑资源时一页列几条'],
};
const limits = computed(() =>
  Object.entries(meta.value.numbers).map(([key, { label, low, high }]) => {
    const [unit, hint] = limitText[key] || ['', ''];
    return { key, label, unit, min: low, max: high, hint: `${low}～${high} ${unit}，${hint}` }
  }),
);
const loadError = ref('');
const saveError = ref('');
const base = computed(() => pluginBase(props.pluginId));

// 读取当前设置。
async function load() {
  try {
    const { data } = await call(props.api, 'get', `${base.value}/config`);
    config.value = data.config;
    meta.value = data.meta;
  } catch (error) {
    loadError.value = error.message;
  }
}

// 保存设置：先由插件校验并规范化，再交给 MoviePilot 的标准保存接口。
// 只有走宿主的保存，启用或停用时才会同时打开或关闭事件处理、定时任务和侧边栏入口。
async function save() {
  saving.value = true;
  try {
    const { data } = await call(props.api, 'post', `${base.value}/config/check`, { config: clone(config.value) });
    saveError.value = '';
    if (props.hostSaves) {
      config.value = data;
      emit('submit', data);  // 宿主的设置弹窗负责保存、提示结果并刷新侧边栏
      return
    }
    unwrap(await props.api.put(`plugin/${props.pluginId}`, data, QUIET));
    config.value = data;
    emit('notify', '设置已保存', 'success');
    emit('saved');
  } catch (error) {
    saveError.value = error.message;  // 显示在保存按钮旁，不另弹提示
  } finally {
    saving.value = false;
  }
}

onMounted(load);

return (_ctx, _cache) => {
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VSkeletonLoader = _resolveComponent("VSkeletonLoader");
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VForm = _resolveComponent("VForm");

  return (loadError.value)
    ? (_openBlock(), _createBlock(_component_VAlert, {
        key: 0,
        type: "error",
        variant: "tonal",
        density: "compact",
        text: loadError.value
      }, null, 8, ["text"]))
    : (!config.value)
      ? (_openBlock(), _createBlock(_component_VSkeletonLoader, {
          key: 1,
          type: "article"
        }))
      : (_openBlock(), _createBlock(_component_VForm, {
          key: 2,
          class: "mr-form",
          onSubmit: _withModifiers(save, ["prevent"])
        }, {
          default: _withCtx(() => [
            _createElementVNode("section", _hoisted_1, [
              _cache[8] || (_cache[8] = _createElementVNode("h3", { class: "mr-heading" }, "基本", -1)),
              _createElementVNode("div", _hoisted_2, [
                _cache[4] || (_cache[4] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "启用插件"),
                  _createElementVNode("span", null, "关闭后机器人里的求片指令不再响应")
                ], -1)),
                _createVNode(_component_VSwitch, {
                  modelValue: config.value.enabled,
                  "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((config.value.enabled) = $event)),
                  color: "primary",
                  inset: "",
                  "hide-details": "",
                  density: "compact"
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_3, [
                _cache[5] || (_cache[5] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "指令前缀"),
                  _createElementVNode("span", null, "以标点或符号开头，不能用 /，例如 #")
                ], -1)),
                _createVNode(_component_VTextField, {
                  modelValue: config.value.prefix,
                  "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((config.value.prefix) = $event)),
                  density: "compact",
                  "hide-details": "",
                  class: "mr-setting__short"
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_4, [
                _cache[6] || (_cache[6] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "陌生人求片"),
                  _createElementVNode("span", null, "不在求片人名单里的人第一次发求片指令时")
                ], -1)),
                _createVNode(_component_VSelect, {
                  modelValue: config.value.stranger,
                  "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((config.value.stranger) = $event)),
                  items: strangerItems,
                  density: "compact",
                  "hide-details": "",
                  class: "mr-setting__select"
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_5, [
                _cache[7] || (_cache[7] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "对话同步到其他渠道"),
                  _createElementVNode("span", null, "你在一个渠道里发的指令和收到的回复，也发到其他启用的渠道")
                ], -1)),
                _createVNode(_component_VSwitch, {
                  modelValue: config.value.sync_chat,
                  "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((config.value.sync_chat) = $event)),
                  color: "primary",
                  inset: "",
                  "hide-details": "",
                  density: "compact"
                }, null, 8, ["modelValue"])
              ])
            ]),
            _createElementVNode("section", _hoisted_6, [
              _cache[9] || (_cache[9] = _createElementVNode("h3", { class: "mr-heading" }, "限额与保留", -1)),
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(limits.value, (item) => {
                return (_openBlock(), _createElementBlock("div", {
                  key: item.key,
                  class: "mr-setting"
                }, [
                  _createElementVNode("div", null, [
                    _createElementVNode("strong", null, _toDisplayString(item.label), 1),
                    _createElementVNode("span", null, _toDisplayString(item.hint), 1)
                  ]),
                  _createVNode(_component_VTextField, {
                    modelValue: config.value[item.key],
                    "onUpdate:modelValue": $event => ((config.value[item.key]) = $event),
                    modelModifiers: { number: true },
                    type: "number",
                    min: item.min,
                    max: item.max,
                    step: "1",
                    suffix: item.unit,
                    density: "compact",
                    "hide-details": "",
                    class: "mr-setting__short"
                  }, null, 8, ["modelValue", "onUpdate:modelValue", "min", "max", "suffix"])
                ]))
              }), 128))
            ]),
            _createElementVNode("section", _hoisted_7, [
              _cache[10] || (_cache[10] = _createElementVNode("h3", { class: "mr-heading" }, "求片人通知默认值", -1)),
              _createElementVNode("p", _hoisted_8, "没改过通知设置的人用这里的值；求片人可以在机器人里发“" + _toDisplayString(config.value.prefix) + "通知”自己开关。", 1),
              _createElementVNode("div", _hoisted_9, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(meta.value.notices, (label, key) => {
                  return (_openBlock(), _createElementBlock("label", {
                    key: key,
                    class: "mr-switches__item"
                  }, [
                    _createElementVNode("span", null, _toDisplayString(label), 1),
                    _createVNode(_component_VSwitch, {
                      modelValue: config.value[`notice_${key}`],
                      "onUpdate:modelValue": $event => ((config.value[`notice_${key}`]) = $event),
                      color: "primary",
                      inset: "",
                      "hide-details": "",
                      density: "compact"
                    }, null, 8, ["modelValue", "onUpdate:modelValue"])
                  ]))
                }), 128))
              ])
            ]),
            (saveError.value)
              ? (_openBlock(), _createBlock(_component_VAlert, {
                  key: 0,
                  type: "error",
                  variant: "tonal",
                  density: "compact",
                  class: "mr-form__error",
                  text: saveError.value
                }, null, 8, ["text"]))
              : _createCommentVNode("", true),
            _createElementVNode("div", _hoisted_10, [
              _createVNode(_component_VBtn, {
                type: "submit",
                color: "primary",
                loading: saving.value,
                "prepend-icon": "mdi-content-save"
              }, {
                default: _withCtx(() => [...(_cache[11] || (_cache[11] = [
                  _createTextVNode("保存设置", -1)
                ]))]),
                _: 1
              }, 8, ["loading"])
            ])
          ]),
          _: 1
        }))
}
}

};
const SettingsForm = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-db34f492"]]);

export { SettingsForm as S };
