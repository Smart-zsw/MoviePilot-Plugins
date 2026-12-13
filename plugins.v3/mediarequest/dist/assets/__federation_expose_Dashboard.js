import { importShared } from './__federation_fn_import.js';
import { u as useHost } from './_plugin-vue_export-helper.js';
import { S as StatusPanel } from './StatusPanel.js';

const {unref:_unref,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "pa-4" };

// 宿主允许刷新（首页可见）时状态面板每 30 秒自己刷新，回到首页时立即重读一次。
// 宿主还会传入本插件用不到的属性（sourcePluginId 等），不往根元素上落

const _sfc_main = /*@__PURE__*/Object.assign({ inheritAttrs: false }, {
  __name: 'Dashboard',
  props: {
  api: { type: Object, default: () => ({}) },
  config: { type: Object, default: () => ({}) },
  allowRefresh: { type: Boolean, default: true },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
},
  setup(__props) {


const props = __props;
const host = useHost(props);

return (_ctx, _cache) => {
  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(StatusPanel, {
      api: __props.api,
      "plugin-id": __props.pluginId,
      compact: "",
      "auto-refresh": __props.allowRefresh,
      onOpen: _cache[0] || (_cache[0] = (stage, rid) => _unref(host).openWorkbench(__props.pluginId, stage, rid))
    }, null, 8, ["api", "plugin-id", "auto-refresh"])
  ]))
}
}

});

export { _sfc_main as default };
