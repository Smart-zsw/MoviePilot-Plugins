<script setup>
import { computed } from 'vue'
import { stageMeta } from '../utils'

const props = defineProps({
  stages: { type: Array, default: () => [] },
  // 选中的阶段；空字符串为不筛选。interactive 为假时只展示
  modelValue: { type: String, default: '' },
  interactive: { type: Boolean, default: false },
  // 放在深色横幅上时用浅色文字
  onDark: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue', 'pick'])

const total = computed(() => props.stages.reduce((sum, s) => sum + s.count, 0))

/** 每段的宽度权重：按数量占比，空的段也留出能放下文字的最小宽度。 */
const weight = stage => (total.value ? Math.max(stage.count / total.value, 0.12) : 1)

function pick(key) {
  if (!props.interactive) return emit('pick', key)
  emit('update:modelValue', props.modelValue === key ? '' : key)
}
// 选中的阶段；todo 表示所有等你处理的阶段（由后端在 stages 里标出）
const picked = key => props.modelValue === key || (props.modelValue === 'todo' && props.stages.some(s => s.key === key && s.todo))
</script>

<template>
  <div class="mr-pipeline" :class="{ 'mr-pipeline--dark': onDark }">
    <button
      v-for="stage in stages"
      :key="stage.key"
      type="button"
      class="mr-pipeline__stage"
      :class="[`text-${stageMeta[stage.key].color}`, { 'is-active': picked(stage.key), 'is-dim': modelValue && !picked(stage.key), 'is-empty': !stage.count }]"
      :style="{ flexGrow: weight(stage) }"
      :aria-pressed="interactive ? picked(stage.key) : undefined"
      @click="pick(stage.key)"
    >
      <span class="mr-pipeline__count">{{ stage.count }}</span>
      <span class="mr-pipeline__label">{{ stage.label }}</span>
      <span class="mr-pipeline__bar" />
    </button>
  </div>
</template>

<style scoped>
.mr-pipeline {
  display: flex;
  gap: 4px;
  min-width: 0;
}
.mr-pipeline__stage {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: baseline;
  column-gap: 8px;
  min-width: 72px;
  padding: 0;
  border: 0;
  background: none;
  text-align: start;
  cursor: pointer;
  color: inherit;
  transition: opacity 0.2s ease;
}
.mr-pipeline__stage:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 4px;
  border-radius: 4px;
}
.mr-pipeline__count {
  font-size: 1.25rem;
  font-weight: 600;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.mr-pipeline__label {
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  white-space: nowrap;
}
.mr-pipeline__bar {
  grid-column: 1 / -1;
  height: 6px;
  margin-top: 4px;
  border-radius: 2px;
  background: currentColor;
  opacity: 0.85;
}
.mr-pipeline__stage:first-child .mr-pipeline__bar {
  border-top-left-radius: 8px;
  border-bottom-left-radius: 8px;
}
.mr-pipeline__stage:last-child .mr-pipeline__bar {
  border-top-right-radius: 8px;
  border-bottom-right-radius: 8px;
}
.mr-pipeline__stage.is-empty .mr-pipeline__bar {
  opacity: 0.18;
}
.mr-pipeline__stage.is-empty .mr-pipeline__count {
  color: rgba(var(--v-theme-on-surface), var(--v-disabled-opacity));
}
.mr-pipeline__stage.is-dim {
  opacity: 0.35;
}
.mr-pipeline__stage.is-active .mr-pipeline__bar {
  opacity: 1;
  box-shadow: 0 0 0 2px rgb(var(--v-theme-surface)), 0 0 0 4px currentColor;
}
.mr-pipeline--dark .mr-pipeline__label {
  color: rgba(255, 255, 255, 0.72);
}
.mr-pipeline--dark .mr-pipeline__stage.is-empty .mr-pipeline__count {
  color: rgba(255, 255, 255, 0.4);
}
.mr-pipeline--dark .mr-pipeline__stage.is-empty .mr-pipeline__bar {
  background: #fff;
  opacity: 0.16;
}
.mr-pipeline--dark .mr-pipeline__stage:not(.is-empty) .mr-pipeline__count {
  color: #fff;
}
@media (max-width: 600px) {
  .mr-pipeline__stage {
    grid-template-columns: 1fr;
    min-width: 0;
  }
  .mr-pipeline__label {
    overflow: hidden;
    text-overflow: ellipsis;
  }
}
@media (prefers-reduced-motion: reduce) {
  .mr-pipeline__stage {
    transition: none;
  }
}
</style>
