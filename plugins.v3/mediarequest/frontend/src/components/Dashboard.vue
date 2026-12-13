<script setup>
import { useHost } from '../utils'
import StatusPanel from './StatusPanel.vue'

// 宿主允许刷新（首页可见）时状态面板每 30 秒自己刷新，回到首页时立即重读一次。
// 宿主还会传入本插件用不到的属性（sourcePluginId 等），不往根元素上落
defineOptions({ inheritAttrs: false })
const props = defineProps({
  api: { type: Object, default: () => ({}) },
  config: { type: Object, default: () => ({}) },
  allowRefresh: { type: Boolean, default: true },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
})
const host = useHost(props)
</script>

<template>
  <div class="pa-4">
    <StatusPanel :api="api" :plugin-id="pluginId" compact :auto-refresh="allowRefresh" @open="(stage, rid) => host.openWorkbench(pluginId, stage, rid)" />
  </div>
</template>
