# Phase 1：分析模式 UI 重构与清理 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 分析导航从 5 个模式精简为「路径搜索（三合一）+ 差分线性分解」两个，删除 DLCT 前端与死代码，修复 ConfigCard 折叠裁切隐患，顶栏与卡片样式精修。

**Architecture:** 新增单一模式注册表 `analysisModes.ts`（router 与顶栏共同消费，消除双份维护）；`PathSearchPanel.vue` 以场景切换条 + `v-show` 宿主现有三个 panel（组件零改动、状态保留、测试全绿）；删除文件用 grep 验证零引用后 `git rm`。

**Tech Stack:** Vue 3 `<script setup>` + vue-router + Pinia + Element Plus + vitest + SCSS（`@/styles/analysis` token 体系）。

**规格依据:** `docs/superpowers/specs/2026-10-24-dl-distinguisher-research-integration-design.md` §6、§10 Phase 1。

**工作目录:** 所有前端路径相对 `/home/asuka/CryptoPlatform/frontend/`；git 命令在仓库根 `/home/asuka/CryptoPlatform/` 执行。

**范围说明:** 规格 §6「视觉精修」中与结果组件绑定的部分（结果区/空态样式、数值等宽着色、表格规范）移到 Phase 3 与流水线新组件一同落地——那些组件 Phase 1 还不存在，先做会返工。Phase 1 只做顶栏、卡片基础样式与结构性修复。

---

### Task 1: PathSearchPanel 三合一组件（路由暂不切换）

先做独立组件，此时旧三条路由仍在，应用始终可运行。

**Files:**
- Create: `src/views/analysis-modes/PathSearchPanel.vue`
- Test: `src/views/analysis-modes/PathSearchPanel.test.ts`

- [ ] **Step 1: 写失败测试**

三个被宿主 panel 用 stub 替换（它们有自己的测试套件），只测切换逻辑与状态保留：

```ts
// src/views/analysis-modes/PathSearchPanel.test.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('./AutoModePanel.vue', () => ({
  default: { template: '<div data-testid="panel-auto" />' },
}))
vi.mock('./FixedModePanel.vue', () => ({
  default: { template: '<div data-testid="panel-fixed" />' },
}))
vi.mock('./ConstraintModePanel.vue', () => ({
  default: { template: '<div data-testid="panel-constraint" />' },
}))

import PathSearchPanel from './PathSearchPanel.vue'

describe('PathSearchPanel 场景切换', () => {
  beforeEach(() => setActivePinia(createPinia()))

  function mountPanel() {
    return mount(PathSearchPanel, { global: { plugins: [] } })
  }

  it('渲染三个场景 tab，默认自动发现', () => {
    const wrapper = mountPanel()
    const tabs = wrapper.findAll('.scenario-tab')
    expect(tabs).toHaveLength(3)
    expect(tabs.map((t) => t.text())).toEqual(['自动发现', '固定路径', '约束导向'])
    expect(tabs[0].classes()).toContain('is-active')
  })

  it('点击 tab 切换可见面板；旧面板 v-show 隐藏而非销毁', async () => {
    const wrapper = mountPanel()
    expect(wrapper.find('[data-testid="panel-auto"]').isVisible()).toBe(true)
    expect(wrapper.find('[data-testid="panel-fixed"]').isVisible()).toBe(false)

    await wrapper.find('[data-testid="scenario-fixed"]').trigger('click')
    expect(wrapper.find('[data-testid="panel-fixed"]').isVisible()).toBe(true)
    expect(wrapper.find('[data-testid="panel-auto"]').isVisible()).toBe(false)
    // v-show：组件仍在 DOM 中（保状态），不是 v-if 的销毁
    expect(wrapper.find('[data-testid="panel-auto"]').exists()).toBe(true)
  })
})
```

