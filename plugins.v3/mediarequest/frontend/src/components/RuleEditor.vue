<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { call, clone, pluginBase, sizeText } from '../utils'

const props = defineProps({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  requests: { type: Array, default: () => [] },
})
const emit = defineEmits(['notify', 'saved'])

const base = computed(() => pluginBase(props.pluginId))
const meta = ref(null)
const schemes = ref([])
const savedJson = ref('')
const current = ref(0)
const saving = ref(false)
const importText = ref('')
const importOpen = ref(false)
const previewRid = ref(null)
const preview = ref(null)
const previewing = ref(false)
const editing = ref(null) // 正在编辑的规则 ID；其他规则以一句话显示

const scheme = computed(() => schemes.value[current.value])
const dirty = computed(() => JSON.stringify(schemes.value) !== savedJson.value)
const fieldMap = computed(() => Object.fromEntries((meta.value?.fields || []).map(f => [f.key, f])))
const groupItems = computed(() => (meta.value?.rule_groups || []).map(g => ({ title: g.media_type ? `${g.name}（${g.media_type}）` : g.name, value: g.name })))
const previewItems = computed(() => props.requests.filter(r => r.search === 'done').map(r => ({ title: `#${r.id} ${r.label}`, value: r.id })))
const matchItems = [{ title: '全部满足', value: 'all' }, { title: '任一满足', value: 'any' }]
const typeItems = ['电影', '电视剧']

/** 新规则的随机 ID。 */
const newId = () => Math.random().toString(16).slice(2, 10)

async function load() {
  try {
    const { data } = await call(props.api, 'get', `${base.value}/schemes`)
    meta.value = data
    schemes.value = clone(data.schemes)
    savedJson.value = JSON.stringify(schemes.value)
    current.value = Math.min(current.value, schemes.value.length - 1)
  } catch (error) {
    emit('notify', error.message, 'error')
  }
}

// 保存全部方案；服务端校验不通过时提示具体哪条规则有误。
async function save() {
  saving.value = true
  try {
    const { data, message } = await call(props.api, 'post', `${base.value}/schemes`, { schemes: schemes.value })
    schemes.value = clone(data)
    savedJson.value = JSON.stringify(schemes.value)
    emit('notify', message, 'success')
    emit('saved')
  } catch (error) {
    emit('notify', error.message, 'error')
  } finally {
    saving.value = false
  }
}

async function addPreset(key) {
  try {
    const { data } = await call(props.api, 'get', `${base.value}/preset`, { key })
    schemes.value.push(data)
    current.value = schemes.value.length - 1
  } catch (error) {
    emit('notify', error.message, 'error')
  }
}

function duplicate() {
  const copy = clone(scheme.value)
  copy.id = newId()
  copy.name = `${copy.name} 副本`
  copy.rules.forEach(rule => (rule.id = newId()))
  schemes.value.splice(current.value + 1, 0, copy)
  current.value += 1
}

function removeScheme() {
  if (schemes.value.length <= 1) return emit('notify', '至少保留一个方案', 'warning')
  schemes.value.splice(current.value, 1)
  current.value = Math.max(0, current.value - 1)
}

function move(list, index, step) {
  const target = index + step
  if (target < 0 || target >= list.length) return
  const [item] = list.splice(index, 1)
  list.splice(target, 0, item)
}

function addRule() {
  const rule = { id: newId(), name: '新规则', enabled: true, match: 'all', action: 'score', score: 10, conditions: [{ field: 'title', op: 'contains', value: '' }] }
  scheme.value.rules.push(rule)
  editing.value = rule.id
}

/** 一条条件读成一句话，例如“做种数 小于等于 0”。 */
function conditionText(condition) {
  const field = fieldMap.value[condition.field]
  if (!field) return ''
  const op = (meta.value?.ops?.[field.kind] || []).find(o => o.key === condition.op)
  if (field.kind === 'bool') return condition.op === 'is_true' ? field.label : `不是${field.label}`
  if (['empty', 'not_empty'].includes(condition.op)) return `${field.label}${op?.label || ''}`
  const label = (op?.label || '').replace(/（.*）/, '')
  return `${field.label} ${label} ${condition.value}`
}

