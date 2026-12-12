<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { call, clone, formatTime, initial, names, pluginBase, posterUrl, stageMeta, stylesReady, timeAgo, useHost } from '../utils'
import Pipeline from './Pipeline.vue'
import ResourceDialog from './ResourceDialog.vue'
import RuleEditor from './RuleEditor.vue'
import SettingsForm from './SettingsForm.vue'
import StatusPanel from './StatusPanel.vue'
import SubscribeDialog from './SubscribeDialog.vue'

const props = defineProps({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  hostSdk: { type: Object, default: null },
})
const host = useHost(props)

const base = computed(() => pluginBase(props.pluginId))
// 从状态面板或链接跳进来时带的 stage、rid
const query = new URLSearchParams((window.location.hash.split('?')[1] || ''))
const tab = ref(query.get('stage') || query.get('rid') ? 'requests' : 'overview')
const tabs = [
  { value: 'overview', label: '概览', icon: 'mdi-view-dashboard-outline' },
  { value: 'requests', label: '请求', icon: 'mdi-movie-search-outline' },
  { value: 'settings', label: '设置', icon: 'mdi-cog-outline' },
]
const stage = ref(query.get('stage') || '')
const focusId = ref(Number(query.get('rid')) || null)
const keyword = ref('')
const overview = ref(null)
const loadError = ref('')
const loading = ref(false)
const refreshKey = ref(0)
const ruleGroups = ref([])
const notify = host.notify

const resourceOpen = ref(false)
const subscribeOpen = ref(false)
const target = ref(null)
const personEdit = ref(null)
// 确认对话框（拒绝、结束跟踪、允许、改名、解除绑定、移除共用）：{title, text, field, hint, value, ok, color, run(value)}
const ask = ref(null)
const bindOpen = ref(false)
let bindTimer = null
const settingsView = ref('general')
const settingsNav = [
  { key: 'general', label: '常规', icon: 'mdi-tune-variant' },
  { key: 'owner', label: '管理员', icon: 'mdi-shield-account-outline' },
  { key: 'requesters', label: '求片人', icon: 'mdi-account-multiple-outline' },
  { key: 'rules', label: '资源规则', icon: 'mdi-sort-variant' },
]
// 常见消息渠道的图标，其他渠道用通用聊天图标
const channelIcons = { telegram: 'mdi-send', 微信: 'mdi-wechat', wechat: 'mdi-wechat', slack: 'mdi-slack', discord: 'mdi-discord', qq: 'mdi-qqchat' }
const channelIcon = name => channelIcons[(name || '').toLowerCase()] || 'mdi-message-text-outline'
const styled = ref(false)
let timer = null

const requests = computed(() => overview.value?.requests || [])
const stages = computed(() => overview.value?.stages || [])
const visible = computed(() => {
  const text = (keyword.value || '').trim().toLowerCase()  // 搜索框点清除时值是 null
  return requests.value.filter(r => {
    if (stage.value === 'todo' ? !r.todo : stage.value && r.stage !== stage.value) return false  // todo：所有等你处理的
    if (!text) return true
    return [r.label, names(r)].some(v => (v || '').toLowerCase().includes(text))
  })
})
const noticeTypes = computed(() => overview.value?.notice_types || {})
const todoCount = computed(() => overview.value?.counts.todo || 0)
const applying = computed(() => overview.value?.counts.applying || 0)

const stageLabel = key => stages.value.find(s => s.key === key)?.label || ''

// 请求的进度轨迹：求片、批准、下载或订阅、入库，依次对应流水线的前四个阶段
const steps = ['求片', '批准', '下载或订阅', '入库']
const stepOf = key => stages.value.findIndex(s => s.key === key)

