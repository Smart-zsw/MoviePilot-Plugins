<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { activityView, call, durationText, formatTime, initial, names, pluginBase, posterUrl, stageMeta, stylesReady, timeAgo } from '../utils'
import Pipeline from './Pipeline.vue'

const props = defineProps({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  // 首页仪表盘用的紧凑版：只有横幅、指标和待处理
  compact: { type: Boolean, default: false },
  // 由外部传入刷新信号（数字变化即重新读取）
  refreshKey: { type: Number, default: 0 },
  autoRefresh: { type: Boolean, default: true },
})
const emit = defineEmits(['open'])

const stats = ref(null)
const styled = ref(false)
const error = ref('')
let timer = null

const count = key => stats.value?.stages.find(s => s.key === key)?.count || 0
const win = computed(() => stats.value?.window || {})
const doneRate = computed(() => (win.value.finished ? `${Math.round((win.value.done / win.value.finished) * 100)}%` : '—'))
const shelf = computed(() => (stats.value?.waiting || []).slice(0, props.compact ? 6 : undefined))
const feed = computed(() => (stats.value?.activity || []).map(item => ({ ...activityView(item), ts: item.ts })))
const maxDaily = computed(() => Math.max(1, ...(stats.value?.daily || []).map(d => d.count)))
const dailyTotal = computed(() => (stats.value?.daily || []).reduce((sum, d) => sum + d.count, 0))

// 横幅上的一句话：先说最需要处理的，再说正在进行的
const headline = computed(() => {
  if (count('pending')) return `${count('pending')} 部片等你审批`
  if (count('approved')) return `${count('approved')} 部片等你挑资源或建订阅`
  return '没有要处理的求片'
})
const subline = computed(() => {
  const parts = []
  if (count('progress')) parts.push(`${count('progress')} 部在下载或追更`)
  parts.push(`近 ${win.value.days} 天入库 ${win.value.done || 0} 部`)
  return parts.join('，')
})
const tiles = computed(() => [
  { label: `近 ${win.value.days} 天求片`, value: win.value.requests ?? 0, icon: 'mdi-hand-wave-outline', color: 'primary' },
  { label: '平均处理用时', value: durationText(win.value.decide_minutes), icon: 'mdi-timer-outline', color: 'info' },
  { label: '入库率', value: doneRate.value, icon: 'mdi-filmstrip-box-multiple', color: 'success' },
  {
    label: '求片人', value: stats.value?.people.requesters ?? 0, icon: 'mdi-account-group-outline', color: 'warning',
    note: stats.value?.people.applying ? `${stats.value.people.applying} 人申请中` : '',
  },
])

// 读取统计：带上已有数据的版本，没变化时服务端只回“没变”；静默失败时保留上一次的数据。
async function load() {
  try {
    const since = stats.value?.tag
    const { data } = await call(props.api, 'get', `${pluginBase(props.pluginId)}/stats`, since ? { since } : {})
    if (!data?.unchanged) stats.value = data
    error.value = ''
  } catch (failure) {
    if (!stats.value) error.value = failure.message
  }
}