/** 规则的动作标记：文字与颜色。 */
function actionBadge(rule) {
  if (rule.action === 'exclude') return { text: '排除', color: 'error' }
  if (rule.action === 'require') return { text: '不满足就排除', color: 'warning' }
  if (rule.action === 'top') return { text: '置顶', color: 'primary' }
  const score = Number(rule.score) || 0
  return { text: `${score > 0 ? '+' : ''}${score} 分`, color: score >= 0 ? 'success' : 'error' }
}

const orderLabel = key => (meta.value?.order_keys || []).find(k => k.key === key)?.label || key

function addCondition(rule) {
  rule.conditions.push({ field: 'title', op: 'contains', value: '' })
}

/** 条件可选的比较方式（随属性类型变化）。 */
function opsOf(field) {
  const kind = fieldMap.value[field]?.kind || 'text'
  return (meta.value?.ops?.[kind] || []).map(op => ({ title: op.label, value: op.key }))
}

// 换了属性后，比较方式不适用时改成该类型的第一个。
function fieldChanged(condition) {
  const ops = opsOf(condition.field)
  if (!ops.some(op => op.value === condition.op)) condition.op = ops[0]?.value
  if (fieldMap.value[condition.field]?.kind === 'bool') condition.value = ''
}

/** 这个条件是否需要填写值。 */
const needsValue = condition => fieldMap.value[condition.field]?.kind !== 'bool' && !['empty', 'not_empty'].includes(condition.op)

function addOrder() {
  const used = scheme.value.order.map(o => o.key)
  const key = (meta.value?.order_keys || []).find(k => !used.includes(k.key))?.key
  if (key) scheme.value.order.push({ key, desc: true })
}

// 用当前（未保存的）方案给某个请求已搜到的资源排一次序。
let previewSeq = 0
async function runPreview() {
  if (!previewRid.value) return
  const seq = ++previewSeq
  const forScheme = current.value
  previewing.value = true
  try {
    const { data, message } = await call(props.api, 'post', `${base.value}/preview`, { rid: previewRid.value, scheme: scheme.value })
    if (seq !== previewSeq || current.value !== forScheme) return  // 期间换了方案或又点了一次，丢掉旧结果
    preview.value = data
    if (message) emit('notify', message, 'info')
  } catch (error) {
    emit('notify', error.message, 'error')
  } finally {
    previewing.value = false
  }
}