// 读取请求、求片人、管理员等数据。静默刷新（轮询、操作之后）带上已有的数据版本，没变化时服务端只回“没变”，
// 不重新传输、也不重新渲染列表；手动刷新总是重取。几次读取同时进行时只采用最后发出的那次，晚到的旧数据不会覆盖新的。
let loadSeq = 0
async function load(silent = false) {
  const seq = ++loadSeq
  if (!silent) loading.value = true
  try {
    const since = silent ? overview.value?.tag : undefined
    const { data } = await call(props.api, 'get', `${base.value}/overview`, since ? { since } : {})
    if (seq !== loadSeq) return
    if (!data?.unchanged) overview.value = data
    loadError.value = ''
  } catch (error) {
    if (seq === loadSeq) loadError.value = error.message
  } finally {
    if (!silent) loading.value = false
  }
}

function refresh() {
  load()
  refreshKey.value++
}

// 订阅对话框需要 MoviePilot 的规则组，读取一次即可。
async function loadRuleGroups() {
  try {
    ruleGroups.value = (await call(props.api, 'get', `${base.value}/schemes`, { only: 'rule_groups' })).data.rule_groups || []
  } catch {
    ruleGroups.value = []
  }
}

/** 调用一个操作接口，成功后提示并刷新。 */
async function act(path, payload, done) {
  try {
    const { message } = await call(props.api, 'post', `${base.value}/${path}`, payload)
    notify(message || '已完成', 'success')
    if (done) done()
    load(true)
    refreshKey.value++
  } catch (error) {
    notify(error.message, 'error')
  }
}

// 状态面板里点了某个阶段或某条请求：切到请求列表并定位。
function openFromPanel(stageKey, rid) {
  stage.value = stageKey || ''
  focusId.value = rid || null
  keyword.value = ''
  tab.value = 'requests'
}

function openResources(request) {
  target.value = request
  resourceOpen.value = true
}

function openSubscribe(request) {
  target.value = request
  if (!ruleGroups.value.length) loadRuleGroups()
  subscribeOpen.value = true
}

const closeAsk = () => (ask.value = null)

// 确认对话框的按钮：请求进行中不重复提交（回车和点击可能连着触发）
async function runAsk() {
  const current = ask.value
  if (!current || current.busy) return
  current.busy = true
  try {
    await current.run(current.value)
  } finally {
    current.busy = false
  }
}

function askReject(request) {
  ask.value = { title: `拒绝 #${request.id} ${request.label}`, field: '原因（可不填，会告诉求片人）', value: '', ok: '拒绝', color: 'error',
    run: reason => act('reject', { rid: request.id, reason }, closeAsk) }
}

function askClose(request) {
  ask.value = { title: `结束 #${request.id}？`, text: '结束后不再跟踪这条请求的下载和订阅进度，也不再通知求片人。已建的订阅和下载不受影响。', ok: '结束',
    run: () => act('close', { rid: request.id }, closeAsk) }
}

function askAllow(person) {
  ask.value = { title: '允许求片', field: '备注名', hint: '求片记录和通知里显示的名字', value: person.name, ok: '允许',
    run: name => act('requester', { key: person.key, action: 'allow', name }, closeAsk) }
}

function askRename() {
  ask.value = { title: '管理员改名', field: '名字', value: overview.value.owner.name, ok: '保存',
    run: name => act('owner', { action: 'rename', name }, closeAsk) }
}

function askUnbind(account) {
  ask.value = { title: `解除绑定 ${account.source || account.channel} 的聊天账号？`, ok: '解除绑定', color: 'error',
    text: '解除后这个账号不能再回管理员指令；新求片照常按 MoviePilot 的通知设置发给你。',
    run: () => act('owner', { key: account.key, action: 'unbind' }, closeAsk) }
}

function askRemove(person) {
  ask.value = { title: `移除 ${person.name || person.code}？`, ok: '移除', color: 'error',
    text: '移除后此人再发求片会重新申请权限；历史求片记录保留。',
    run: () => act('requester', { key: person.key, action: 'remove' }, closeAsk) }
}

function editPerson(person) {
  personEdit.value = { key: person.key, name: person.name, code: person.code, notices: clone(person.notices) }
}

function savePerson() {
  const edit = personEdit.value
  act('requester', { key: edit.key, action: 'update', name: edit.name, notices: edit.notices }, () => (personEdit.value = null))
}