注意：文件顶部 import 需补 `beforeEach`（`import { describe, it, expect, vi, beforeEach } from 'vitest'`）。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/views/analysis-modes/PathSearchPanel.test.ts`
Expected: FAIL（`Failed to resolve import "./PathSearchPanel.vue"`）

- [ ] **Step 3: 实现 PathSearchPanel.vue**

```vue
<!-- frontend/src/views/analysis-modes/PathSearchPanel.vue -->
<template>
  <div class="path-search-wrapper">
    <nav class="scenario-nav">
      <button
        v-for="s in scenarios"
        :key="s.key"
        type="button"
        class="scenario-tab"
        :class="{ 'is-active': active === s.key }"
        :data-testid="`scenario-${s.key}`"
        @click="active = s.key"
      >
        <component :is="s.icon" :size="14" />
        <span>{{ s.label }}</span>
      </button>
    </nav>
    <!-- v-show 保状态：切场景不丢已填参数（FixedModePanel 的差分输入等是本地 ref） -->
    <AutoModePanel v-show="active === 'auto'" />
    <FixedModePanel v-show="active === 'fixed'" />
    <ConstraintModePanel v-show="active === 'constraint'" />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Cpu, Search, Filter } from 'lucide-vue-next'
import AutoModePanel from './AutoModePanel.vue'
import FixedModePanel from './FixedModePanel.vue'
import ConstraintModePanel from './ConstraintModePanel.vue'

const scenarios = [
  { key: 'auto', label: '自动发现', icon: Cpu },
  { key: 'fixed', label: '固定路径', icon: Search },
  { key: 'constraint', label: '约束导向', icon: Filter },
] as const

type ScenarioKey = (typeof scenarios)[number]['key']
const active = ref<ScenarioKey>('auto')
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.path-search-wrapper {
  min-height: 100%;
}

.scenario-nav {
  display: flex;
  gap: $spacing-xs;
  padding: $spacing-sm var(--page-padding, 32px) 0;
  background: var(--bg-page);
  border-bottom: 1px solid var(--border);

  .scenario-tab {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 8px 16px;
    border: none;
    background: transparent;
    color: $color-text-secondary-dark;
    font-size: $font-size-base;
    cursor: pointer;
    border-radius: var(--radius-sm) var(--radius-sm) 0 0;
    border-bottom: 2px solid transparent;
    transition:
      color $transition-fast,
      border-color $transition-fast;

    &:hover {
      color: $color-text-primary-dark;
    }

    &.is-active {
      color: $color-primary;
      border-bottom-color: $color-primary;
      font-weight: $font-weight-semibold;
    }
  }
}
</style>
```

- [ ] **Step 4: 运行测试确认通过**

Run: `npx vitest run src/views/analysis-modes/PathSearchPanel.test.ts`
Expected: PASS（2 个用例）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/views/analysis-modes/PathSearchPanel.vue frontend/src/views/analysis-modes/PathSearchPanel.test.ts
git commit -m "feat(ui): PathSearchPanel 场景切换壳（自动/固定/约束三合一宿主）"
```

---

### Task 2: analysisModes 注册表 + router 重定向 + 顶栏消费

**Files:**
- Create: `src/config/analysisModes.ts`
- Test: `src/config/analysisModes.test.ts`
- Modify: `src/router/index.ts`（analysis children 段，22-60 行附近）
- Modify: `src/layout/AnalysisLayout.vue`（modes 数组与 template）

- [ ] **Step 1: 写注册表失败测试**

```ts
// src/config/analysisModes.test.ts
import { describe, it, expect } from 'vitest'
import { ANALYSIS_MODES, LEGACY_ANALYSIS_REDIRECTS } from './analysisModes'

describe('analysisModes 注册表', () => {
  it('模式 key 唯一、非空、全小写连字符', () => {
    const keys = ANALYSIS_MODES.map((m) => m.key)
    expect(keys.length).toBeGreaterThan(0)
    expect(new Set(keys).size).toBe(keys.length)
    for (const k of keys) expect(k).toMatch(/^[a-z][a-z-]*$/)
  })

  it('每个模式都有 label、title、icon 与懒加载组件', () => {
    for (const m of ANALYSIS_MODES) {
      expect(m.label).toBeTruthy()
      expect(m.title).toBeTruthy()
      expect(typeof m.component).toBe('function')
    }
  })

  it('旧路由重定向目标都指向存在的模式', () => {
    const keys = new Set(ANALYSIS_MODES.map((m) => m.key))
    const targets = Object.values(LEGACY_ANALYSIS_REDIRECTS)
    expect(targets.length).toBeGreaterThan(0)
    for (const t of targets) expect(keys.has(t)).toBe(true)
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `npx vitest run src/config/analysisModes.test.ts`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 analysisModes.ts**

```ts
// frontend/src/config/analysisModes.ts
import type { Component } from 'vue'
import { GitCompare, Route } from 'lucide-vue-next'

