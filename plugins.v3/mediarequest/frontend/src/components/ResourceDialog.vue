<script setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { call, names, pluginBase, posterUrl, pubTime, sizeText } from '../utils'
import TorrentEntry from './TorrentEntry.vue'

const props = defineProps({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  request: { type: Object, default: null },
  schemes: { type: Array, default: () => [] },
})
const open = defineModel({ type: Boolean, default: false })
const emit = defineEmits(['notify', 'changed'])

const base = computed(() => pluginBase(props.pluginId))
const state = ref({ state: '' })
const dropped = ref(null)  // 被规则排除的资源：第一次切过去看时才读取，null 表示还没读
const keyword = ref('')
const schemeId = ref('')
const showDropped = ref(false)
const busy = ref(false)
const confirmEntry = ref(null)
const matched = ref(null)  // 关键词筛选命中的资源序号（Set）；没写关键词时为 null
let pollTimer = null
let filterTimer = null
const PAGE = 60            // 资源多时先渲染这么多张，滚到底再接着加
const limit = ref(PAGE)
const sentinel = ref(null)
let observer = null

// ---------- 与 MoviePilot 搜索结果页一致的筛选、排序与视图 ----------

// 筛选维度：取值都从当前结果里聚合，同一维度内取并集、不同维度取交集
const dimensions = [
  { key: 'site', label: '站点', icon: 'mdi-server-network', values: r => [r.site] },
  { key: 'season', label: '季', icon: 'mdi-television-classic', values: r => [r.episodes] },
  { key: 'webSource', label: '源', icon: 'mdi-television-play', values: r => [r.web_source] },
  { key: 'subtitle', label: '字幕', icon: 'mdi-subtitles-outline', values: r => (r.label_list || []).filter(l => l === '中字' || l === '特效') },
  { key: 'promo', label: '促销状态', icon: 'mdi-gift-outline', values: r => [r.promo] },
  { key: 'video', label: '视频编码', icon: 'mdi-video-vintage', values: r => [r.video] },
  { key: 'edition', label: '质量', icon: 'mdi-quality-high', values: r => [r.edition] },
  { key: 'resolution', label: '分辨率', icon: 'mdi-monitor-screenshot', values: r => [r.resolution] },
  { key: 'team', label: '制作组', icon: 'mdi-account-group-outline', values: r => [r.team] },
]
const picked = reactive(Object.fromEntries(dimensions.map(d => [d.key, []])))
const sortOptions = [
  { key: 'default', label: '规则排序' },
  { key: 'site', label: '站点' },
  { key: 'size', label: '大小' },
  { key: 'seeders', label: '做种数' },
  { key: 'pubdate', label: '发布时间' },
]
const sortKey = ref(localStorage.getItem('MRTorrentsSortField') || 'default')
const sortDesc = ref(localStorage.getItem('MRTorrentsSortType') !== 'asc')
const viewType = ref(localStorage.getItem('MRTorrentsViewType') === 'row' ? 'row' : 'card')
watch(sortKey, v => localStorage.setItem('MRTorrentsSortField', v))
watch(sortDesc, v => localStorage.setItem('MRTorrentsSortType', v ? 'desc' : 'asc'))
watch(viewType, v => localStorage.setItem('MRTorrentsViewType', v))

const schemeItems = computed(() => [{ title: '自动选择', value: '' }, ...props.schemes.map(s => ({ title: s.name, value: s.id }))])
const collator = new Intl.Collator('zh')
// 每条资源的规则排名与各维度取值只在结果变化时算一次；关键词筛选、维度筛选都在这份上面做
const annotated = computed(() =>
  ((showDropped.value ? dropped.value : state.value.entries) || []).map((e, i) => ({
    ...e,
    rank: i + 1,
    dims: Object.fromEntries(dimensions.map(d => [d.key, d.values(e.resource).filter(Boolean)])),
  })),
)
const source = computed(() => (matched.value ? annotated.value.filter(e => matched.value.has(e.index)) : annotated.value))
const pickedSets = computed(() => Object.fromEntries(dimensions.map(d => [d.key, new Set(picked[d.key])])))
// 资源不满足的筛选维度（没选值的维度都算满足）
const failedDims = entry => dimensions.filter(d => pickedSets.value[d.key].size && !entry.dims[d.key].some(v => pickedSets.value[d.key].has(v)))
const checked = computed(() => source.value.map(entry => ({ entry, failed: failedDims(entry) })))

