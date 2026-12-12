import { importShared } from './__federation_fn_import.js';

const {inject,reactive} = await importShared('vue');


/** 插件接口的路径前缀。 */
const pluginBase = pluginId => `plugin/${pluginId || 'MediaRequest'}`;

/** 取出接口 {success, message, data} 中的数据；失败时抛出带提示的错误。 */
function unwrap(response) {
  if (response && Object.prototype.hasOwnProperty.call(response, 'success')) {
    if (response.success === false) throw new Error(response.message || '操作失败')
    return response.data
  }
  return response?.data ?? response
}

/** 调用插件接口并返回 {data, message}；失败时抛错。 */
async function call(api, method, url, payload) {
  const response = method === 'get' ? await api.get(url, { params: payload }) : await api.post(url, payload || {});
  return { data: unwrap(response), message: response?.message || '' }
}

/** 时间戳（秒）转成“12-10 16:05”。 */
function formatTime(seconds) {
  if (!seconds) return ''
  const date = new Date(seconds * 1000);
  const pad = value => String(value).padStart(2, '0');
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/** 距今多久：刚刚、5 分钟前、3 小时前、2 天前。 */
function timeAgo(seconds) {
  if (!seconds) return ''
  const diff = Math.max(0, Date.now() / 1000 - seconds);
  if (diff < 60) return '刚刚'
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`
  if (diff < 86400 * 30) return `${Math.floor(diff / 86400)} 天前`
  if (diff < 86400 * 365) return `${Math.floor(diff / (86400 * 30))} 个月前`
  return `${Math.floor(diff / (86400 * 365))} 年前`
}

/** GB 数转成“8.2 GB”“650 MB”。 */
function sizeText(gigabytes) {
  const value = Number(gigabytes || 0);
  if (value >= 1) return `${value.toFixed(1)} GB`
  return value > 0 ? `${Math.round(value * 1024)} MB` : ''
}

/** 资源的发布时间（秒）；没有或解析不了时为 0。 */
const pubTime = resource => (resource.pubdate ? Date.parse(resource.pubdate.replace(' ', 'T')) / 1000 || 0 : 0);

/** 请求的求片人名字，用顿号连起来。 */
const names = request => request.requesters.map(p => p.name).join('、');

/** 求片流水线各阶段的颜色与图标（名称和顺序由接口返回的 stages 给出）。颜色取宿主主题色，亮暗色都跟随 MoviePilot。 */
const stageMeta = {
  pending: { color: 'warning', icon: 'mdi-account-clock-outline' },
  approved: { color: 'info', icon: 'mdi-check-circle-outline' },
  progress: { color: 'primary', icon: 'mdi-progress-download' },
  done: { color: 'success', icon: 'mdi-filmstrip-box-multiple' },
  closed: { color: 'secondary', icon: 'mdi-close-circle-outline' },
};

/** 动态的动作描述与图标；who 是做事的人（入库类为季集说明）。 */
const activityMeta = {
  request: ['求片', 'mdi-hand-wave-outline'],
  join: ['也想看', 'mdi-account-multiple-plus-outline'],
  follow: ['求片（已在订阅中）', 'mdi-rss'],
  withdraw: ['撤回了求片', 'mdi-undo'],
  approve: ['批准下载', 'mdi-check'],
  download: ['开始下载', 'mdi-download'],
  subscribe: ['建了订阅', 'mdi-rss'],
  reject: ['拒绝了', 'mdi-close'],
  close: ['结束了', 'mdi-stop-circle-outline'],
  linked_download: ['直接下载了', 'mdi-download'],
  linked_subscribe: ['直接订阅了', 'mdi-rss'],
  sub_on: ['订阅已启用', 'mdi-play-circle-outline'],
  episodes: ['新集入库', 'mdi-television-play'],
  done: ['已入库', 'mdi-filmstrip-box'],
  completed: ['订阅完成', 'mdi-flag-checkered'],
  sub_deleted: ['订阅已删除', 'mdi-delete-outline'],
  expire: ['过期未处理', 'mdi-timer-sand-complete'],
  allow: ['获得求片权限', 'mdi-account-check-outline'],
};

/** 一条动态的展示：{icon, actor, action, title}。 */
function activityView(item) {
  const [action, icon] = activityMeta[item.kind] || [item.kind, 'mdi-circle-small'];
  const actorFirst = !['episodes', 'done', 'completed', 'sub_on', 'sub_deleted', 'expire'].includes(item.kind);
  return {
    icon,
    actor: actorFirst ? item.who : '',
    action: !actorFirst && item.who ? `${action}（${item.who}）` : action,
    title: item.title,
  }
}

/** 分钟数转成“12 分钟”“2.5 小时”“1.5 天”。 */
function durationText(minutes) {
  if (minutes === null || minutes === undefined) return '—'
  if (minutes < 60) return `${Math.max(1, Math.round(minutes))} 分钟`
  if (minutes < 1440) return `${(minutes / 60).toFixed(minutes < 600 ? 1 : 0)} 小时`
  return `${(minutes / 1440).toFixed(1)} 天`
}

/** 名字的首字，用作头像。 */
const initial = name => (name || '?').trim().slice(0, 1).toUpperCase();

// 以下三组取值与 MoviePilot 订阅编辑框一致，建出的订阅在订阅页显示相同的选项
const qualityOptions = [
  { title: '全部', value: '' },
  { title: '蓝光原盘', value: 'Blu-?Ray.+VC-?1|Blu-?Ray.+AVC|UHD.+blu-?ray.+HEVC|MiniBD' },
  { title: 'Remux', value: 'Remux' },
  { title: 'BluRay', value: 'Blu-?Ray' },
  { title: 'UHD', value: 'UHD|UltraHD' },
  { title: 'WEB-DL', value: 'WEB-?DL|WEB-?RIP' },
  { title: 'HDTV', value: 'HDTV' },
  { title: 'H265', value: '[Hx].?265|HEVC' },
  { title: 'H264', value: '[Hx].?264|AVC' },
];

const resolutionOptions = [
  { title: '全部', value: '' },
  { title: '4k', value: '4K|2160p|x2160' },
  { title: '1080p', value: '1080[pi]|x1080' },
  { title: '720p', value: '720[pi]|x720' },
];

const effectOptions = [
  { title: '全部', value: '' },
  { title: '杜比视界', value: 'Dolby[\\s.]+Vision|DOVI|[\\s.]+DV[\\s.]+' },
  { title: '杜比全景声', value: 'Dolby[\\s.]*\\+?Atmos|Atmos' },
  { title: 'HDR', value: '[\\s.]+HDR[\\s.]+|HDR10|HDR10\\+' },
  { title: 'SDR', value: '[\\s.]+SDR[\\s.]+' },
];

/** 海报地址：经 MoviePilot 的图片代理加载（按 MoviePilot 的代理设置取图），浏览器连不上 TMDB 时也能显示。 */
function posterUrl(url) {
  if (!url || !/^https?:\/\//i.test(url)) return url || ''
  return `/api/v1/system/img/1?imgurl=${encodeURIComponent(url)}`
}

/**
 * MoviePilot 前端插件 SDK（v1）：宿主通过 hostSdk 属性或注入键 moviepilot:sdk 提供。
 * 在 setup 里调用；宿主没提供某项能力时各函数退回插件自己的做法，旧版宿主也能用。
 */
function useHost(props) {
  const injected = inject('moviepilot:sdk', null);
  const legacyToast = inject('moviepilot:toast', null);
  const sdk = () => {
    const candidate = props.hostSdk ?? injected;
    return candidate && typeof candidate.supports === 'function' ? candidate : null
  };
  // 宿主没有提示条时用组件自己的：组件模板里放一个绑定 host.fallback 的 VSnackbar
  const fallback = reactive({ show: false, text: '', color: 'success' });
  return {
    fallback,
    /** 显示提示：优先用宿主的提示条。 */
    notify(text, color = 'success') {
      const toast = sdk()?.supports('ui.toast') ? sdk().ui.toast : legacyToast;
      const show = toast?.[['error', 'warning', 'info'].includes(color) ? color : 'success'];
      if (typeof show === 'function') show(text);
      else Object.assign(fallback, { show: true, text, color });
    },
    /** 打开侧边栏的审批工作台；stage、rid 用于直接定位到某个阶段或请求。走宿主导航，沿用宿主的路由权限检查。 */
    openWorkbench(pluginId, stage, rid) {
      const path = `/plugin-app/${pluginId || 'MediaRequest'}`;
      const query = Object.fromEntries(Object.entries({ stage, rid }).filter(([, v]) => v));
      if (sdk()?.supports('navigation')) return sdk().navigation.push({ path, query })
      const suffix = new URLSearchParams(query).toString();
      window.location.hash = `#${path}${suffix ? `?${suffix}` : ''}`;
    },
    /** MoviePilot 的下载目录（保存路径选项）。 */
    async downloadPaths(api) {
      if (sdk()?.supports('catalogs.downloadDirectories')) {
        const dirs = await sdk().catalogs.downloadDirectories();
        return dirs.map(d => d.downloadPath || d.path).filter(Boolean)
      }
      const result = await api.get('download/paths');
      const dirs = Array.isArray(result) ? result : result?.data || [];
      return dirs.map(d => d.save_path || d.download_path).filter(Boolean)
    },
  }
}