// 绑定对话框打开时没有有效的绑定码（过期或从没生成过）就生成一个；多次猜错锁定后要管理员自己点“换个绑定码”。
let renewing = false
async function ensureBindCode() {
  const bind = overview.value?.bind
  const valid = bind?.code && bind.expires > Date.now() / 1000
  if (!bindOpen.value || !bind || valid || bind.locked || renewing) return
  renewing = true
  try {
    await call(props.api, 'post', `${base.value}/bind`, {})
    await load(true)
  } catch (error) {
    notify(error.message, 'error')
  } finally {
    renewing = false
  }
}

// 绑定对话框打开时每 3 秒读一次；出现比打开时更晚的绑定时间（新账号或重新绑定的老账号）就提示并关闭。
watch(bindOpen, open => {
  clearInterval(bindTimer)
  if (!open) return
  ensureBindCode()
  const latest = () => Math.max(0, ...(overview.value?.owner.accounts || []).map(a => a.bound || 0))
  const before = latest()
  bindTimer = setInterval(async () => {
    await load(true)
    if (bindOpen.value && latest() > before) {
      const added = overview.value.owner.accounts.find(a => a.bound === latest())
      bindOpen.value = false  // 先关，避免下一次轮询在提示前又触发一遍
      notify(`已绑定 ${added.source || added.channel} 的聊天账号`, 'success')
    } else ensureBindCode()
  }, 3000)
})

// 从状态面板跳来定位某条请求时，列表渲染出来后滚动到那一行，只滚一次，之后刷新不再把页面拉回去。
let scrolledTo = null
watch([focusId, tab, styled, () => requests.value.length], async () => {
  if (!focusId.value || focusId.value === scrolledTo || tab.value !== 'requests') return
  await nextTick()
  const row = document.querySelector('.mr-row.is-focus')
  if (!row) return
  row.scrollIntoView({ block: 'center', behavior: 'smooth' })
  scrolledTo = focusId.value
})

// 复制：http 访问时浏览器不提供 navigator.clipboard，退回到选中文字再复制；都不行时提示手动复制。
async function copy(text) {
  try {
    if (window.isSecureContext && navigator.clipboard) {
      await navigator.clipboard.writeText(text)
    } else {
      const area = document.createElement('textarea')
      area.value = text
      area.setAttribute('readonly', '')
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      const done = document.execCommand('copy')
      area.remove()
      if (!done) throw new Error('copy')
    }
    notify('已复制', 'success')
  } catch {
    notify('复制失败，请手动选中这句话复制', 'error')
  }
}

onMounted(() => {
  stylesReady().then(() => (styled.value = true))
  load()
  timer = setInterval(() => document.visibilityState === 'visible' && load(true), 15000)
})
onBeforeUnmount(() => {
  clearInterval(timer)
  clearInterval(bindTimer)
})
</script>