// 每个维度的可选值只看满足其他维度条件的资源：全都满足的资源给每个维度提供取值，只差一个维度的只给那个维度。
// 已选的值始终保留，方便取消
const options = computed(() => {
  const found = Object.fromEntries(dimensions.map(d => [d.key, new Set(picked[d.key])]))
  for (const { entry, failed } of checked.value) {
    if (failed.length > 1) continue
    for (const d of failed.length ? failed : dimensions) entry.dims[d.key].forEach(v => found[d.key].add(v))
  }
  return Object.fromEntries(dimensions.map(d => [d.key, [...found[d.key]].sort((a, b) => collator.compare(String(a), String(b)))]))
})
const pickedCount = computed(() => dimensions.reduce((n, d) => n + picked[d.key].length, 0))

const visible = computed(() => {
  const list = checked.value.filter(c => !c.failed.length).map(c => c.entry)
  if (sortKey.value === 'default') return sortDesc.value ? list : [...list].reverse()
  const value = {
    site: e => e.resource.site || '',
    size: e => e.resource.size || 0,
    seeders: e => e.resource.seeders || 0,
    pubdate: e => pubTime(e.resource),
  }[sortKey.value]
  const sign = sortDesc.value ? -1 : 1
  return [...list].sort((a, b) => {
    const x = value(a)
    const y = value(b)
    return (typeof x === 'string' ? collator.compare(x, y) : x - y) * sign
  })
})

function clearPicked() {
  dimensions.forEach(d => (picked[d.key] = []))
}

// 站点图标：与 MoviePilot 用同一个接口，按站点缓存并合并同时发出的请求
const icons = ref({})
const iconRequested = new Set()
async function loadIcons(entries) {
  const ids = [...new Set(entries.map(e => e.resource.site_id))].filter(id => id != null && id !== '' && !iconRequested.has(id))
  if (!ids.length) return
  ids.forEach(id => iconRequested.add(id))
  const found = await Promise.all(
    ids.map(id =>
      props.api
        .get(`site/icon/${id}`)
        .then(res => res?.icon ?? res?.data?.icon ?? '')
        .catch(() => ''),
    ),
  )
  icons.value = { ...icons.value, ...Object.fromEntries(ids.map((id, i) => [id, found[i]])) }
}
const siteIcon = id => icons.value[id] || ''
watch(annotated, list => loadIcons(list))

// 渐进渲染：筛选、排序或切换视图后从头显示，滚到列表底部的占位元素时再加一批
const rendered = computed(() => visible.value.slice(0, limit.value))
watch([visible, viewType], () => (limit.value = PAGE))
// 加完一批后重新观察：重新观察必定回调一次，占位元素仍在可视区就接着加，不必等再次滚动
watch(sentinel, element => {
  observer?.disconnect()
  if (!element) return
  observer = new IntersectionObserver(async items => {
    if (!items.some(item => item.isIntersecting) || limit.value >= visible.value.length) return
    limit.value += PAGE
    await nextTick()
    if (sentinel.value === element) {
      observer.unobserve(element)
      observer.observe(element)
    }
  })
  observer.observe(element)
})

// ---------- 数据读取与操作 ----------

// 读取搜索状态与结果；还在搜索时每 2 秒再查一次。
// 每次读取编号，只采用最后一次发出的结果：快速换方案、重新搜索或关掉再打开别的请求时，晚到的旧结果不会覆盖新的。
let loadSeq = 0
async function load() {
  if (!props.request) return
  const seq = ++loadSeq
  const rid = props.request.id
  try {
    const { data } = await call(props.api, 'get', `${base.value}/resources`, { rid })
    if (seq !== loadSeq || !open.value || props.request?.id !== rid) return
    state.value = data || { state: '' }
    dropped.value = null  // 结果可能已重排，排除的也要重新读
    if (data?.scheme_id && !schemeId.value) schemeId.value = data.scheme_id
    if (data?.state === 'done') {
      if (keyword.value) loadMatches()
      if (showDropped.value) loadDropped()
    }
  } catch (error) {
    if (seq !== loadSeq) return
    emit('notify', error.message, 'error')
  }
  clearTimeout(pollTimer)
  if (open.value && state.value.state === 'searching') pollTimer = setTimeout(load, 2000)
}

let droppedSeq = 0
async function loadDropped() {
  const seq = ++droppedSeq
  try {
    const { data } = await call(props.api, 'get', `${base.value}/resources`, { rid: props.request.id, dropped: true })
    if (seq === droppedSeq) dropped.value = data.dropped || []
  } catch (error) {
    if (seq === droppedSeq) emit('notify', error.message, 'error')
  }
}

