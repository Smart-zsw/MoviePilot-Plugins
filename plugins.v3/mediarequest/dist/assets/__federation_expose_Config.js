import { importShared } from './__federation_fn_import.js';
import { u as useHost } from './_plugin-vue_export-helper.js';
import { S as SettingsForm } from './SettingsForm.js';

const {createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,unref:_unref,toDisplayString:_toDisplayString,openBlock:_openBlock,createBlock:_createBlock} = await importShared('vue');


const {onMounted} = await importShared('vue');


const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
},
  emits: ['layout', 'close'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;
const host = useHost(props);

onMounted(() => emit('layout', { maxWidth: '64rem' }));

return (_ctx, _cache) => {
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VCardSubtitle = _resolveComponent("VCardSubtitle");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VCardItem = _resolveComponent("VCardItem");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VSnackbar = _resolveComponent("VSnackbar");
  const _component_VCard = _resolveComponent("VCard");

  return (_openBlock(), _createBlock(_component_VCard, null, {
    default: _withCtx(() => [
      _createVNode(_component_VCardItem, null, {
        append: _withCtx(() => [
          _createVNode(_component_VBtn, {
            icon: "mdi-close",
            variant: "text",
            "aria-label": "关闭",
            onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
          })
        ]),
        default: _withCtx(() => [
          _createVNode(_component_VCardTitle, null, {
            default: _withCtx(() => [...(_cache[2] || (_cache[2] = [
              _createTextVNode("求片审批 · 设置", -1)
            ]))]),
            _: 1
          }),
          _createVNode(_component_VCardSubtitle, null, {
            default: _withCtx(() => [...(_cache[3] || (_cache[3] = [
              _createTextVNode("请求处理、管理员、求片人和资源规则在左侧导航“订阅 → 求片审批”页面里管理。", -1)
            ]))]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VCardText, null, {
        default: _withCtx(() => [
          _createVNode(SettingsForm, {
            api: __props.api,
            "plugin-id": __props.pluginId,
            onNotify: _unref(host).notify
          }, null, 8, ["api", "plugin-id", "onNotify"])
        ]),
        _: 1
      }),
      _createVNode(_component_VSnackbar, {
        modelValue: _unref(host).fallback.show,
        "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((_unref(host).fallback.show) = $event)),
        color: _unref(host).fallback.color,
        timeout: "3000",
        location: "top"
      }, {
        default: _withCtx(() => [
          _createTextVNode(_toDisplayString(_unref(host).fallback.text), 1)
        ]),
        _: 1
      }, 8, ["modelValue", "color"])
    ]),
    _: 1
  }))
}
}

};

export { _sfc_main as default };
