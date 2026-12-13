<script setup>
import { onMounted } from 'vue'
import { useHost } from '../utils'
import SettingsForm from './SettingsForm.vue'

// 宿主还会传入本插件用不到的属性（sourcePluginId 等），不往根元素上落
defineOptions({ inheritAttrs: false })
const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
})
const emit = defineEmits(['layout', 'close', 'save'])
const host = useHost(props)

onMounted(() => emit('layout', { maxWidth: '64rem' }))
</script>

<template>
  <VCard>
    <VCardItem>
      <VCardTitle>求片审批 · 设置</VCardTitle>
      <VCardSubtitle>请求处理、管理员、求片人和资源规则在左侧导航“订阅 → 求片审批”页面里管理。</VCardSubtitle>
      <template #append>
        <VBtn icon="mdi-close" variant="text" aria-label="关闭" @click="emit('close')" />
      </template>
    </VCardItem>
    <VCardText>
      <SettingsForm :api="api" :plugin-id="pluginId" host-saves @notify="host.notify" @submit="config => emit('save', config)" />
    </VCardText>
  </VCard>
</template>