function toggleDropped() {
  showDropped.value = !showDropped.value
  clearPicked()
  if (showDropped.value && !dropped.value) loadDropped()
}

// 关键词或 /正则/ 筛选：服务端只回命中的资源序号，在已有的列表里筛，不重传全部资源。
let matchSeq = 0
async function loadMatches() {
  const text = (keyword.value || '').trim()
  const seq = ++matchSeq
  if (!text) return (matched.value = null)
  try {
    const { data } = await call(props.api, 'get', `${base.value}/resources`, { rid: props.request.id, keyword: text })
    if (seq === matchSeq) matched.value = new Set(data.indexes || [])
  } catch (error) {
    if (seq === matchSeq) emit('notify', error.message, 'error')
  }
}

// 开始搜索（还在待审批的请求会同时批准下载）。
async function search() {
  busy.value = true
  try {
    await call(props.api, 'post', `${base.value}/search`, { rid: props.request.id, scheme_id: schemeId.value })
    state.value = { state: 'searching' }
    clearPicked()
    emit('changed')
    clearTimeout(pollTimer)
    pollTimer = setTimeout(load, 1500)
  } catch (error) {
    emit('notify', error.message, 'error')
  } finally {
    busy.value = false
  }
}

// 换方案：规则组相同时服务端直接重排，否则按新方案重新搜索；读取一次后自动跟上搜索进度。
async function changeScheme(value) {
  schemeId.value = value
  if (state.value.state !== 'done' || !value) return
  try {
    const { message } = await call(props.api, 'post', `${base.value}/apply_scheme`, { rid: props.request.id, scheme_id: value })
    emit('notify', message, 'success')
    load()
  } catch (error) {
    emit('notify', error.message, 'error')
  }
}

async function download() {
  const entry = confirmEntry.value
  confirmEntry.value = null
  busy.value = true
  try {
    const { message } = await call(props.api, 'post', `${base.value}/download`, { rid: props.request.id, index: entry.index })
    emit('notify', message || '已提交下载', 'success')
    emit('changed')
  } catch (error) {
    emit('notify', error.message, 'error')
  } finally {
    busy.value = false
  }
}

watch(open, value => {
  if (value) {
    schemeId.value = ''
    keyword.value = ''
    matched.value = null
    showDropped.value = false
    dropped.value = null
    clearPicked()
    load()
  } else clearTimeout(pollTimer)
})
watch(keyword, () => {
  clearTimeout(filterTimer)
  filterTimer = setTimeout(loadMatches, 400)
})
onBeforeUnmount(() => {
  clearTimeout(pollTimer)
  clearTimeout(filterTimer)
  observer?.disconnect()
})
</script>