/**
 * 等本插件的样式表加载完：联邦组件先渲染、样式后到，直接显示会先闪一下没有样式的页面。
 * 最多等 3 秒，超时也照常显示。
 */
const assetBase = new URL(/* @vite-ignore */ '.', import.meta.url).href;  // 本插件构建产物所在目录（插件分身有自己的目录）

function stylesReady() {
  const links = [...document.querySelectorAll('link[rel="stylesheet"]')].filter(l => l.href.startsWith(assetBase));
  const pending = links.filter(l => !l.sheet);
  if (!pending.length) return Promise.resolve()
  const loaded = pending.map(l => new Promise(resolve => {
    l.addEventListener('load', resolve, { once: true });
    l.addEventListener('error', resolve, { once: true });
  }));
  return Promise.race([Promise.all(loaded), new Promise(resolve => setTimeout(resolve, 3000))])
}

/** 深拷贝可序列化的数据。 */
const clone = value => JSON.parse(JSON.stringify(value));

const _export_sfc = (sfc, props) => {
  const target = sfc.__vccOpts || sfc;
  for (const [key, val] of props) {
    target[key] = val;
  }
  return target;
};

export { _export_sfc as _, pluginBase as a, posterUrl as b, call as c, clone as d, effectOptions as e, stylesReady as f, formatTime as g, stageMeta as h, initial as i, unwrap as j, activityView as k, durationText as l, names as n, pubTime as p, qualityOptions as q, resolutionOptions as r, sizeText as s, timeAgo as t, useHost as u };