export interface AnalysisMode {
  /** 路由 key：/analysis/<key> */
  key: string
  /** 顶栏显示名 */
  label: string
  /** 路由 meta.title */
  title: string
  icon: Component
  /** 路由懒加载组件 */
  component: () => Promise<Component>
}

// 分析模式的唯一注册表：router 与顶栏导航都从这里生成，加新模式只改这一处。
export const ANALYSIS_MODES: AnalysisMode[] = [
  {
    key: 'path-search',
    label: '路径搜索',
    title: '路径搜索',
    icon: Route,
    component: () => import('@/views/analysis-modes/PathSearchPanel.vue'),
  },
  {
    key: 'dl-decomposition',
    label: '差分线性分解',
    title: '差分线性分解',
    icon: GitCompare,
    component: () => import('@/views/analysis-modes/DlDecompositionPanel.vue'),
  },
]

// 旧路由（三合一与 DLCT 下线前的 key）→ 新 key，保书签兼容。
// DLCT 前端已删，后端 /dlct API 保留；旧 /analysis/dlct 落到路径搜索。
export const LEGACY_ANALYSIS_REDIRECTS: Record<string, string> = {
  auto: 'path-search',
  fixed: 'path-search',
  constraint: 'path-search',
  dlct: 'path-search',
}
```

- [ ] **Step 4: 运行注册表测试确认通过**

Run: `npx vitest run src/config/analysisModes.test.ts`
Expected: PASS（3 个用例）

- [ ] **Step 5: 改 router/index.ts**

`analysis` 路由段整体替换为：

```ts
        {
          path: 'analysis',
          component: AnalysisLayout,
          children: [
            ...ANALYSIS_MODES.map((mode) => ({
              path: mode.key,
              name: `analysis-${mode.key}`,
              component: mode.component,
              meta: { title: mode.title },
            })),
            ...Object.entries(LEGACY_ANALYSIS_REDIRECTS).map(([from, to]) => ({
              path: from,
              redirect: `/analysis/${to}`,
            })),
            {
              path: '',
              redirect: `/analysis/${ANALYSIS_MODES[0].key}`,
            },
          ],
        },
```

顶部 import 增加：

```ts
import { ANALYSIS_MODES, LEGACY_ANALYSIS_REDIRECTS } from '@/config/analysisModes'
```

并删除原有的 5 段手写 analysis children（`auto`、`fixed`、`constraint`、`dl-decomposition`、`''` 空路径重定向——原文件没有 dlct 路由）。

- [ ] **Step 6: 改 layout/AnalysisLayout.vue**

template 与 script 整体替换为：

```vue
<template>
  <div class="academic-analysis-layout">
    <div class="bg-grid"></div>

    <div class="layout-container">
      <nav class="mode-top-nav">
        <router-link
          v-for="mode in ANALYSIS_MODES"
          :key="mode.key"
          :to="`/analysis/${mode.key}`"
          class="mode-tab"
          active-class="is-active"
        >
          <div class="tab-content">
            <component :is="mode.icon" :size="16" class="tab-icon" />
            <span class="tab-label">{{ mode.label }}</span>
          </div>
          <div class="active-bar"></div>
        </router-link>
        <div class="nav-filler"></div>
        <div class="system-status">SYS_READY</div>
      </nav>

      <main class="mode-body">
        <router-view v-slot="{ Component }">
          <transition name="page-fade">
            <keep-alive>
              <component :is="Component" />
            </keep-alive>
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ANALYSIS_MODES } from '@/config/analysisModes'
</script>