<template>
  <VSkeletonLoader v-if="!styled" type="heading, divider, article" />
  <div v-else class="mr-bench">
    <header class="mr-bench__head">
      <div class="mr-bench__title">
        <VIcon icon="mdi-movie-check-outline" color="primary" size="22" />
        <h2>求片审批</h2>
      </div>
      <VTabs v-model="tab" color="primary" density="compact" show-arrows class="mr-bench__tabs">
        <VTab v-for="item in tabs" :key="item.value" :value="item.value" :prepend-icon="item.icon">
          {{ item.label }}
          <VBadge v-if="item.value === 'requests' && todoCount" :content="todoCount" color="warning" inline />
          <VBadge v-if="item.value === 'settings' && applying" :content="applying" color="error" inline />
        </VTab>
      </VTabs>
      <VSpacer />
      <VBtn icon="mdi-refresh" variant="text" density="comfortable" :loading="loading" aria-label="刷新" @click="refresh" />
    </header>

    <VAlert v-if="loadError" type="error" variant="tonal" density="compact" :text="loadError" class="mb-4" />

    <VWindow v-model="tab" class="mr-bench__body">
      <VWindowItem value="overview">
        <StatusPanel :api="api" :plugin-id="pluginId" :auto-refresh="tab === 'overview'" :refresh-key="refreshKey" @open="openFromPanel" />
      </VWindowItem>

      <VWindowItem value="requests">
        <VSkeletonLoader v-if="!overview" type="list-item-avatar-three-line@3" />
        <template v-else>
          <Pipeline v-model="stage" :stages="stages" interactive class="mr-requests__pipeline" />
          <div class="mr-toolbar">
            <VTextField
              v-model="keyword"
              placeholder="按片名或求片人查找"
              prepend-inner-icon="mdi-magnify"
              density="compact"
              variant="solo-filled"
              flat
              hide-details
              clearable
              class="mr-toolbar__search"
            />
            <span class="mr-toolbar__count">
              {{ stage === 'todo' ? '等你处理' : stage ? stageLabel(stage) : '全部' }} {{ visible.length }} 条
            </span>
            <VBtn v-if="stage || keyword" variant="text" size="small" @click="stage = ''; keyword = ''">显示全部</VBtn>
          </div>

          <div v-if="!visible.length" class="mr-blank">
            <VIcon icon="mdi-movie-open-outline" size="22" />
            <p v-if="!requests.length">还没有人求片。在消息机器人里发“{{ overview.prefix }}求片 片名”，请求就会出现在这里。</p>
            <p v-else>没有符合条件的请求。</p>
          </div>

          <div v-else class="mr-table mr-panel">
          <div class="mr-table__head" aria-hidden="true">
            <span />
            <span>片名与求片人</span>
            <span>进度</span>
            <span>处理情况</span>
            <span />
          </div>
          <ol class="mr-list">
            <li v-for="request in visible" :key="request.id" class="mr-row" :class="{ 'is-focus': request.id === focusId }">
              <div class="mr-row__poster">
                <img v-if="request.media.poster" :src="posterUrl(request.media.poster)" :alt="request.label" loading="lazy" />
                <VIcon v-else icon="mdi-movie-open-outline" />
              </div>

              <div class="mr-row__main">
                <div class="mr-row__title">
                  <h3>{{ request.label }}</h3>
                  <span class="mr-row__id">#{{ request.id }}</span>
                </div>
                <div class="mr-row__meta">
                  <span class="mr-tag">{{ request.media.type }}</span>
                  <span v-if="request.media.category" class="mr-tag">{{ request.media.category }}</span>
                  <span class="mr-people">
                    <VAvatar v-for="person in request.requesters.slice(0, 3)" :key="person.key" size="18" color="primary" variant="tonal" class="mr-people__avatar">
                      {{ initial(person.name) }}
                    </VAvatar>
                    {{ names(request) }}
                  </span>
                  <time :title="formatTime(request.created)">{{ timeAgo(request.created) }}</time>
                </div>
              </div>

              <div class="mr-row__progress">
                <div v-if="request.stage !== 'closed'" class="mr-progress" :style="{ '--track': `rgb(var(--v-theme-${stageMeta[request.stage].color}))` }">
                  <span class="mr-progress__label">{{ request.status_label }}</span>
                  <ol class="mr-track" :aria-label="`进度：第 ${stepOf(request.stage) + 1} 步，共 ${steps.length} 步`">
                    <li v-for="(step, i) in steps" :key="step" :title="step" :class="{ 'is-done': i < stepOf(request.stage), 'is-current': i === stepOf(request.stage) }">
                      <span class="mr-track__dot" />
                    </li>
                  </ol>
                </div>
                <span v-else class="mr-progress__label mr-progress__label--closed">{{ request.status_label }}</span>
              </div>

              <div class="mr-row__info">
                <span v-if="request.error" class="mr-row__error" :title="request.error">
                  <VIcon icon="mdi-alert-circle-outline" size="14" />{{ request.error }}
                </span>
                <span v-if="request.reason">原因：{{ request.reason }}</span>
                <span v-if="request.approver">由 {{ request.approver }} 处理</span>
                <span v-if="request.library">媒体库：{{ request.library }}</span>
                <span v-if="request.downloads || request.sids.length">
                  {{ [request.downloads ? `${request.downloads} 个下载` : '', request.sids.length ? `订阅 ${request.sids.join('、')}` : ''].filter(Boolean).join('，') }}
                </span>
                <span v-if="!request.approver && !request.library && !request.reason && !request.error" class="mr-row__none">—</span>
              </div>

              <div class="mr-row__actions">
                <VBtn v-if="request.can_download" color="primary" variant="tonal" size="small" prepend-icon="mdi-magnify" @click="openResources(request)">
                  {{ request.search === 'done' ? '看资源' : '挑资源' }}
                </VBtn>
                <VBtn v-if="request.can_subscribe" color="primary" variant="tonal" size="small" prepend-icon="mdi-rss" @click="openSubscribe(request)">订阅</VBtn>
                <VBtn v-if="request.todo" variant="text" size="small" color="error" @click="askReject(request)">拒绝</VBtn>
                <VBtn v-if="request.can_close" variant="text" size="small" @click="askClose(request)">结束跟踪</VBtn>
              </div>
            </li>
          </ol>
          </div>
        </template>
      </VWindowItem>

      <VWindowItem value="settings">
        <div class="mr-settings">
          <nav class="mr-settings__nav mr-panel" aria-label="设置分类">
            <button v-for="item in settingsNav" :key="item.key" type="button" :class="{ 'is-active': settingsView === item.key }" @click="settingsView = item.key">
              <VIcon :icon="item.icon" size="18" />{{ item.label }}
              <VBadge v-if="item.key === 'requesters' && applying" :content="applying" color="error" inline class="ms-auto" />
            </button>
          </nav>
          <div class="mr-settings__body mr-panel">
            <SettingsForm v-if="settingsView === 'general'" :api="api" :plugin-id="pluginId" @notify="notify" @saved="load(true)" />

            <template v-else-if="settingsView === 'owner' && overview">
              <header class="mr-section__head">
                <div>
                  <h3>管理员</h3>
                  <p>
                    新求片和求片权限申请作为“插件”类消息发出，由 MoviePilot 按各渠道勾选的消息类型发给你，不需要在这里设置。
                    想在某个渠道里直接回指令处理，就把你在那个渠道的聊天账号绑定一次；各渠道和这个页面共用同一份处理进度。
                  </p>
                </div>
                <VBtn variant="tonal" size="small" append-icon="mdi-pencil-outline" title="改名" @click="askRename">{{ overview.owner.name }}</VBtn>
              </header>
              <ul v-if="overview.owner.accounts.length" class="mr-accounts">
                <li v-for="account in overview.owner.accounts" :key="account.key">
                  <VIcon :icon="channelIcon(account.channel)" size="20" class="mr-accounts__icon" />
                  <div class="mr-accounts__main">
                    <strong>{{ account.channel }}<span v-if="account.source && account.source !== account.channel">（{{ account.source }}）</span></strong>
                    <span>用户 ID {{ account.userid }}，{{ formatTime(account.bound) }} 绑定</span>
                  </div>
                  <VBtn icon="mdi-link-variant-off" variant="text" size="small" color="error" aria-label="解除绑定" title="解除绑定"
                    @click="askUnbind(account)" />
                </li>
              </ul>
              <p v-else class="mr-section__empty">还没有绑定聊天账号。新求片照常通过 MoviePilot 的通知发给你，在这个页面处理。</p>
              <VBtn variant="tonal" size="small" color="primary" prepend-icon="mdi-plus" class="mt-3" @click="bindOpen = true">绑定聊天账号</VBtn>
            </template>

            <template v-else-if="settingsView === 'requesters' && overview">
              <header class="mr-section__head">
                <div>
                  <h3>求片人 <span class="mr-count">{{ overview.requesters.length }}</span></h3>
                  <p>陌生人第一次发“{{ overview.prefix }}求片”会出现在这里等你允许，也可以在机器人里回“{{ overview.prefix }}允许 R编号 备注名”。</p>
                </div>
              </header>
              <p v-if="!overview.requesters.length" class="mr-section__empty">还没有人求过片。</p>
              <ul v-else class="mr-people-list">
                <li v-for="person in overview.requesters" :key="person.key" :class="{ 'is-applying': person.status === 'pending' }">
                  <VAvatar size="32" :color="person.status === 'blocked' ? 'secondary' : 'primary'" variant="tonal" class="text-body-2">{{ initial(person.name || person.code) }}</VAvatar>
                  <div class="mr-people-list__main">
                    <div class="mr-people-list__name">
                      {{ person.name || '未起名' }}
                      <span class="mr-row__id">{{ person.code }}</span>
                      <VChip v-if="person.status !== 'allowed'" size="x-small" :color="person.status === 'pending' ? 'warning' : 'secondary'" label>
                        {{ person.status === 'pending' ? '申请求片' : '已拒绝' }}
                      </VChip>
                    </div>
                    <div class="mr-people-list__meta">{{ person.channel }}（{{ person.source }}），求片 {{ person.requests }} 次</div>
                  </div>
                  <div class="mr-people-list__actions">
                    <template v-if="person.status === 'pending'">
                      <VBtn color="primary" variant="flat" size="small" @click="askAllow(person)">允许</VBtn>
                      <VBtn variant="text" color="error" size="small" @click="act('requester', { key: person.key, action: 'block' })">拒绝</VBtn>
                    </template>
                    <template v-else>
                      <VBtn v-if="person.status === 'blocked'" variant="text" size="small" @click="askAllow(person)">改为允许</VBtn>
                      <VBtn icon="mdi-pencil-outline" variant="text" size="small" aria-label="编辑" title="编辑" @click="editPerson(person)" />
                      <VBtn icon="mdi-delete-outline" variant="text" size="small" color="error" aria-label="移除" title="移除" @click="askRemove(person)" />
                    </template>
                  </div>
                </li>
              </ul>
            </template>

            <RuleEditor v-else-if="settingsView === 'rules'" :api="api" :plugin-id="pluginId" :requests="requests" @notify="notify" @saved="load(true)" />
          </div>
        </div>
      </VWindowItem>
    </VWindow>

    <ResourceDialog v-model="resourceOpen" :api="api" :plugin-id="pluginId" :request="target" :schemes="overview?.schemes || []" @notify="notify" @changed="load(true)" />
    <SubscribeDialog v-model="subscribeOpen" :api="api" :plugin-id="pluginId" :host-sdk="hostSdk" :request="target" :rule-groups="ruleGroups" @notify="notify" @changed="load(true)" />

    <VDialog :model-value="!!ask" max-width="30rem" @update:model-value="closeAsk">
      <VCard v-if="ask" :title="ask.title">
        <VCardText>
          <VTextField v-if="ask.field" v-model="ask.value" :label="ask.field" :hint="ask.hint" :persistent-hint="!!ask.hint" autofocus @keyup.enter="runAsk" />
          <template v-else>{{ ask.text }}</template>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn @click="closeAsk">取消</VBtn>
          <VBtn :color="ask.color || 'primary'" variant="flat" :loading="ask.busy" @click="runAsk">{{ ask.ok }}</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <VDialog :model-value="!!personEdit" max-width="40rem" @update:model-value="personEdit = null">
      <VCard v-if="personEdit" :title="`编辑 ${personEdit.code}`">
        <VCardText>
          <VTextField v-model="personEdit.name" label="备注名" class="mb-2" />
          <div class="text-subtitle-2 mb-1">通知开关</div>
          <VRow dense>
            <VCol v-for="(label, key) in noticeTypes" :key="key" cols="6">
              <VSwitch v-model="personEdit.notices[key]" :label="label" color="primary" inset hide-details density="compact" />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn @click="personEdit = null">取消</VBtn>
          <VBtn color="primary" variant="flat" @click="savePerson">保存</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <VDialog v-model="bindOpen" max-width="30rem">
      <VCard v-if="overview" title="绑定聊天账号">
        <VCardText>
          <VAlert v-if="overview.bind.locked" type="warning" variant="tonal" density="compact"
            text="有人多次输错绑定码，原来的绑定码已作废。点“换个绑定码”生成新的。" />
          <p v-else-if="!overview.bind.code" class="text-medium-emphasis">正在生成绑定码……</p>
          <template v-else>
            <p class="mb-3">用你自己的聊天账号，在要绑定的渠道里私聊机器人发送下面这句话（名字可以改）：</p>
            <div class="mr-bind">
              <code>{{ overview.bind.command }}</code>
              <VBtn icon="mdi-content-copy" variant="text" size="small" aria-label="复制" @click="copy(overview.bind.command)" />
            </div>
            <p class="text-caption text-medium-emphasis mt-2">{{ formatTime(overview.bind.expires) }} 前有效，用一次后失效。每个渠道各发一次即可都绑上。绑定成功后这里会自动关闭。</p>
          </template>
        </VCardText>
        <VCardActions>
          <VBtn variant="text" prepend-icon="mdi-refresh" @click="act('bind', {})">换个绑定码</VBtn>
          <VSpacer />
          <VBtn color="primary" variant="flat" @click="bindOpen = false">完成</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <VSnackbar v-model="host.fallback.show" :color="host.fallback.color" timeout="3000" location="top">{{ host.fallback.text }}</VSnackbar>
  </div>