<template>
  <VDialog v-model="open" max-width="90rem" scrollable :fullscreen="$vuetify.display.smAndDown">
    <VCard v-if="request" class="mr-res">
      <VCardItem>
        <template #prepend>
          <img v-if="request.media.poster" :src="posterUrl(request.media.poster)" alt="" class="mr-dialog-poster" />
        </template>
        <VCardTitle>挑选资源：{{ request.label }}</VCardTitle>
        <VCardSubtitle>#{{ request.id }}，{{ names(request) }} 求的片</VCardSubtitle>
        <template #append>
          <VBtn icon="mdi-close" variant="text" aria-label="关闭" @click="open = false" />
        </template>
      </VCardItem>
      <VDivider />

      <VCardText class="mr-res__body">
        <!-- 插件自己的控制：规则方案、关键词或正则、被规则排除的、重新搜索 -->
        <div class="mr-res__controls">
          <VSelect :model-value="schemeId" :items="schemeItems" label="规则方案" density="compact" hide-details class="mr-res__scheme" @update:model-value="changeScheme" />
          <VTextField v-model="keyword" placeholder="关键词或 /正则/" prepend-inner-icon="mdi-magnify" density="compact" clearable hide-details class="mr-res__keyword" />
          <VSpacer />
          <VBtn v-if="state.dropped_count || showDropped" :variant="showDropped ? 'flat' : 'tonal'" color="secondary" size="small" @click="toggleDropped">
            {{ showDropped ? '看保留的' : `被规则排除的 ${state.dropped_count} 个` }}
          </VBtn>
          <VBtn color="primary" size="small" :loading="busy || state.state === 'searching'" prepend-icon="mdi-magnify" @click="search">
            {{ state.state ? '重新搜索' : '搜索资源' }}
          </VBtn>
        </div>

        <VAlert v-if="!state.state" type="info" variant="tonal" density="compact">
          还没有搜索。点“搜索资源”后按规则方案排序{{ request.status === 'pending' ? '，同时批准这条请求' : '' }}；方案选“自动选择”时按影片类型和分类匹配。
        </VAlert>
        <VAlert v-else-if="state.state === 'error'" type="error" variant="tonal" density="compact" :text="`搜索失败：${state.error}`" />
        <VCard v-else-if="state.state === 'searching'" class="mr-res__searching" variant="flat">
          <VProgressCircular indeterminate color="primary" size="40" width="4" />
          <div>
            <div class="font-weight-medium">正在搜索各站点</div>
            <div class="text-caption text-medium-emphasis">资源多时需要半分钟左右</div>
          </div>
        </VCard>

        <template v-else>
          <!-- 筛选工具条：统计、排序、按维度筛选（同 MoviePilot 搜索结果页） -->
          <VCard class="mr-filter" variant="flat">
            <div class="mr-filter__bar">
              <VChip color="primary" variant="flat" size="small" prepend-icon="mdi-magnify" class="mr-filter__count">{{ visible.length }} 个资源</VChip>
              <VMenu transition="slide-y-transition">
                <template #activator="{ props: menu }">
                  <VBtn v-bind="menu" variant="text" size="small" class="mr-filter__sort">
                    <VIcon :icon="sortDesc ? 'mdi-sort-descending' : 'mdi-sort-ascending'" size="18" class="me-1" />
                    {{ sortOptions.find(o => o.key === sortKey)?.label }}
                    <VIcon icon="mdi-chevron-down" size="16" />
                  </VBtn>
                </template>
                <VList density="compact" min-width="140">
                  <VListItem title="降序" :active="sortDesc" color="primary" @click="sortDesc = true" />
                  <VListItem title="升序" :active="!sortDesc" color="primary" @click="sortDesc = false" />
                  <VDivider class="my-1" />
                  <VListItem v-for="o in sortOptions" :key="o.key" :title="o.label" :active="sortKey === o.key" color="primary" @click="sortKey = o.key" />
                </VList>
              </VMenu>
              <span class="mr-filter__divider" />
              <div class="mr-filter__dims">
                <template v-for="d in dimensions" :key="d.key">
                  <VMenu v-if="options[d.key].length" :close-on-content-click="false">
                    <template #activator="{ props: menu }">
                      <VBtn v-bind="menu" variant="tonal" size="small" color="primary" rounded="pill" :prepend-icon="d.icon">
                        {{ d.label }}
                        <VChip v-if="picked[d.key].length" size="x-small" color="primary" variant="elevated" class="ms-1">{{ picked[d.key].length }}</VChip>
                      </VBtn>
                    </template>
                    <VCard max-width="20rem">
                      <div class="d-flex pa-2 pb-0">
                        <VBtn variant="text" size="small" color="primary" @click="picked[d.key] = [...options[d.key]]">全选</VBtn>
                        <VBtn variant="text" size="small" color="error" @click="picked[d.key] = []">清除</VBtn>
                      </div>
                      <VCardText class="mr-filter__options">
                        <VChipGroup v-model="picked[d.key]" column multiple>
                          <VChip v-for="v in options[d.key]" :key="v" :value="v" filter variant="elevated" size="small" class="mr-filter__option">{{ v }}</VChip>
                        </VChipGroup>
                      </VCardText>
                    </VCard>
                  </VMenu>
                </template>
              </div>
              <VBtnToggle v-model="viewType" mandatory density="compact" variant="text" class="mr-filter__view">
                <VBtn value="card" icon="mdi-view-grid-outline" size="small" aria-label="卡片视图" />
                <VBtn value="row" icon="mdi-view-list-outline" size="small" aria-label="列表视图" />
              </VBtnToggle>
            </div>
            <div v-if="pickedCount" class="mr-filter__picked">
              <template v-for="d in dimensions" :key="d.key">
                <VChip v-for="v in picked[d.key]" :key="`${d.key}-${v}`" color="primary" size="small" variant="elevated" closable :prepend-icon="d.icon" @click:close="picked[d.key] = picked[d.key].filter(x => x !== v)">
                  <strong class="me-1">{{ d.label }}:</strong>{{ v }}
                </VChip>
              </template>
              <VSpacer />
              <VBtn variant="text" color="error" size="small" prepend-icon="mdi-close-circle-outline" @click="clearPicked">清除筛选</VBtn>
            </div>
          </VCard>

          <div class="text-caption text-medium-emphasis mb-3">
            方案“{{ state.scheme_name }}”：共搜到 {{ state.total }} 个，保留 {{ state.kept }} 个，规则排除 {{ state.dropped_count }} 个。
            点资源下载，得分旁的数字是规则排名，悬停查看加减分原因。
          </div>

          <div v-if="!visible.length" class="mr-res__empty">
            <VIcon :icon="pickedCount ? 'mdi-filter-off-outline' : 'mdi-database-search-outline'" size="40" />
            <div>没有符合条件的资源</div>
            <VBtn v-if="pickedCount" color="primary" variant="tonal" size="small" @click="clearPicked">清除筛选</VBtn>
          </div>

          <!-- 卡片视图与列表视图共用同一个资源条目组件 -->
          <template v-else>
            <div v-if="viewType === 'card'" class="mr-cards">
              <TorrentEntry v-for="e in rendered" :key="e.index" :entry="e" layout="card" :icon="siteIcon(e.resource.site_id)" :disabled="busy" @pick="confirmEntry = e" />
            </div>
            <VCard v-else class="mr-rows" variant="flat">
              <TorrentEntry v-for="e in rendered" :key="e.index" :entry="e" layout="row" :icon="siteIcon(e.resource.site_id)" :disabled="busy" @pick="confirmEntry = e" />
            </VCard>
            <div v-if="rendered.length < visible.length" ref="sentinel" class="mr-res__more">
              已显示 {{ rendered.length }} / {{ visible.length }} 个，继续往下滚动加载
            </div>
          </template>
        </template>
      </VCardText>
    </VCard>

    <VDialog :model-value="!!confirmEntry" max-width="36rem" @update:model-value="confirmEntry = null">
      <VCard v-if="confirmEntry" title="下载这个资源？">
        <VCardText>
          <div class="mb-1">【{{ confirmEntry.resource.site }}】{{ confirmEntry.resource.title }}</div>
          <div class="text-caption text-medium-emphasis">
            {{ sizeText(confirmEntry.resource.size) }}，做种 {{ confirmEntry.resource.seeders }}；将以求片人的名义下载，入库后按通知设置通知求片人。
          </div>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn @click="confirmEntry = null">取消</VBtn>
          <VBtn color="primary" variant="flat" @click="download">下载</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </VDialog>