<style lang="scss" scoped>
@use "@/styles/analysis_layout.scss" as *;

.mode-body {
  background: var(--bg-page);
}
</style>
```

变更点：modes 数组与 lucide import 删除、`.toUpperCase()` 删除（中文标签无需大写）、`desc` 死字段随数组一起消失。

- [ ] **Step 7: 全量测试 + 类型检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run && npm run type-check`
Expected: 全部 PASS；vue-tsc 无错误。（若 FixedModePanel.test.ts / DlDecompositionPanel.test.ts 有路由相关断言失败，按失败信息修——它们不 mock router，正常不应受影响。）

- [ ] **Step 8: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/config/analysisModes.ts frontend/src/config/analysisModes.test.ts frontend/src/router/index.ts frontend/src/layout/AnalysisLayout.vue
git commit -m "feat(ui): analysisModes 单一注册表；router 与顶栏改由注册表生成，旧路由重定向"
```

---

### Task 3: 删除 DLCT 前端与死组件

Task 2 之后 router 已不引用 DLCTModePanel；layout/AnalysisLayout.vue 已重写，不再引用 Activity 图标。此时删除是纯减法。

**Files:**
- Delete: `src/views/analysis-modes/DLCTModePanel.vue`
- Delete: `src/views/analysis-modes/DLCTModePanel.test.ts`
- Delete: `src/stores/useDLCTStore.ts`
- Delete: `src/api/analyze/dlct.ts`
- Delete: `src/components/dlct/DLCTTableHeatmap.vue`
- Delete: `src/components/dlct/DLCTBiasList.vue`
- Delete: `src/components/analysis/AnalysisLayout.vue`（死组件，129 行，与 layout/ 同名）
- Delete: `src/components/analysis/AnalysisTabs.vue`（死组件，49 行）

- [ ] **Step 1: 删除前验证零引用**

Run:
```bash
cd /home/asuka/CryptoPlatform/frontend && grep -rn "DLCTModePanel\|useDLCTStore\|api/analyze/dlct\|DLCTTableHeatmap\|DLCTBiasList\|analysis/AnalysisTabs\|components/analysis/AnalysisLayout" src --include="*.vue" --include="*.ts" | grep -v "^src/views/analysis-modes/DLCTModePanel\|^src/stores/useDLCTStore\|^src/api/analyze/dlct\|^src/components/dlct/\|^src/components/analysis/AnalysisTabs\|^src/components/analysis/AnalysisLayout"
```
Expected: 无输出（剩余引用只应出现在待删除文件自身）。若有输出，先消除引用再继续。

- [ ] **Step 2: 删除文件**

```bash
cd /home/asuka/CryptoPlatform/frontend && git rm src/views/analysis-modes/DLCTModePanel.vue src/views/analysis-modes/DLCTModePanel.test.ts src/stores/useDLCTStore.ts src/api/analyze/dlct.ts src/components/dlct/DLCTTableHeatmap.vue src/components/dlct/DLCTBiasList.vue src/components/analysis/AnalysisLayout.vue src/components/analysis/AnalysisTabs.vue
```

（若 `src/components/dlct/` 删空后残留空目录，`git rm` 已自动处理。）

- [ ] **Step 3: 全量测试 + 类型检查**

Run: `npx vitest run && npm run type-check`
Expected: 全部 PASS；无类型错误。

- [ ] **Step 4: Commit**

```bash
cd /home/asuka/CryptoPlatform && git commit -m "chore(ui): 删除 DLCT 前端与两个死组件（后端 /dlct API 保留）"
```

---

### Task 4: ConfigCard 折叠修复（去掉 1200px 裁切隐患）

现状：`.card-content` 用 `max-height: 1200px; overflow: hidden` 做展开/折叠动画——内容超高被静默裁切。改为 `grid-template-rows: 0fr/1fr` 过渡；因 grid 需要单一子项，插槽外包一层 clip 容器。

**Files:**
- Modify: `src/components/analysis/ConfigCard.vue`（template 29-32 行、style 145-160 行）
- Test: `src/components/analysis/ConfigCard.test.ts`

- [ ] **Step 1: 写失败测试**

```ts
// src/components/analysis/ConfigCard.test.ts
import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ConfigCard from './ConfigCard.vue'

