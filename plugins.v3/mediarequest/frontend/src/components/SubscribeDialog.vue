<script setup>
import { computed, ref, watch } from 'vue'
import { QUIET, call, effectOptions, pluginBase, posterUrl, qualityOptions, resolutionOptions, useHost } from '../utils'

const props = defineProps({
  api: { type: Object, required: true },
  pluginId: { type: String, default: 'MediaRequest' },
  request: { type: Object, default: null },
  ruleGroups: { type: Array, default: () => [] },
  hostSdk: { type: Object, default: null },
})
const open = defineModel({ type: Boolean, default: false })
const emit = defineEmits(['notify', 'changed'])
const host = useHost(props)

const base = computed(() => pluginBase(props.pluginId))
const form = ref({})
const seasons = ref([])
const sites = ref([])
const downloaders = ref([])
const paths = ref([])
const saving = ref(false)

const wholeShow = computed(() => !!props.request?.whole_series)
const groupItems = computed(() =>
  props.ruleGroups
    .filter(g => !g.media_type || g.media_type === props.request?.media?.type)
    .map(g => ({ title: g.category ? `${g.name}（${g.category}）` : g.name, value: g.name })),
)

// 读取 MoviePilot 的站点、下载器与保存目录，作为订阅参数的选项；这些很少变，页面打开期间只读一次。
let optionsLoaded = false
async function loadOptions() {
  if (optionsLoaded) return
  optionsLoaded = true
  const fetch = async url => {
    try {
      const result = await props.api.get(url, QUIET)  // 这两个接口直接返回列表
      return Array.isArray(result) ? result : []
    } catch {
      return []
    }
  }
  const [siteList, clients, dirs] = await Promise.all([fetch('site/'), fetch('download/clients'), host.downloadPaths().catch(() => [])])
  sites.value = siteList.filter(s => s.is_active !== false).map(s => ({ title: s.name, value: s.id }))
  downloaders.value = [{ title: '默认', value: '' }, ...clients.map(c => ({ title: c.name, value: c.name }))]
  paths.value = [...new Set(dirs)].map(path => ({ title: path, value: path }))
}

async function submit() {
  saving.value = true
  try {
    const { enable, ...params } = form.value
    const { message } = await call(props.api, 'post', `${base.value}/subscribe`, { rid: props.request.id, seasons: seasons.value, params, enable })
    emit('notify', message || '正在建订阅', 'success')
    emit('changed')
    open.value = false
  } catch (error) {
    emit('notify', error.message, 'error')
  } finally {
    saving.value = false
  }
}

watch(open, value => {
  if (!value || !props.request) return
  form.value = {
    quality: '', resolution: '', effect: '', include: '', exclude: '', sites: [], filter_groups: [],
    downloader: '', save_path: '', best_version: false, enable: true,
  }
  // 整部剧默认选最新的一个缺失季（没有缺失信息时选最新一季）
  const candidates = props.request.missing_seasons?.length ? props.request.missing_seasons : props.request.seasons
  seasons.value = wholeShow.value ? candidates.slice(-1) : []
  loadOptions()
})
</script>

<template>
  <VDialog v-model="open" max-width="56rem" scrollable>
    <VCard v-if="request">
      <VCardItem>
        <template #prepend>
          <img v-if="request.media.poster" :src="posterUrl(request.media.poster)" alt="" class="mr-dialog-poster" />
        </template>
        <VCardTitle>建订阅：{{ request.label }}</VCardTitle>
        <VCardSubtitle>以求片人“{{ request.requesters[0]?.name }}”的名义订阅；参数与 MoviePilot 订阅编辑页一致，留空使用 MoviePilot 的默认订阅设置。</VCardSubtitle>
        <template #append>
          <VBtn icon="mdi-close" variant="text" aria-label="关闭" @click="open = false" />
        </template>
      </VCardItem>
      <VDivider />
      <VCardText>
        <div v-if="wholeShow" class="mb-4">
          <div class="text-subtitle-2 mb-1">要订阅的季（每季建一个订阅）</div>
          <VChipGroup v-model="seasons" multiple column selected-class="text-primary">
            <VChip v-for="s in request.seasons" :key="s" :value="s" filter variant="outlined">
              第{{ s }}季<span v-if="request.missing_seasons.includes(s)" class="text-caption ms-1">（缺）</span>
            </VChip>
          </VChipGroup>
          <div class="d-flex ga-2">
            <VBtn size="small" variant="text" @click="seasons = [...request.seasons]">全选</VBtn>
            <VBtn size="small" variant="text" @click="seasons = [...request.missing_seasons]">只选缺的</VBtn>
            <VBtn size="small" variant="text" @click="seasons = request.seasons.slice(-1)">只选最新</VBtn>
          </div>
        </div>
        <VRow dense>
          <VCol cols="12" md="4">
            <VSelect density="compact" v-model="form.quality" :items="qualityOptions" label="质量" />
          </VCol>
          <VCol cols="12" md="4">
            <VSelect density="compact" v-model="form.resolution" :items="resolutionOptions" label="分辨率" />
          </VCol>
          <VCol cols="12" md="4">
            <VSelect density="compact" v-model="form.effect" :items="effectOptions" label="特效" />
          </VCol>
          <VCol cols="12">
            <VAutocomplete density="compact" v-model="form.sites" :items="sites" label="订阅站点" multiple chips closable-chips hint="不选则使用全部订阅站点" persistent-hint />
          </VCol>
          <VCol cols="12" md="6">
            <VTextField density="compact" v-model="form.include" label="包含（正则）" hint="标题须匹配的关键词或正则" persistent-hint />
          </VCol>
          <VCol cols="12" md="6">
            <VTextField density="compact" v-model="form.exclude" label="排除（正则）" hint="标题匹配就跳过" persistent-hint />
          </VCol>
          <VCol cols="12">
            <VSelect density="compact" v-model="form.filter_groups" :items="groupItems" label="优先级规则组" multiple chips closable-chips hint="不选则使用 MoviePilot 的默认规则组" persistent-hint />
          </VCol>
          <VCol cols="12" md="6">
            <VSelect density="compact" v-model="form.downloader" :items="downloaders" label="下载器" />
          </VCol>
          <VCol cols="12" md="6">
            <VCombobox density="compact" v-model="form.save_path" :items="paths" label="保存目录" hint="留空自动选择" persistent-hint :return-object="false" />
          </VCol>
          <VCol cols="12" md="6">
            <VSwitch v-model="form.best_version" label="洗版" color="primary" inset hide-details />
          </VCol>
          <VCol cols="12" md="6">
            <VSwitch
              v-model="form.enable"
              :label="form.enable ? '建好后立即启用' : '建成暂停状态，稍后在订阅页启用'"
              color="primary"
              inset
              hide-details
            />
          </VCol>
        </VRow>
      </VCardText>
      <VDivider />
      <VCardActions>
        <VSpacer />
        <VBtn @click="open = false">取消</VBtn>
        <VBtn color="primary" variant="flat" :loading="saving" :disabled="wholeShow && !seasons.length" @click="submit">
          建订阅
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
@import '../styles/common.css';
</style>