// 导出当前方案为 JSON 文件，方便分享。
function exportScheme() {
  const blob = new Blob([JSON.stringify(scheme.value, null, 2)], { type: 'application/json' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = `求片审批方案-${scheme.value.name}.json`
  link.click()
  URL.revokeObjectURL(link.href)
}

// 导入的方案补齐编辑器要用的字段（手写或只拷了一部分的 JSON 也能打开），ID 重新生成；取值是否有效由保存时服务端校验。
const asList = value => (Array.isArray(value) ? value : [])
function normalizeImported(item) {
  if (!item?.name || !Array.isArray(item.rules)) throw new Error('不是有效的方案 JSON')
  return {
    id: newId(),
    name: String(item.name),
    types: asList(item.types),
    categories: asList(item.categories),
    rule_groups: asList(item.rule_groups),
    rules: item.rules.map(rule => ({
      id: newId(),
      name: String(rule?.name || ''),
      enabled: rule?.enabled !== false,
      match: rule?.match === 'any' ? 'any' : 'all',
      action: rule?.action || 'score',
      score: Number(rule?.score) || 0,
      conditions: asList(rule?.conditions).map(c => ({ field: c?.field || 'title', op: c?.op || 'contains', value: String(c?.value ?? '') })),
    })),
    order: asList(item.order).filter(o => o?.key).map(o => ({ key: o.key, desc: o.desc !== false })),
  }
}

// 导入一个或多个方案（粘贴 JSON）。
function importSchemes() {
  try {
    const parsed = JSON.parse(importText.value)
    const list = (Array.isArray(parsed) ? parsed : [parsed]).map(normalizeImported)
    schemes.value.push(...list)
    current.value = schemes.value.length - 1
    importOpen.value = false
    importText.value = ''
    emit('notify', `已导入 ${list.length} 个方案，检查后点“保存”生效`, 'success')
  } catch (error) {
    emit('notify', error.message, 'error')
  }
}

watch(current, () => (preview.value = null))
onMounted(load)
</script>

<template>
  <VSkeletonLoader v-if="!meta" type="article" />
  <div v-else>
    <div class="mr-schemebar">
      <div class="mr-schemebar__list" role="tablist" aria-label="规则方案">
        <button
          v-for="(item, i) in schemes"
          :key="item.id"
          type="button"
          role="tab"
          :aria-selected="i === current"
          :class="{ 'is-active': i === current }"
          @click="current = i"
        >
          {{ item.name }}
          <small>{{ item.types?.length ? item.types.join('、') : '全部类型' }}{{ item.categories?.length ? `，${item.categories.join('、')}` : '' }}</small>
        </button>
      </div>
      <VMenu>
        <template #activator="{ props: menu }">
          <VBtn v-bind="menu" variant="text" size="small" color="primary" prepend-icon="mdi-plus">新建</VBtn>
        </template>
        <VList density="compact">
          <VListSubheader>从预设新建</VListSubheader>
          <VListItem v-for="p in meta.presets" :key="p.key" :title="p.label" @click="addPreset(p.key)" />
        </VList>
      </VMenu>
      <VMenu>
        <template #activator="{ props: menu }">
          <VBtn v-bind="menu" icon="mdi-dots-horizontal" variant="text" size="small" aria-label="更多操作" />
        </template>
        <VList density="compact">
          <VListItem prepend-icon="mdi-content-copy" title="复制当前方案" @click="duplicate" />
          <VListItem prepend-icon="mdi-arrow-left" title="往前移" :disabled="current === 0" @click="move(schemes, current, -1); current = Math.max(0, current - 1)" />
          <VListItem prepend-icon="mdi-arrow-right" title="往后移" :disabled="current === schemes.length - 1" @click="move(schemes, current, 1); current = Math.min(schemes.length - 1, current + 1)" />
          <VListItem prepend-icon="mdi-import" title="导入方案" @click="importOpen = true" />
          <VListItem prepend-icon="mdi-export" title="导出当前方案" @click="exportScheme" />
          <VDivider />
          <VListItem prepend-icon="mdi-delete-outline" title="删除当前方案" base-color="error" @click="removeScheme" />
        </VList>
      </VMenu>
      <VTooltip location="bottom" max-width="320">
        <template #activator="{ props: tip }">
          <VIcon v-bind="tip" icon="mdi-help-circle-outline" size="16" class="mr-schemebar__help" />
        </template>
        搜索资源时按影片自动选方案：类型和分类都对上的优先，其次只对上类型的，都没有时用排在最前的方案。
      </VTooltip>
    </div>

    <template v-if="scheme">
      <VRow dense class="mb-5">
        <VCol cols="12" sm="6" md="3">
          <VTextField v-model="scheme.name" label="方案名称" density="compact" hide-details />
        </VCol>
        <VCol cols="12" sm="6" md="3">
          <VSelect v-model="scheme.types" :items="typeItems" label="适用类型" placeholder="全部类型" persistent-placeholder multiple chips density="compact" hide-details />
        </VCol>
        <VCol cols="12" sm="6" md="3">
          <VCombobox v-model="scheme.categories" label="适用分类" placeholder="全部分类，输入后回车" persistent-placeholder multiple chips closable-chips density="compact" hide-details />
        </VCol>
        <VCol cols="12" sm="6" md="3">
          <VSelect v-model="scheme.rule_groups" :items="groupItems" label="叠加规则组" placeholder="不叠加" persistent-placeholder multiple chips density="compact" hide-details title="先按 MoviePilot 的优先级规则组过滤再排序" />
        </VCol>
      </VRow>

      <header class="mr-section__head">
        <div>
          <h3>规则</h3>
          <p>从上到下依次判断。命中“排除”或不满足“必须满足”的资源会被去掉，“加减分”累计得分，“置顶”的排在最前。</p>
        </div>
      </header>
      <ol class="mr-rules">
        <li v-for="(rule, ri) in scheme.rules" :key="rule.id" :class="{ 'is-off': !rule.enabled, 'is-editing': editing === rule.id }">
          <div class="mr-rule">
            <VSwitch v-model="rule.enabled" color="primary" inset hide-details density="compact" class="mr-rule__switch" :aria-label="`启用规则 ${rule.name}`" />
            <div class="mr-rule__text" @click="editing = editing === rule.id ? null : rule.id">
              <div class="mr-rule__name">{{ rule.name || '未命名规则' }}</div>
              <div class="mr-rule__when">
                <template v-if="rule.conditions.length">
                  <span v-for="(condition, ci) in rule.conditions" :key="ci">
                    <em v-if="ci">{{ rule.match === 'any' ? '或' : '且' }}</em>{{ conditionText(condition) }}
                  </span>
                </template>
                <span v-else>所有资源</span>
              </div>
            </div>
            <VChip :color="actionBadge(rule).color" size="small" label variant="tonal" class="mr-rule__badge">{{ actionBadge(rule).text }}</VChip>
            <div class="mr-rule__tools">
              <VBtn icon="mdi-pencil-outline" size="small" variant="text" :color="editing === rule.id ? 'primary' : undefined" aria-label="编辑" @click="editing = editing === rule.id ? null : rule.id" />
              <VBtn icon="mdi-chevron-up" size="small" variant="text" aria-label="上移" :disabled="ri === 0" @click="move(scheme.rules, ri, -1)" />
              <VBtn icon="mdi-chevron-down" size="small" variant="text" aria-label="下移" :disabled="ri === scheme.rules.length - 1" @click="move(scheme.rules, ri, 1)" />
              <VBtn icon="mdi-delete-outline" size="small" variant="text" color="error" aria-label="删除" @click="scheme.rules.splice(ri, 1)" />
            </div>
          </div>
          <div v-if="editing === rule.id" class="mr-rule__form">
            <VRow dense>
              <VCol cols="12" md="4">
                <VTextField v-model="rule.name" label="规则名称" density="compact" hide-details />
              </VCol>
              <VCol cols="6" md="3">
                <VSelect v-model="rule.action" :items="meta.actions.map(a => ({ title: a.label, value: a.key }))" label="动作" density="compact" hide-details />
              </VCol>
              <VCol v-if="rule.action === 'score'" cols="6" md="2">
                <VTextField v-model.number="rule.score" type="number" label="分数" density="compact" hide-details />
              </VCol>
              <VCol cols="6" md="3">
                <VSelect v-model="rule.match" :items="matchItems" label="多个条件时" density="compact" hide-details />
              </VCol>
            </VRow>
            <VRow v-for="(condition, ci) in rule.conditions" :key="ci" dense align="center">
              <VCol cols="12" sm="4">
                <VSelect
                  v-model="condition.field"
                  :items="meta.fields.map(f => ({ title: f.label, value: f.key }))"
                  :label="ci ? '' : '属性'"
                  density="compact"
                  hide-details
                  @update:model-value="fieldChanged(condition)"
                />
              </VCol>
              <VCol cols="12" sm="3">
                <VSelect v-model="condition.op" :items="opsOf(condition.field)" :label="ci ? '' : '比较'" density="compact" hide-details />
              </VCol>
              <VCol cols="10" sm="4">
                <VTextField
                  v-if="needsValue(condition)"
                  v-model="condition.value"
                  :label="ci ? '' : '值'"
                  density="compact"
                  hide-details
                  :placeholder="condition.op?.includes('regex') ? '正则，不区分大小写' : condition.op === 'between' ? '如 2-10' : ''"
                />
              </VCol>
              <VCol cols="2" sm="1">
                <VBtn icon="mdi-close" size="small" variant="text" aria-label="删除条件" @click="rule.conditions.splice(ci, 1)" />
              </VCol>
            </VRow>
            <VBtn size="small" variant="text" prepend-icon="mdi-plus" class="mt-1" @click="addCondition(rule)">添加条件</VBtn>
          </div>
        </li>
      </ol>
      <VBtn variant="text" color="primary" size="small" prepend-icon="mdi-plus" class="mb-6" @click="addRule">添加规则</VBtn>

      <header class="mr-section__head">
        <div>
          <h3>排序</h3>
          <p>置顶的先排，其余按这条链依次比较，前一项相同才看下一项。</p>
        </div>
      </header>
      <div class="mr-order">
        <div v-for="(item, oi) in scheme.order" :key="oi" class="mr-order__item">
          <span v-if="oi" class="mr-order__then">然后</span>
          <VSelect v-model="item.key" :items="meta.order_keys.filter(k => k.key === item.key || !scheme.order.some(o => o.key === k.key)).map(k => ({ title: k.label, value: k.key }))" density="compact" hide-details variant="plain" class="mr-order__key" />
          <VBtn size="small" variant="tonal" :prepend-icon="item.desc ? 'mdi-sort-descending' : 'mdi-sort-ascending'" @click="item.desc = !item.desc">
            {{ item.desc ? '高到低' : '低到高' }}
          </VBtn>
          <VBtn icon="mdi-close" size="x-small" variant="text" :aria-label="`移除排序项 ${orderLabel(item.key)}`" @click="scheme.order.splice(oi, 1)" />
        </div>
        <VBtn size="small" variant="text" prepend-icon="mdi-plus" @click="addOrder">添加排序项</VBtn>
      </div>

      <VExpansionPanels variant="accordion" class="mb-4">
        <VExpansionPanel elevation="0" class="mr-preview">
          <VExpansionPanelTitle>
            <VIcon icon="mdi-eye-outline" size="18" class="me-2" />预览效果
            <span class="text-caption text-medium-emphasis ms-3">用某个请求已搜到的资源试算当前方案，不需要先保存</span>
          </VExpansionPanelTitle>
          <VExpansionPanelText>
            <div v-if="!previewItems.length" class="text-medium-emphasis text-body-2">先在某个请求里搜索一次资源，就能用它的结果预览。</div>
            <div v-else class="d-flex ga-2 align-center">
              <VSelect v-model="previewRid" :items="previewItems" label="用哪个请求的搜索结果" density="compact" hide-details style="max-width: 28rem" />
              <VBtn color="primary" variant="tonal" :loading="previewing" :disabled="!previewRid" @click="runPreview">预览</VBtn>
            </div>
            <template v-if="preview">
              <div class="text-caption text-medium-emphasis my-2">共 {{ preview.total }} 个，保留 {{ preview.kept }} 个，排除 {{ preview.dropped }} 个；下面是排在最前的 {{ preview.entries.length }} 个。</div>
              <VTable density="compact">
                <tbody>
                  <tr v-for="(entry, i) in preview.entries" :key="entry.index">
                    <td class="text-medium-emphasis">
                      <VIcon v-if="entry.top" icon="mdi-pin" size="small" color="warning" /><span v-else>{{ i + 1 }}</span>
                    </td>
                    <td>{{ entry.resource.site }}</td>
                    <td class="text-truncate" style="max-width: 30rem" :title="entry.resource.title">{{ entry.resource.title }}</td>
                    <td>{{ sizeText(entry.resource.size) }}</td>
                    <td class="text-end">{{ entry.score > 0 ? '+' : '' }}{{ entry.score }}</td>
                    <td class="text-caption text-medium-emphasis">{{ entry.reasons.map(r => `${r.rule} ${r.effect}`).join('；') }}</td>
                  </tr>
                </tbody>
              </VTable>
            </template>
          </VExpansionPanelText>
        </VExpansionPanel>
      </VExpansionPanels>

      <div class="mr-savebar">
        <span v-if="dirty" class="mr-savebar__hint">有未保存的修改</span>
        <VBtn v-if="dirty" variant="text" @click="load">放弃</VBtn>
        <VBtn color="primary" :loading="saving" :disabled="!dirty" prepend-icon="mdi-content-save" @click="save">保存方案</VBtn>
      </div>
    </template>
  </div>

  <VDialog v-model="importOpen" max-width="40rem">
    <VCard title="导入方案">
      <VCardText>
        <VTextarea v-model="importText" label="粘贴导出的方案 JSON（单个方案或方案数组）" rows="10" />
      </VCardText>
      <VCardActions>
        <VSpacer />
        <VBtn @click="importOpen = false">取消</VBtn>
        <VBtn color="primary" variant="flat" @click="importSchemes">导入</VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
@import '../styles/common.css';
.mr-schemebar {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 16px;
}
.mr-schemebar__list {
  display: flex;
  flex: 0 1 auto;
  gap: 6px;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}
.mr-schemebar__list button {
  display: flex;
  flex: none;
  flex-direction: column;
  padding: 6px 14px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 10px;
  background: none;
  color: inherit;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.3;
  text-align: start;
  cursor: pointer;
}
.mr-schemebar__list button small {
  font-size: 0.6875rem;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-schemebar__list button.is-active {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  color: rgb(var(--v-theme-primary));
}
.mr-schemebar__list button:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
}
.mr-schemebar__help {
  margin-inline-start: 4px;
  color: rgba(var(--v-theme-on-surface), var(--v-disabled-opacity));
  cursor: help;
}
.mr-preview {
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 12px !important;
  background: transparent !important;
}
.mr-savebar {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  padding: 10px 0;
  background: linear-gradient(to top, rgb(var(--v-theme-background)) 70%, transparent);
}
.mr-savebar__hint {
  margin-inline-end: auto;
  font-size: 0.8125rem;
  color: rgb(var(--v-theme-warning));
}
.mr-rules {
  margin: 0 0 12px;
  padding: 0;
  list-style: none;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 12px;
  overflow: hidden;
}
.mr-rules > li + li {
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.mr-rules > li.is-off .mr-rule__text,
.mr-rules > li.is-off .mr-rule__badge {
  opacity: 0.45;
}
.mr-rules > li.is-editing {
  background: rgba(var(--v-theme-primary), 0.05);
}
.mr-rule {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 8px 8px 14px;
}
.mr-rule__switch {
  flex: none;
}
.mr-rule__text {
  flex: 1;
  min-width: 0;
  cursor: pointer;
}
.mr-rule__name {
  font-size: 0.9375rem;
  font-weight: 600;
}
.mr-rule__when {
  overflow: hidden;
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mr-rule__when em {
  margin: 0 6px;
  font-style: normal;
  color: rgb(var(--v-theme-primary));
}
.mr-rule__badge {
  flex: none;
  font-variant-numeric: tabular-nums;
}
.mr-rule__tools {
  display: flex;
  flex: none;
}
.mr-rule__form {
  padding: 4px 16px 14px 64px;
}
.mr-order {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 4px;
  margin-bottom: 24px;
}
.mr-order__item {
  display: flex;
  align-items: center;
  gap: 6px;
}
.mr-order__then {
  margin: 0 6px;
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
.mr-order__key {
  min-width: 150px;
  font-weight: 600;
}
@media (max-width: 720px) {
  .mr-rule {
    flex-wrap: wrap;
  }
  .mr-rule__form {
    padding-inline-start: 16px;
  }
}
</style>
