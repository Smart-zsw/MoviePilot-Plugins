<script setup>
import { computed } from 'vue'
import { initial, pubTime, sizeText, timeAgo } from '../utils'

// 资源列表里的一条资源（卡片或列表行，同 MoviePilot 搜索结果页的样式），另外标出规则得分与原因。
const props = defineProps({
  entry: { type: Object, required: true },
  layout: { type: String, default: 'card' }, // card 或 row
  icon: { type: String, default: '' },       // 站点图标，没有时显示站点首字
  disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['pick'])

const card = computed(() => props.layout === 'card')
const published = computed(() => timeAgo(pubTime(props.entry.resource)))
// 做种与下载人数：卡片放在顶部站点那一行，列表行放在右侧
const peers = computed(() => [[props.entry.resource.seeders, 'mdi-arrow-up', 'success'],
  [props.entry.resource.peers, 'mdi-arrow-down', 'warning']].filter(([count]) => count))

// 促销角标：免费绿、折扣橙、上传加成主题色，其余中性（与 MoviePilot 一致）
function promoKind(r) {
  if (!r.promo) return ''
  if (r.down === 0) return 'success'
  if (typeof r.down === 'number' && r.down < 1) return 'warning'
  if (typeof r.up === 'number' && r.up > 1) return 'primary'
  return 'muted'
}

// 标签行：顺序与配色同 MoviePilot（平台/分辨率蓝、质量主题色、编码橙、制作组绿、H&R 红、其他中性）
function tagsOf(r) {
  const tags = []
  if (r.web_source) tags.push([r.web_source, 'info'])
  if (r.edition) tags.push([r.edition, 'primary'])
  if (r.resolution) tags.push([r.resolution, 'info'])
  if (r.video) tags.push([r.video, 'warning'])
  if (r.team) tags.push([r.team, 'success'])
  ;(r.label_list || []).forEach(l => tags.push([l, 'muted']))
  if (r.hr) tags.push(['H&R', 'error'])
  if (r.freedate) tags.push([r.freedate, 'warning'])
  return tags
}

const scoreColor = e => (e.score > 0 ? 'primary' : e.score < 0 ? 'error' : undefined)
const scoreText = e => (e.score > 0 ? `+${e.score}` : String(e.score))
const pick = () => !props.disabled && emit('pick')
</script>

<template>
  <component
    :is="card ? 'VCard' : 'div'"
    :class="card ? 'mr-torrent' : 'mr-rowitem'"
    v-bind="card ? { variant: 'flat', disabled } : { role: 'button', tabindex: 0 }"
    @click="pick"
    @keyup.enter="pick"
  >
    <span v-if="promoKind(entry.resource)" class="mr-promo" :class="`mr-tone--${promoKind(entry.resource)}`">{{ entry.resource.promo }}</span>

    <!-- 站点：卡片在顶部一行带名字，列表行在左侧只放图标 -->
    <div :class="card ? 'mr-torrent__head' : 'mr-rowitem__site'" :title="entry.resource.site">
      <span class="mr-torrent__site">
        <img v-if="icon" :src="icon" alt="" class="mr-site-icon" :class="{ 'mr-site-icon--lg': !card }" />
        <span v-else class="mr-site-icon mr-site-icon--text" :class="{ 'mr-site-icon--lg': !card }">{{ initial(entry.resource.site) }}</span>
        <template v-if="card">{{ entry.resource.site }}</template>
      </span>
      <span v-if="card" class="mr-torrent__peers num">
        <span v-for="[count, arrow, color] in peers" :key="arrow"><VIcon :icon="arrow" size="14" :color="color" />{{ count }}</span>
      </span>
    </div>

    <div :class="card ? 'mr-torrent__body' : 'mr-rowitem__main'">
      <div class="mr-torrent__title">
        <VIcon v-if="entry.top" icon="mdi-pin" size="14" color="warning" class="me-1" title="规则置顶" />
        <span v-if="entry.resource.episodes" class="mr-tag mr-tone--primary me-1">{{ entry.resource.episodes }}</span>
        {{ entry.resource.title }}
      </div>
      <div v-if="entry.resource.description" class="mr-torrent__desc">{{ entry.resource.description }}</div>
      <div v-if="card && entry.resource.pubdate" class="mr-torrent__time"><VIcon icon="mdi-clock-outline" size="14" />{{ published }}</div>
      <div class="mr-tags">
        <span v-if="!card" class="mr-rowitem__meta">{{ entry.resource.site }}<template v-if="entry.resource.pubdate"> · {{ published }}</template></span>
        <span v-for="([text, tone], i) in tagsOf(entry.resource)" :key="i" class="mr-tag" :class="`mr-tone--${tone}`">{{ text }}</span>
      </div>
    </div>

    <div :class="card ? 'mr-torrent__dock' : 'mr-rowitem__side'">
      <span v-if="!card" class="mr-torrent__peers num">
        <span v-for="[count, arrow, color] in peers" :key="arrow"><VIcon :icon="arrow" size="14" :color="color" />{{ count }}</span>
      </span>
      <div class="mr-torrent__meta">
        <VTooltip location="top" :disabled="!entry.reasons.length">
          <template #activator="{ props: tip }">
            <VChip v-bind="tip" size="x-small" :color="scoreColor(entry)" variant="tonal" label>第 {{ entry.rank }} · {{ scoreText(entry) }} 分</VChip>
          </template>
          <div v-for="(reason, i) in entry.reasons" :key="i">{{ reason.rule }}：{{ reason.effect }}</div>
        </VTooltip>
        <span v-if="card" class="mr-torrent__spacer" />
        <VChip color="primary" size="x-small" variant="tonal" label class="num">{{ sizeText(entry.resource.size) }}</VChip>
        <VBtn v-if="entry.resource.page_url" icon="mdi-information-outline" size="small" variant="text" color="primary" :href="entry.resource.page_url" target="_blank" rel="noopener" aria-label="查看详情" @click.stop />
      </div>
    </div>
  </component>
</template>

<style scoped>
.num {
  font-variant-numeric: tabular-nums;
}
/* 语义色标签（MoviePilot 的配色换算成 Vuetify 主题色） */
.mr-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}
.mr-tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 6px;
  border: 1px solid;
  border-radius: 4px;
  font-size: 0.6875rem;
  line-height: 1;
  white-space: nowrap;
}
.mr-tone--primary {
  --tone: var(--v-theme-primary);
}
.mr-tone--info {
  --tone: var(--v-theme-info);
}
.mr-tone--warning {
  --tone: var(--v-theme-warning);
}
.mr-tone--success {
  --tone: var(--v-theme-success);
}
.mr-tone--error {
  --tone: var(--v-theme-error);
}
.mr-tag[class*='mr-tone--'],
.mr-promo[class*='mr-tone--'] {
  border-color: rgba(var(--tone), 0.28);
  background: rgba(var(--tone), 0.13);
  color: color-mix(in oklab, rgb(var(--tone)) 60%, rgb(var(--v-theme-on-surface)));
}
.mr-tag.mr-tone--muted,
.mr-promo.mr-tone--muted {
  border-color: rgba(var(--v-theme-on-surface), 0.1);
  background: rgba(var(--v-theme-on-surface), 0.04);
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

/* 站点图标：没有图标时用首字 */
.mr-site-icon {
  width: 20px;
  height: 20px;
  flex: none;
  border-radius: 4px;
  object-fit: contain;
}
.mr-site-icon--lg {
  width: 32px;
  height: 32px;
}
.mr-site-icon--text {
  display: inline-grid;
  place-items: center;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-size: 0.75rem;
  font-weight: 600;
}

/* 促销角标：右上角，只有左边框和下边框 */
.mr-promo {
  position: absolute;
  z-index: 3;
  top: 0;
  right: 0;
  padding: 2px 8px;
  border: 0 solid;
  border-inline-start-width: 1px;
  border-block-end-width: 1px;
  border-end-start-radius: 8px;
  font-size: 0.75rem;
  font-weight: 600;
}

/* 卡片 */
.mr-torrent {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  transition: transform 0.2s ease, border-color 0.2s ease;
}
.mr-torrent:hover {
  border-color: rgba(var(--v-theme-primary), 0.26);
  transform: translateY(-0.25rem);
}
.mr-torrent__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 64px 0 12px;
}
.mr-torrent__site {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 0.875rem;
  font-weight: 600;
}
.mr-torrent__peers {
  display: inline-flex;
  gap: 10px;
  font-size: 0.8125rem;
  font-weight: 600;
  white-space: nowrap;
}
.mr-torrent__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  padding: 10px 12px 12px;
}
.mr-torrent__title {
  font-size: 0.875rem;
  font-weight: 500;
  line-height: 1.45;
  word-break: break-all;
}
.mr-torrent__desc {
  display: -webkit-box;
  overflow: hidden;
  font-size: 0.8125rem;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.mr-torrent__time {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-torrent__dock {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: auto;
  padding: 6px 8px 6px 12px;
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

/* 列表行 */
.mr-rowitem {
  position: relative;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 12px 16px;
  cursor: pointer;
  transition: background-color 0.15s;
}
.mr-rowitem + .mr-rowitem {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.075);
}
.mr-rowitem:hover {
  background: rgba(var(--v-theme-on-surface), 0.035);
}
.mr-rowitem:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: -2px;
}
.mr-rowitem__main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding-inline-end: 56px;
}
.mr-rowitem__meta {
  margin-inline-end: 4px;
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-rowitem__side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}
@media (max-width: 600px) {
  .mr-rowitem {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .mr-rowitem__side {
    grid-column: 2;
    flex-direction: row;
    justify-content: space-between;
    align-items: center;
  }
}
@media (prefers-reduced-motion: reduce) {
  .mr-torrent {
    transition: none;
  }
}
.mr-torrent__meta {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 4px;
}
.mr-torrent__spacer {
  flex: 1;
}
.mr-rowitem__side .mr-torrent__meta {
  flex: none;
}
.mr-rowitem__site .mr-torrent__site {
  font-weight: normal;
}
</style>