</template>

<style scoped>
@import '../styles/common.css';
.mr-bench__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 16px;
  margin-bottom: 20px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-bench__title {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mr-bench__title h2 {
  margin: 0;
  font-size: 1.125rem;
  font-weight: 600;
  white-space: nowrap;
}
.mr-bench__tabs {
  flex: 0 1 auto;
  min-width: 0;
}
.mr-bench__body {
  overflow: visible;
}
.mr-requests__pipeline {
  margin-bottom: 28px;
}
.mr-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.mr-toolbar__search {
  max-width: 280px;
}
.mr-toolbar__count {
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-variant-numeric: tabular-nums;
}
.mr-blank {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 32px 16px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.875rem;
}
.mr-blank p {
  max-width: 48ch;
  margin: 0;
}
.mr-list,
.mr-people-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.mr-table.mr-panel {
  padding: 4px 18px 8px;
}
.mr-table__head,
.mr-row {
  display: grid;
  grid-template-columns: 44px minmax(200px, 2fr) minmax(220px, 1.6fr) minmax(160px, 1.3fr) 176px;
  gap: 18px;
  align-items: center;
}
.mr-table__head {
  padding: 10px 0 8px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-row {
  padding: 10px 10px;
  margin: 0 -10px;
  border-radius: 10px;
  transition: background-color 0.15s ease;
}
.mr-row + .mr-row {
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-row:hover {
  background: rgba(var(--v-theme-on-surface), 0.03);
}
.mr-row.is-focus {
  background: rgba(var(--v-theme-primary), 0.08);
}
.mr-row__main,
.mr-row__progress,
.mr-row__info {
  min-width: 0;
}
.mr-row__info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-row__info span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mr-row__info .mr-row__error {
  color: rgb(var(--v-theme-error));
}
.mr-row__none {
  color: rgba(var(--v-theme-on-surface), var(--v-disabled-opacity));
}
.mr-row__poster {
  display: grid;
  place-items: center;
  width: 44px;
  aspect-ratio: 2 / 3;
  overflow: hidden;
  border-radius: 5px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: rgba(var(--v-theme-on-surface), 0.3);
}
.mr-row__poster img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.mr-row__title {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.mr-row__title h3 {
  margin: 0;
  overflow: hidden;
  font-size: 0.9375rem;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mr-row__id {
  flex: none;
  font-size: 0.75rem;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), var(--v-disabled-opacity));
  font-variant-numeric: tabular-nums;
}
.mr-row__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 10px;
  margin-top: 3px;
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-tag {
  padding: 0 5px;
  border: 1px solid rgba(var(--v-border-color), 0.3);
  border-radius: 4px;
  font-size: 0.6875rem;
  line-height: 16px;
}
.mr-people {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.mr-people__avatar {
  font-size: 0.625rem;
}
.mr-people__avatar + .mr-people__avatar {
  margin-inline-start: -7px;
  box-shadow: 0 0 0 2px rgb(var(--v-theme-surface));
}
.mr-track {
  display: flex;
  margin: 0;
  padding: 0;
  list-style: none;
}
.mr-progress {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-width: 200px;
}
.mr-progress__label {
  overflow: hidden;
  font-size: 0.75rem;
  font-weight: 600;
  white-space: nowrap;
  text-overflow: ellipsis;
  color: var(--track);
}
.mr-progress__label--closed {
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), var(--v-disabled-opacity));
}
.mr-track li {
  position: relative;
  flex: 1;
  height: 8px;
}
.mr-track li::before {
  position: absolute;
  top: 3px;
  inset-inline-start: 4px;
  inset-inline-end: -4px;
  height: 2px;
  background: rgba(var(--v-theme-on-surface), 0.12);
  content: '';
}
.mr-track li:last-child {
  flex: 0 0 auto;
}
.mr-track li:last-child::before {
  display: none;
}
.mr-track li.is-done::before {
  background: var(--track);
}
.mr-track__dot {
  position: absolute;
  z-index: 1;
  top: 0;
  inset-inline-start: 0;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: rgb(var(--v-theme-surface));
  box-shadow: inset 0 0 0 2px rgba(var(--v-theme-on-surface), 0.2);
}
.mr-track li.is-done .mr-track__dot {
  background: var(--track);
  box-shadow: none;
}
.mr-track li.is-current .mr-track__dot {
  background: var(--track);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--track) 22%, transparent);
}
.mr-row__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px;
}
.mr-accounts {
  margin: 0;
  padding: 0;
  list-style: none;
}
.mr-accounts li {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 52px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-accounts__icon {
  color: rgb(var(--v-theme-primary));
}
.mr-accounts__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}
.mr-accounts__main strong {
  font-size: 0.875rem;
  font-weight: 500;
}
.mr-accounts__main span {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-section__empty {
  margin: 4px 0 0;
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-people-list li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
}
.mr-people-list li + li {
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-people-list li.is-applying {
  margin: 0 -10px;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(var(--v-theme-warning), 0.08);
}
.mr-people-list__main {
  flex: 1;
  min-width: 0;
}
.mr-people-list__name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.875rem;
  font-weight: 600;
}
.mr-people-list__meta {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-people-list__actions {
  display: flex;
  align-items: center;
  gap: 2px;
}
.mr-bind {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 8px 10px 14px;
  border-radius: 10px;
  background: rgba(var(--v-theme-primary), 0.08);
}
.mr-bind code {
  user-select: all;
  font-size: 1.0625rem;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  background: none;
}
.mr-settings {
  display: grid;
  grid-template-columns: 188px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.mr-settings__nav.mr-panel {
  padding: 8px;
}
.mr-settings__body.mr-panel {
  padding: 18px 22px;
}
.mr-settings__nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.mr-settings__nav button {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border: 0;
  border-radius: 8px;
  background: none;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.875rem;
  text-align: start;
  cursor: pointer;
}
.mr-settings__nav button:hover {
  background: rgba(var(--v-theme-on-surface), 0.04);
}
.mr-settings__nav button.is-active {
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
}
.mr-settings__nav button:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
}
@media (max-width: 1100px) {
  .mr-table__head {
    display: none;
  }
  .mr-row {
    grid-template-columns: 44px minmax(0, 1fr) minmax(0, 1fr);
    row-gap: 8px;
  }
  .mr-row__poster {
    grid-row: span 3;
    align-self: start;
  }
  .mr-row__main,
  .mr-row__progress,
  .mr-row__info,
  .mr-row__actions {
    grid-column: 2 / -1;
  }
  .mr-row__actions {
    justify-content: flex-start;
  }
}
@media (max-width: 720px) {
  .mr-toolbar {
    flex-wrap: wrap;
  }
  .mr-settings {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  .mr-settings__nav {
    flex-direction: row;
  }
}
@media (prefers-reduced-motion: reduce) {
  .mr-row {
    transition: none;
  }
}
</style>
