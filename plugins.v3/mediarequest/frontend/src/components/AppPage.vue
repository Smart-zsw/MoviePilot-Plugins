<script setup>
import Workbench from './Workbench.vue'

defineProps({
  api: { type: Object, default: () => ({}) },
  navKey: { type: String, default: 'main' },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
})
</script>

<template>
  <div class="pa-4 pa-md-6">
    <Workbench :api="api" :plugin-id="pluginId" :host-sdk="hostSdk" />
  </div>
</template>
