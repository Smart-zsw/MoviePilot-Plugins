<script setup>
import { computed, onMounted, ref } from 'vue'
import { QUIET, call, clone, pluginBase, unwrap } from '../utils'

const props = defineProps({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  // 在插件设置弹窗里时由宿主保存（emit submit）；在工作台里自己调用 MoviePilot 的保存接口
  hostSaves: { type: Boolean, default: false },
})
const emit = defineEmits(['saved', 'notify', 'submit'])

const strangerItems = [
  { title: '可以申请求片权限', value: 'apply' },
  { title: '忽略', value: 'ignore' },
]

const config = ref(null)
const meta = ref({ numbers: {}, notices: {} })  // 名称、范围与通知类型来自后端，和后端校验同一份定义
const saving = ref(false)
// 每个整数项在页面上的单位与说明；名称和范围取后端的
const limitText = {
  daily_limit: ['次', '0 为不限，管理员不受限'],
  pending_limit: ['条', '超过后要等处理完再求，0 为不限'],
  expire_days: ['天', '超过没处理自动过期并告诉求片人'],
  keep_days: ['天', '已结束的请求保留多久'],
  page_size: ['条', '在聊天里挑资源时一页列几条'],
}
const limits = computed(() =>
  Object.entries(meta.value.numbers).map(([key, { label, low, high }]) => {
    const [unit, hint] = limitText[key] || ['', '']
    return { key, label, unit, min: low, max: high, hint: `${low}～${high} ${unit}，${hint}` }
  }),
)
const loadError = ref('')
const saveError = ref('')
const base = computed(() => pluginBase(props.pluginId))

// 读取当前设置。
async function load() {
  try {
    const { data } = await call(props.api, 'get', `${base.value}/config`)
    config.value = data.config
    meta.value = data.meta
  } catch (error) {
    loadError.value = error.message
  }
}

// 保存设置：先由插件校验并规范化，再交给 MoviePilot 的标准保存接口。
// 只有走宿主的保存，启用或停用时才会同时打开或关闭事件处理、定时任务和侧边栏入口。
async function save() {
  saving.value = true
  try {
    const { data } = await call(props.api, 'post', `${base.value}/config/check`, { config: clone(config.value) })
    saveError.value = ''
    if (props.hostSaves) {
      config.value = data
      emit('submit', data)  // 宿主的设置弹窗负责保存、提示结果并刷新侧边栏
      return
    }
    unwrap(await props.api.put(`plugin/${props.pluginId}`, data, QUIET))
    config.value = data
    emit('notify', '设置已保存', 'success')
    emit('saved')
  } catch (error) {
    saveError.value = error.message  // 显示在保存按钮旁，不另弹提示
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <VAlert v-if="loadError" type="error" variant="tonal" density="compact" :text="loadError" />
  <VSkeletonLoader v-else-if="!config" type="article" />
  <VForm v-else class="mr-form" @submit.prevent="save">
    <section class="mr-group">
      <h3 class="mr-heading">基本</h3>
      <div class="mr-setting">
        <div><strong>启用插件</strong><span>关闭后机器人里的求片指令不再响应</span></div>
        <VSwitch v-model="config.enabled" color="primary" inset hide-details density="compact" />
      </div>
      <div class="mr-setting">
        <div><strong>指令前缀</strong><span>以标点或符号开头，不能用 /，例如 #</span></div>
        <VTextField v-model="config.prefix" density="compact" hide-details class="mr-setting__short" />
      </div>
      <div class="mr-setting">
        <div><strong>陌生人求片</strong><span>不在求片人名单里的人第一次发求片指令时</span></div>
        <VSelect v-model="config.stranger" :items="strangerItems" density="compact" hide-details class="mr-setting__select" />
      </div>
      <div class="mr-setting">
        <div><strong>对话同步到其他渠道</strong><span>你在一个渠道里发的指令和收到的回复，也发到其他启用的渠道</span></div>
        <VSwitch v-model="config.sync_chat" color="primary" inset hide-details density="compact" />
      </div>
    </section>

    <section class="mr-group">
      <h3 class="mr-heading">限额与保留</h3>
      <div v-for="item in limits" :key="item.key" class="mr-setting">
        <div><strong>{{ item.label }}</strong><span>{{ item.hint }}</span></div>
        <VTextField v-model.number="config[item.key]" type="number" :min="item.min" :max="item.max" step="1" :suffix="item.unit" density="compact" hide-details class="mr-setting__short" />
      </div>
    </section>

    <section class="mr-group mr-group--wide">
      <h3 class="mr-heading">求片人通知默认值</h3>
      <p class="mr-hint">没改过通知设置的人用这里的值；求片人可以在机器人里发“{{ config.prefix }}通知”自己开关。</p>
      <div class="mr-switches">
        <label v-for="(label, key) in meta.notices" :key="key" class="mr-switches__item">
          <span>{{ label }}</span>
          <VSwitch v-model="config[`notice_${key}`]" color="primary" inset hide-details density="compact" />
        </label>
      </div>
    </section>

    <VAlert v-if="saveError" type="error" variant="tonal" density="compact" class="mr-form__error" :text="saveError" />
    <div class="mr-form__actions">
      <VBtn type="submit" color="primary" :loading="saving" prepend-icon="mdi-content-save">保存设置</VBtn>
    </div>
  </VForm>
</template>

<style scoped>
@import '../styles/common.css';
/* 宽度够放两栏（每栏至少 400px）时左右并排，否则单栏，说明文字不会被挤成好几行 */
.mr-form {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 400px), 1fr));
  gap: 24px 40px;
}
.mr-group--wide,
.mr-form__error,
.mr-form__actions {
  grid-column: 1 / -1;
}
.mr-group .mr-hint {
  margin-bottom: 8px;
}
.mr-setting {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  min-height: 52px;
  padding: 6px 0;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-setting > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.mr-setting strong {
  font-size: 0.875rem;
  font-weight: 500;
}
.mr-setting span {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-setting .v-switch {
  flex: none;
}
.mr-setting__short {
  flex: none;
  width: 132px;
}
.mr-setting__select {
  flex: none;
  width: 196px;
}
.mr-switches {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 0 32px;
}
.mr-switches__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 44px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  font-size: 0.875rem;
  cursor: pointer;
}
.mr-switches__item .v-switch {
  flex: none;
}
.mr-form__actions {
  display: flex;
  justify-content: flex-end;
}
</style>