</template>

<style scoped>
@import '../styles/common.css';
.mr-res__body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.mr-res__body > * {
  flex-shrink: 0; /* 对话框内容区高度有限，工具条等不能被压扁 */
}
.mr-res__controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.mr-res__scheme {
  flex: 0 0 200px;
}
.mr-res__keyword {
  flex: 0 1 320px;
  min-width: 200px;
}
.mr-res__searching {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px;
  background: linear-gradient(135deg, rgba(var(--v-theme-primary), 0.08), transparent 42%);
}
.mr-res__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 40px 0;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

/* 筛选工具条 */
.mr-filter {
  overflow: hidden;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  background: rgba(var(--v-theme-surface), 0.82);
}
.mr-filter__bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 12px;
}
.mr-filter__count {
  flex: none;
  font-weight: 500;
}
.mr-filter__sort {
  flex: none;
  height: 32px;
  font-weight: 500;
}
.mr-filter__divider {
  flex: none;
  width: 1px;
  height: 24px;
  margin-inline: 4px;
  background: rgba(var(--v-theme-on-surface), 0.12);
}
.mr-filter__dims {
  display: flex;
  flex: 1;
  gap: 6px;
  min-width: 0;
  overflow-x: auto;
  white-space: nowrap;
  scrollbar-width: none;
}
.mr-filter__dims::-webkit-scrollbar {
  display: none;
}
.mr-filter__view {
  flex: none;
}
.mr-filter__options {
  max-height: 50vh;
  overflow-y: auto;
}
.mr-filter__picked {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.mr-res__more {
  padding: 12px 0;
  font-size: 0.8125rem;
  text-align: center;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
/* 卡片与列表的容器 */
.mr-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
  align-items: start;
}
.mr-rows {
  overflow: hidden;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
@media (max-width: 600px) {
  .mr-res__scheme,
  .mr-res__keyword {
    flex: 1 1 100%;
  }
}
</style>