describe('ConfigCard 折叠', () => {
  beforeEach(() => setActivePinia(createPinia()))

  function mountCard() {
    return mount(ConfigCard, {
      props: { title: '测试卡', cardId: 'test-card' },
      slots: { default: '<div class="inner-content">内容</div>' },
    })
  }

  it('默认展开并渲染插槽内容', () => {
    const wrapper = mountCard()
    expect(wrapper.find('.card-content.collapsed').exists()).toBe(false)
    expect(wrapper.find('.inner-content').exists()).toBe(true)
  })

  it('点击标题切换 collapsed 类', async () => {
    const wrapper = mountCard()
    await wrapper.find('.card-header').trigger('click')
    expect(wrapper.find('.card-content').classes()).toContain('collapsed')
    await wrapper.find('.card-header').trigger('click')
    expect(wrapper.find('.card-content').classes()).not.toContain('collapsed')
  })

  it('折叠后内容仍留在 DOM（grid 0fr 视觉收起，不销毁状态）', async () => {
    const wrapper = mountCard()
    await wrapper.find('.card-header').trigger('click')
    expect(wrapper.find('.inner-content').exists()).toBe(true)
  })

  it('插槽外包一层 card-content-clip（overflow hidden 的 grid 子项）', () => {
    const wrapper = mountCard()
    expect(wrapper.find('.card-content > .card-content-clip').exists()).toBe(true)
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `npx vitest run src/components/analysis/ConfigCard.test.ts`
Expected: FAIL（第 4 个用例找不到 `.card-content-clip`）

- [ ] **Step 3: 修改 ConfigCard.vue**

template 中（原 29-32 行）：

```html
    <div class="card-content" :class="{ collapsed: isCollapsed }">
      <div class="card-content-clip">
        <slot></slot>
      </div>
    </div>
```

style 中删除原 `.card-content` 块（含 `max-height: 1200px`），替换为：

```scss
.card-content {
  display: grid;
  grid-template-rows: 1fr;
  padding: 0 $spacing-xl $spacing-xl;
  opacity: 1;
  transition:
    grid-template-rows $transition-base ease-out,
    opacity $transition-base ease-out,
    padding $transition-base ease-out;

  &.collapsed {
    grid-template-rows: 0fr;
    padding-bottom: 0;
    opacity: 0;
  }
}

.card-content-clip {
  min-height: 0;
  overflow: hidden;
}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `npx vitest run src/components/analysis/ConfigCard.test.ts`
Expected: PASS（4 个用例）

- [ ] **Step 5: 全量回归（三个 panel 都大量使用 ConfigCard）**

Run: `npx vitest run`
Expected: 全部 PASS

- [ ] **Step 6: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/analysis/ConfigCard.vue frontend/src/components/analysis/ConfigCard.test.ts
git commit -m "fix(ui): ConfigCard 折叠改 grid-rows 动画，移除 1200px 裁切隐患"
```

---

### Task 5: ConfigPageLayout 注释清理 + 顶栏样式精修

**Files:**
- Modify: `src/components/analysis/ConfigPageLayout.vue`（删除 1-102 行被注释的旧版模板）
- Modify: `src/styles/analysis_layout.scss`（顶栏 active/hover 精修）

- [ ] **Step 1: 删除 ConfigPageLayout.vue 头部注释块**

1-102 行是整套被注释的旧版模板（`<!-- frontend/src/...` 到 `</style> -->`），104 行起才是现行 `<template>`。保留现行部分并在文件头补回一行来源注释：

```bash
cd /home/asuka/CryptoPlatform/frontend && tail -n +104 src/components/analysis/ConfigPageLayout.vue > /tmp/cpl_body.vue && printf '<!-- frontend/src/components/analysis/ConfigPageLayout.vue -->\n\n' > src/components/analysis/ConfigPageLayout.vue && cat /tmp/cpl_body.vue >> src/components/analysis/ConfigPageLayout.vue && rm /tmp/cpl_body.vue
```

验证：

```bash
head -4 src/components/analysis/ConfigPageLayout.vue && grep -c "max-width: 1300px" src/components/analysis/ConfigPageLayout.vue
```

Expected: 第 1 行为 `<!-- frontend/src/components/analysis/ConfigPageLayout.vue -->`、第 3 行为 `<template>`；`max-width: 1300px` 出现 2 次（新版 page-header 与 page-body 各一次——若次数不同，说明切错了行，回滚重切）。

- [ ] **Step 2: 顶栏样式精修（analysis_layout.scss 的 .mode-top-nav 段）**

替换 `.mode-top-nav` 整段为（变化：active-bar 渐变、hover 色阶、标签字距、激活页签右分隔线对齐）：

```scss
.mode-top-nav {
  display: flex;
  background: #16181d;
  border-bottom: 2px solid #000;
  height: 50px;

  .mode-tab {
    position: relative;
    padding: 0 26px;
    display: flex;
    align-items: center;
    color: #94a3b8;
    text-decoration: none;
    border-right: 1px solid #2a2e37;
    transition: all 0.2s;

    .tab-content {
      display: flex;
      align-items: center;
      gap: 10px;
      .tab-label {
        font-size: 12px;
        font-family: 'JetBrains Mono';
        font-weight: 700;
        letter-spacing: 0.5px;
      }
    }

    &:hover {
      background: #22252c;
      color: #fff;
    }

    &.is-active {
      background: #fff;
      color: #000;
      border-right: 1px solid #000;
      .active-bar {
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        background: linear-gradient(90deg, #2563eb, #60a5fa);
      }
    }
  }

  .nav-filler {
    flex: 1;
  }

  .system-status {
    padding: 0 20px;
    display: flex;
    align-items: center;
    font-size: 10px;
    color: #34d399;
    font-family: 'JetBrains Mono';
    letter-spacing: 1px;
  }
}
```

- [ ] **Step 3: 类型检查 + 构建**

Run: `npx vitest run && npm run build`
Expected: 测试全绿；build 成功（vite 产物 + vue-tsc 无错）。

- [ ] **Step 4: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/analysis/ConfigPageLayout.vue frontend/src/styles/analysis_layout.scss
git commit -m "chore(ui): 清理 ConfigPageLayout 旧版注释模板；顶栏 active/hover 精修"
```

---

### Task 6: 浏览器可视化验收

**Files:** 无代码改动；发现问题回改后与修复一起提交。

- [ ] **Step 1: 起 dev server 并用浏览器过四个入口**

dev server 已在 `http://127.0.0.1:5173` 运行（如未运行：`cd frontend && npm run dev`）。逐页截图核对：

1. `/analysis/path-search` — 顶栏 2 个页签（路径搜索高亮）；场景切换条 3 个 tab；默认自动发现面板；点「固定路径」「约束导向」切换正常、切回后表单值还在。
2. `/analysis/auto` — 重定向到 path-search（书签兼容）。
3. `/analysis/dl-decomposition` — 页面正常，顶栏高亮第二项。
4. `/analysis/dlct` — 重定向到 path-search。
5. ConfigCard 折叠：在自动发现面板点「搜索策略」卡片头，折叠动画正常、无内容裁切（把权重阈值调到边界值看长 hint 不被切）。

- [ ] **Step 2: 发现问题则修复并单独提交；无问题则本任务无提交**

- [ ] **Step 3: 汇报 Phase 1 完成**

输出：改动文件清单、测试结果（`npx vitest run` 用例数）、build 结果、四条路由的行为确认。
