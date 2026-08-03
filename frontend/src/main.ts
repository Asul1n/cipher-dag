import { createApp } from 'vue'
import { createPinia } from 'pinia'
import piniaPluginPersistedState from 'pinia-plugin-persistedstate'
import ElementPlus from 'element-plus' 
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import VueKatex from 'vue3-katex'    // 注意这里是 vue3-katex
import 'katex/dist/katex.min.css'

import '@/styles/nodes.scss'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'

const app = createApp(App)
const pinia = createPinia()

pinia.use(piniaPluginPersistedState)

app.use(pinia)
app.use(router)
app.use(ElementPlus)

app.use(VueKatex, {
  globalOptions: {
    // 可以在这里配置全局的 KaTeX 参数，例如：
    throwOnError: false,
  }
})

app.mount('#app')