// autoRefresh 为假时（例如工作台切到了别的页签）不刷新，重新可见时立即读一次
watch(() => props.refreshKey, () => props.autoRefresh && load())
watch(() => props.autoRefresh, visible => visible && load())
onMounted(() => {
  stylesReady().then(() => (styled.value = true))
  load()
  timer = setInterval(() => props.autoRefresh && document.visibilityState === 'visible' && load(), 30000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <VAlert v-if="error" type="error" variant="tonal" density="compact" :text="error" />
  <VSkeletonLoader v-else-if="!stats || !styled" type="heading, paragraph" />
  <div v-else class="mr-dash" :class="{ 'mr-dash--compact': compact }">
    <div class="mr-hero mr-dash__hero">
      <div class="mr-hero__backdrop" :style="stats.latest ? { backgroundImage: `url(${posterUrl(stats.latest.media.poster)})` } : {}" />
      <div class="mr-hero__content">
        <p class="mr-hero__headline">{{ headline }}</p>
        <p class="mr-hero__sub">{{ subline }}</p>
        <Pipeline :stages="stats.stages" on-dark class="mr-hero__pipeline" @pick="stage => emit('open', stage)" />
      </div>
      <button v-if="stats.latest && !compact" type="button" class="mr-hero__latest" @click="emit('open', stats.latest.stage, stats.latest.id)">
        <img :src="posterUrl(stats.latest.media.poster)" :alt="stats.latest.label" />
        <span>
          最新求片
          <strong>{{ stats.latest.media.title }}</strong>
          {{ names(stats.latest) }}，{{ timeAgo(stats.latest.created) }}
        </span>
      </button>
    </div>

    <dl class="mr-tiles mr-dash__tiles">
      <div v-for="tile in tiles" :key="tile.label" class="mr-tile mr-panel">
        <dt>
          <VIcon :icon="tile.icon" size="16" :color="tile.color" />
          {{ tile.label }}
        </dt>
        <dd>{{ tile.value }}</dd>
        <small v-if="tile.note">{{ tile.note }}</small>
      </div>
    </dl>

    <section class="mr-panel mr-dash__waiting">
      <header>
        <h3>等你处理</h3>
        <span v-if="shelf.length" class="mr-count">{{ stats.waiting_total }}</span>
        <VSpacer />
        <VBtn v-if="shelf.length" variant="text" size="small" color="primary" density="comfortable" @click="emit('open', 'todo')">全部处理</VBtn>
      </header>
      <div v-if="!shelf.length" class="mr-panel__empty">
        <VIcon icon="mdi-check-circle-outline" size="28" color="success" />
        <span>都处理完了，新的求片会出现在这里</span>
      </div>
      <div v-else class="mr-shelf">
        <button v-for="item in shelf" :key="item.id" type="button" class="mr-poster" @click="emit('open', item.stage, item.id)">
          <span class="mr-poster__art">
            <img v-if="item.media.poster" :src="posterUrl(item.media.poster)" :alt="item.label" loading="lazy" />
            <VIcon v-else icon="mdi-movie-open-outline" size="20" />
          </span>
          <span class="mr-poster__text">
            <span class="mr-poster__title">{{ item.label }}</span>
            <span class="mr-poster__meta">{{ names(item) }}，{{ timeAgo(item.created) }}</span>
            <span class="mr-poster__state" :class="`text-${stageMeta[item.stage].color}`">
              {{ item.short_label }}
            </span>
          </span>
        </button>
      </div>
    </section>

    <template v-if="!compact">
      <section class="mr-panel mr-dash__trend">
        <header>
          <h3>近两周求片</h3>
          <VSpacer />
          <span class="mr-panel__total">共 {{ dailyTotal }} 次</span>
        </header>
        <div class="mr-bars" role="img" :aria-label="`近两周共 ${dailyTotal} 次求片`">
          <div v-for="day in stats.daily" :key="day.day" class="mr-bars__col" :title="`${day.label}：${day.count} 次`">
            <span v-if="day.count" class="mr-bars__num">{{ day.count }}</span>
            <span class="mr-bars__bar" :class="{ 'is-zero': !day.count }" :style="{ height: `${Math.max(day.count / maxDaily, 0.04) * 100}%` }" />
          </div>
        </div>
        <div class="mr-bars__axis">
          <span>{{ stats.daily[0]?.label }}</span>
          <span>今天</span>
        </div>
      </section>

      <section class="mr-panel mr-dash__feed">
        <header><h3>最近动态</h3></header>
        <div v-if="!feed.length" class="mr-panel__empty">
          <VIcon icon="mdi-timeline-clock-outline" size="28" />
          <span>求片、审批、下载、入库都会记在这里</span>
        </div>
        <ol v-else class="mr-feed">
          <li v-for="(item, i) in feed" :key="i">
            <VIcon :icon="item.icon" size="16" class="mr-feed__icon" />
            <p>
              <strong v-if="item.actor">{{ item.actor }}</strong>
              {{ item.action }}<span v-if="item.title" class="mr-feed__title">《{{ item.title }}》</span>
            </p>
            <time :title="formatTime(item.ts)">{{ timeAgo(item.ts) }}</time>
          </li>
        </ol>
      </section>

      <section class="mr-panel mr-dash__rank">
        <header>
          <h3>谁求得最多</h3>
          <VSpacer />
          <span class="mr-panel__total">近 {{ win.days }} 天</span>
        </header>
        <div v-if="!stats.ranking.length" class="mr-panel__empty">
          <VIcon icon="mdi-account-star-outline" size="28" />
          <span>还没有人求片</span>
        </div>
        <ol v-else class="mr-ranking">
          <li v-for="(person, i) in stats.ranking" :key="person.key">
            <VAvatar size="28" color="primary" variant="tonal" class="mr-ranking__avatar">{{ initial(person.name) }}</VAvatar>
            <span class="mr-ranking__name">{{ person.name }}</span>
            <span class="mr-ranking__meter"><span :style="{ width: `${(person.count / stats.ranking[0].count) * 100}%` }" :class="{ 'is-first': i === 0 }" /></span>
            <span class="mr-ranking__count">{{ person.count }} 次</span>
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>

<style scoped>
@import '../styles/common.css';
.mr-dash {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 16px;
}
.mr-dash__hero {
  grid-column: span 8;
}
.mr-dash__tiles {
  grid-column: span 4;
}
.mr-dash__waiting {
  grid-column: span 8;
}
.mr-dash__trend {
  grid-column: span 4;
}
.mr-dash__feed {
  grid-column: span 8;
}
.mr-dash__rank {
  grid-column: span 4;
}
.mr-dash--compact .mr-dash__hero,
.mr-dash--compact .mr-dash__tiles,
.mr-dash--compact .mr-dash__waiting {
  grid-column: 1 / -1;
}
.mr-dash--compact .mr-tiles {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

/* 横幅 */
.mr-hero {
  position: relative;
  display: flex;
  align-items: center;
  gap: 16px;
  min-height: 148px;
  overflow: hidden;
  border-radius: 14px;
  background: #1c1830;
  color: #fff;
  isolation: isolate;
}
.mr-hero__backdrop {
  position: absolute;
  inset: -40px;
  z-index: -2;
  background-position: center 30%;
  background-size: cover;
  filter: blur(28px) saturate(1.3);
  opacity: 0.9;
}
.mr-hero::after {
  position: absolute;
  inset: 0;
  z-index: -1;
  background: linear-gradient(100deg, rgba(14, 12, 24, 0.9) 0%, rgba(14, 12, 24, 0.74) 60%, rgba(14, 12, 24, 0.55) 100%);
  content: '';
}
.mr-hero__content {
  flex: 1;
  min-width: 0;
  padding: 20px 24px;
}
.mr-hero__headline {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 600;
  line-height: 1.3;
}
.mr-hero__sub {
  margin: 4px 0 0;
  font-size: 0.8125rem;
  color: rgba(255, 255, 255, 0.7);
}
.mr-hero__pipeline {
  margin-top: 18px;
}
.mr-hero__latest {
  display: flex;
  flex: none;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: 132px;
  margin-inline-end: 20px;
  padding: 0;
  border: 0;
  background: none;
  color: rgba(255, 255, 255, 0.66);
  font-size: 0.6875rem;
  line-height: 1.4;
  text-align: center;
  cursor: pointer;
}
.mr-hero__latest img {
  width: 64px;
  aspect-ratio: 2 / 3;
  border-radius: 6px;
  object-fit: cover;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45);
}
.mr-hero__latest strong {
  display: block;
  overflow: hidden;
  color: #fff;
  font-size: 0.75rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 指标块 */
.mr-tiles {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin: 0;
}
.mr-tile {
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 12px 16px;
}
.mr-tile dt {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-tile dd {
  margin: 4px 0 0;
  font-size: 1.375rem;
  font-weight: 600;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}
.mr-tile small {
  margin-top: 2px;
  font-size: 0.6875rem;
  color: rgb(var(--v-theme-warning));
}

/* 面板 */
.mr-panel {
  display: flex;
  flex-direction: column;
}
.mr-panel header {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 28px;
  margin-bottom: 10px;
}
.mr-panel h3 {
  margin: 0;
  font-size: 0.875rem;
  font-weight: 600;
}
.mr-panel__total {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-panel__empty {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 120px;
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  text-align: center;
}
.mr-panel__empty .v-icon {
  opacity: 0.7;
}

/* 等你处理：海报卡片，数量少时也铺满一行 */
.mr-shelf {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 10px;
}
.mr-poster {
  display: flex;
  gap: 10px;
  align-items: stretch;
  padding: 8px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 10px;
  background: none;
  color: inherit;
  text-align: start;
  cursor: pointer;
  transition: background-color 0.15s, border-color 0.15s;
}
.mr-poster:hover {
  border-color: rgba(var(--v-theme-primary), 0.4);
  background: rgba(var(--v-theme-primary), 0.04);
}
.mr-poster__art {
  position: relative;
  display: grid;
  flex: none;
  place-items: center;
  width: 52px;
  aspect-ratio: 2 / 3;
  overflow: hidden;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: rgba(var(--v-theme-on-surface), 0.3);
}
.mr-poster__art img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.mr-poster__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding-top: 2px;
}
.mr-poster__title {
  display: -webkit-box;
  overflow: hidden;
  font-size: 0.8125rem;
  font-weight: 600;
  line-height: 1.35;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.mr-poster__meta {
  overflow: hidden;
  font-size: 0.6875rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mr-poster__state {
  margin-top: auto;
  font-size: 0.6875rem;
  font-weight: 600;
}
.mr-hero__latest:focus-visible,
.mr-poster:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 3px;
  border-radius: 8px;
}

/* 柱状图 */
.mr-bars {
  display: flex;
  flex: 1;
  align-items: flex-end;
  gap: 4px;
  min-height: 104px;
}
.mr-bars__col {
  position: relative;
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  height: 100%;
  min-height: 104px;
}
.mr-bars__num {
  margin-bottom: 2px;
  font-size: 0.625rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-variant-numeric: tabular-nums;
}
.mr-bars__bar {
  width: 100%;
  max-height: 84px;
  border-radius: 3px 3px 1px 1px;
  background: rgb(var(--v-theme-primary));
  opacity: 0.8;
}
.mr-bars__bar.is-zero {
  background: rgba(var(--v-theme-on-surface), 0.12);
  opacity: 1;
}
.mr-bars__axis {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
  font-size: 0.6875rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

/* 动态与排行 */
.mr-feed,
.mr-ranking {
  margin: 0;
  padding: 0;
  list-style: none;
}
.mr-feed li {
  display: grid;
  grid-template-columns: 22px 1fr auto;
  align-items: center;
  gap: 8px;
  padding: 7px 0;
  font-size: 0.8125rem;
}
.mr-feed li + li {
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-feed__icon {
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-feed p {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mr-feed strong {
  font-weight: 600;
}
.mr-feed__title {
  color: rgb(var(--v-theme-primary));
}
.mr-feed time {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  white-space: nowrap;
}
.mr-ranking li {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) 72px auto;
  align-items: center;
  gap: 10px;
  padding: 6px 0;
  font-size: 0.8125rem;
}
.mr-ranking__avatar {
  font-size: 0.75rem;
}
.mr-ranking__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mr-ranking__meter {
  height: 6px;
  overflow: hidden;
  border-radius: 3px;
  background: rgba(var(--v-theme-on-surface), 0.08);
}
.mr-ranking__meter span {
  display: block;
  height: 100%;
  border-radius: 3px;
  background: rgba(var(--v-theme-primary), 0.55);
}
.mr-ranking__meter span.is-first {
  background: rgb(var(--v-theme-primary));
}
.mr-ranking__count {
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-variant-numeric: tabular-nums;
  text-align: end;
}

@media (max-width: 1180px) {
  .mr-dash__hero,
  .mr-dash__tiles {
    grid-column: 1 / -1;
  }
  .mr-tiles {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@media (max-width: 900px) {
  .mr-dash > * {
    grid-column: 1 / -1 !important;
  }
}
@media (max-width: 600px) {
  .mr-hero__latest {
    display: none;
  }
  .mr-tiles,
  .mr-dash--compact .mr-tiles {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
