import federation from '@originjs/vite-plugin-federation'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// 产物输出到插件目录的 dist/assets，供 MoviePilot 以 Vue 联邦组件加载；vue 与 vuetify 由宿主提供，不打包。
export default defineConfig({
  plugins: [
    vue(),
    federation({
      name: 'MediaRequest',
      filename: 'remoteEntry.js',
      exposes: {
        './Page': './src/components/Page.vue',
        './Config': './src/components/Config.vue',
        './AppPage': './src/components/AppPage.vue',
        './Dashboard': './src/components/Dashboard.vue',
      },
      shared: {
        vue: { requiredVersion: false, generate: false, singleton: true },
        vuetify: { requiredVersion: false, generate: false, singleton: true },
        'vuetify/styles': { requiredVersion: false, generate: false, singleton: true },
      },
      format: 'esm',
    }),
    {
      // vue、vuetify 由宿主提供：去掉联邦插件按共享依赖生成、但没有任何文件引用的副本；
      // index.html 只是 Vite 构建要求的入口，插件用不到
      name: 'drop-unused-files',
      enforce: 'post',
      generateBundle(_, bundle) {
        for (const file of Object.keys(bundle)) {
          if (file.includes('__federation_shared_') || file === 'index.html') delete bundle[file]
        }
      },
    },
  ],
  build: {
    target: 'esnext',
    minify: false,
    cssCodeSplit: true,
    outDir: '../dist',
    emptyOutDir: true,
    // 文件名不带内容指纹：MoviePilot 让浏览器长期缓存与插件版本号一致的 remoteEntry.js，
    // 同版本重新安装时，旧入口文件引用的组件文件仍然存在（组件文件每次都会向服务器确认是否更新）
    rollupOptions: {
      output: {
        entryFileNames: 'assets/[name].js',
        chunkFileNames: 'assets/[name].js',
        assetFileNames: 'assets/[name][extname]',
      },
    },
  },
  css: {
    postcss: {
      plugins: [
        {
          // 联邦组件的样式不能污染 MoviePilot：去掉来自 vuetify、@mdi 的样式，以及不属于本插件（.mr-）的
          // .v-、.mdi- 全局规则（MoviePilot 插件开发指南 8.3）
          postcssPlugin: 'host-style-filter',
          Root(root) {
            const file = root.source?.input?.file?.replaceAll('\\', '/') || ''
            if (file.includes('/node_modules/vuetify/') || file.includes('/node_modules/@mdi/')) {
              root.nodes = []
              return
            }
            root.walkRules(rule => {
              const selector = rule.selector || ''
              if (!selector.includes('.mr-') && (selector.includes('.v-') || selector.includes('.mdi-'))) rule.remove()
            })
          },
        },
        {
          postcssPlugin: 'internal:charset-removal',
          AtRule: {
            charset: atRule => {
              if (atRule.name === 'charset') atRule.remove()
            },
          },
        },
      ],
    },
  },
})
