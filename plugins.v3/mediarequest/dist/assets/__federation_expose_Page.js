import { importShared } from './__federation_fn_import.js';
import { u as useHost } from './_plugin-vue_export-helper.js';
import { S as StatusPanel } from './StatusPanel.js';

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock} = await importShared('vue');

// pluginId、hostSdk 由宿主传入；插件分身有自己的 ID，跳转要去分身自己的工作台
// 宿主还会传入本插件用不到的属性（sourcePluginId 等），不往根元素上落

const _sfc_main = /*@__PURE__*/Object.assign({ inheritAttrs: false }, {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
},
  emits: ['close'],
  setup(__props, { emit: __emit }) {


const props = __props;
const emit = __emit;
const host = useHost(props);

// 从状态面板跳到工作台：先关掉插件对话框再切换页面。
function open(stage, rid) {
  emit('close');
  host.openWorkbench(props.pluginId, stage, rid);
}

return (_ctx, _cache) => {
  const _component_VIcon = _resolveComponent("VIcon");
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VCardItem = _resolveComponent("VCardItem");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCard = _resolveComponent("VCard");

  return (_openBlock(), _createBlock(_component_VCard, null, {
    default: _withCtx(() => [
      _createVNode(_component_VCardItem, { class: "pb-2" }, {
        append: _withCtx(() => [
          _createVNode(_component_VBtn, {
            color: "primary",
            variant: "flat",
            "prepend-icon": "mdi-open-in-app",
            class: "me-2",
            onClick: _cache[0] || (_cache[0] = $event => (open()))
          }, {
            default: _withCtx(() => [...(_cache[3] || (_cache[3] = [
              _createTextVNode("打开审批工作台", -1)
            ]))]),
            _: 1
          }),
          _createVNode(_component_VBtn, {
            icon: "mdi-close",
            variant: "text",
            "aria-label": "关闭",
            onClick: _cache[1] || (_cache[1] = $event => (emit('close')))
          })
        ]),
        default: _withCtx(() => [
          _createVNode(_component_VCardTitle, { class: "d-flex align-center ga-2" }, {
            default: _withCtx(() => [
              _createVNode(_component_VIcon, {
                icon: "mdi-movie-check-outline",
                color: "primary"
              }),
              _cache[2] || (_cache[2] = _createTextVNode(" 求片审批 ", -1))
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VCardText, { class: "pt-4" }, {
        default: _withCtx(() => [
          _createVNode(StatusPanel, {
            api: __props.api,
            "plugin-id": __props.pluginId,
            onOpen: open
          }, null, 8, ["api", "plugin-id"])
        ]),
        _: 1
      })
    ]),
    _: 1
  }))
}
}

});

export { _sfc_main as default };
