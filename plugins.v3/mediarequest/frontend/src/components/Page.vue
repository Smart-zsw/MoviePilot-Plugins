<script setup>
import { useHost } from '../utils'
import StatusPanel from './StatusPanel.vue'

// pluginId、hostSdk 由宿主传入；插件分身有自己的 ID，跳转要去分身自己的工作台
// 宿主还会传入本插件用不到的属性（sourcePluginId 等），不往根元素上落
defineOptions({ inheritAttrs: false })
const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
})
const emit = defineEmits(['close'])
const host = useHost(props)

// 从状态面板跳到工作台：先关掉插件对话框再切换页面。
function open(stage, rid) {
  emit('close')
  host.openWorkbench(props.pluginId, stage, rid)
}
</script>

<template>
  <VCard>
    <VCardItem class="pb-2">
      <VCardTitle class="d-flex align-center ga-2">
        <VIcon icon="mdi-movie-check-outline" color="primary" />
        求片审批
      </VCardTitle>
      <template #append>
        <VBtn color="primary" variant="flat" prepend-icon="mdi-open-in-app" class="me-2" @click="open()">打开审批工作台</VBtn>
        <VBtn icon="mdi-close" variant="text" aria-label="关闭" @click="emit('close')" />
      </template>
    </VCardItem>
    <VCardText class="pt-4">
      <StatusPanel :api="api" :plugin-id="pluginId" @open="open" />
    </VCardText>
  </VCard>
</template>
