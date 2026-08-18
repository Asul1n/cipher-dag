# 前端配置页面重设计实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将基础参数配置页与分析模式配置页重设计为统一、专业、浅色学术/编辑杂志风的界面，使用双栏布局、新的视觉系统，并保持现有功能不变。

**Architecture:** 在全局 CSS 变量与 SCSS 变量中定义新的视觉系统；改造 `ConfigCard` 为新的卡片组件；为每个配置页面引入统一的 `ConfigPageLayout` 双栏布局；将配置内容放在左侧，实时摘要/预览/操作放在右侧 sticky 面板。

**Tech Stack:** Vue 3, TypeScript, Element Plus, SCSS, Vite, Pinia

---

## 文件结构

| 文件 | 职责 |
|------|------|
| `frontend/src/styles/main.scss` | 全局 CSS 变量、字体栈、基础重置 |
| `frontend/src/styles/analysis/_variables.scss` | analysis 模块 SCSS 变量 |
| `frontend/src/components/analysis/ConfigCard.vue` | 重设计后的折叠配置卡片 |
| `frontend/src/components/analysis/ConfigPageLayout.vue` | 新增：统一双栏页面布局 |
| `frontend/src/components/analysis/SummaryPanel.vue` | 新增：右侧 sticky 摘要/预览/操作面板 |
| `frontend/src/components/analysis/OptionCards.vue` | 新增：选项卡单选组件 |
| `frontend/src/components/analysis/ParamCard.vue` | 新增：参数输入小卡片 |
| `frontend/src/views/BasicParamsForm.vue` | 重设计基础参数配置页 |
| `frontend/src/views/analysis-modes/AutoModePanel.vue` | 重设计自动搜索配置页 |
| `frontend/src/views/analysis-modes/FixedModePanel.vue` | 重设计固定路径验证页 |
| `frontend/src/views/analysis-modes/ConstraintModePanel.vue` | 重设计约束挖掘页 |
| `frontend/src/layout/AnalysisLayout.vue` | 调整页面内边距与导航间距 |
| `frontend/src/styles/basic_paramsform.scss` | 删除或清空（样式迁移） |

---

## Task 1: 建立全局视觉系统

**Files:**
- Modify: `frontend/src/styles/main.scss`
- Modify: `frontend/src/styles/analysis/_variables.scss`

- [ ] **Step 1: 在 `main.scss` 中新增 CSS 变量与字体栈**

```scss
// frontend/src/styles/main.scss
@import '@vue-flow/core/dist/style.css';
@import '@vue-flow/core/dist/theme-default.css';

/* ===== 全局视觉系统 ===== */
:root {
  /* 背景 */
  --bg-page: #fafaf9;
  --bg-card: #ffffff;
  --bg-subtle: #f5f5f4;
  --bg-hover: #fafaf9;

  /* 文字 */
  --text-primary: #1c1917;
  --text-secondary: #57534e;
  --text-muted: #a8a29e;

  /* 强调 */
  --accent: #0d9488;
  --accent-hover: #0f766e;
  --accent-subtle: #ccfbf1;
  --accent-text: #115e59;

  /* 边框 */
  --border: #e7e5e4;
  --border-strong: #d6d3d1;

  /* 状态 */
  --danger: #dc2626;
  --success: #16a34a;
  --warning: #f59e0b;

  /* 间距 */
  --page-padding: 32px;
  --gap-lg: 24px;
  --gap-md: 16px;
  --gap-sm: 12px;

  /* 圆角 */
  --radius-xl: 16px;
  --radius-lg: 12px;
  --radius-md: 10px;
  --radius-sm: 6px;
}

/* ===== 字体栈 ===== */
:root {
  --font-display: "Source Serif 4", Georgia, "Noto Serif SC", serif;
  --font-body: "Switzer", "Inter", -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
  --font-mono: "JetBrains Mono", "SF Mono", "Noto Sans Mono", monospace;
}

html,
body,
#app {
  height: 100%;
  margin: 0;
  padding: 0;
  overflow: hidden;
  font-family: var(--font-body);
  color: var(--text-primary);
  background: var(--bg-page);
}
```

- [ ] **Step 2: 更新 `analysis/_variables.scss` 以使用新系统**

```scss
// frontend/src/styles/analysis/_variables.scss

// 色彩系统
$color-bg-content: var(--bg-page);
$color-bg-card: var(--bg-card);
$color-bg-card-header: transparent;
$color-bg-subtle: var(--bg-subtle);

$color-primary: var(--accent);
$color-primary-hover: var(--accent-hover);
$color-primary-subtle: var(--accent-subtle);
$color-success: var(--success);
$color-warning: var(--warning);
$color-error: var(--danger);

$color-text-primary-dark: var(--text-primary);
$color-text-secondary-dark: var(--text-secondary);
$color-text-muted: var(--text-muted);
$color-text-primary-light: #e2e8f0;
$color-text-secondary-light: #94a3b8;

$color-border-light: var(--border);
$color-border-strong: var(--border-strong);

// 尺寸系统
$layout-height: calc(100vh - 64px);
$layout-tabs-height: 50px;
$layout-sidebar-width: 300px;
$layout-sidebar-collapsed: 48px;
$layout-config-min-width: 600px;

$spacing-xs: 4px;
$spacing-sm: 8px;
$spacing-md: 12px;
$spacing-lg: 16px;
$spacing-xl: 24px;
$spacing-xxl: 32px;

$radius-sm: var(--radius-sm);
$radius-md: var(--radius-md);
$radius-lg: var(--radius-lg);
$radius-xl: var(--radius-xl);

// 字体
$font-family-display: var(--font-display);
$font-family-base: var(--font-body);
$font-family-mono: var(--font-mono);

$font-size-xs: 11px;
$font-size-sm: 12px;
$font-size-base: 13px;
$font-size-md: 14px;
$font-size-lg: 18px;
$font-size-xl: 24px;

$font-weight-normal: 400;
$font-weight-medium: 500;
$font-weight-semibold: 600;
$font-weight-bold: 700;

$line-height-tight: 1.3;
$line-height-base: 1.6;
$line-height-relaxed: 1.8;

// 动画
$transition-fast: 150ms ease-in-out;
$transition-base: 250ms ease-in-out;
$transition-slow: 350ms ease-in-out;

// 阴影
$shadow-sm: 0 1px 2px rgba(28, 25, 23, 0.04);
$shadow-md: 0 4px 12px rgba(28, 25, 23, 0.06);
$shadow-lg: 0 8px 24px rgba(28, 25, 23, 0.08);
```

- [ ] **Step 3: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/styles/main.scss frontend/src/styles/analysis/_variables.scss
git commit -m "feat(styles): establish light academic visual system for config pages"
```

---

## Task 2: 重设计 ConfigCard 组件

**Files:**
- Modify: `frontend/src/components/analysis/ConfigCard.vue`

- [ ] **Step 1: 替换组件模板与样式**

```vue
<!-- frontend/src/components/analysis/ConfigCard.vue -->
<template>
  <div class="config-card">
    <div
      class="card-header"
      :class="{ collapsed: isCollapsed, collapsible: collapsible }"
      @click="toggleCollapse"
    >
      <div class="header-title">
        <span v-if="index" class="section-index">{{ formattedIndex }}</span>
        <span class="card-title">{{ title }}</span>
      </div>
      <span v-if="collapsible" class="collapse-icon" :class="{ collapsed: isCollapsed }">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="6 9 12 15 18 9"></polyline>
        </svg>
      </span>
    </div>
    <div class="card-content" :class="{ collapsed: isCollapsed }">
      <slot></slot>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useLayoutStore } from '@/stores/useLayoutStore'

interface Props {
  title: string
  cardId: string
  index?: number
  defaultCollapsed?: boolean
  collapsible?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  defaultCollapsed: false,
  collapsible: true
})

const layoutStore = useLayoutStore()

const isCollapsed = computed(() => {
  return layoutStore.isCardCollapsed(props.cardId)
})

const formattedIndex = computed(() => {
  return String(props.index).padStart(2, '0')
})

function toggleCollapse() {
  if (!props.collapsible) return
  layoutStore.toggleCard(props.cardId)
}

onMounted(() => {
  if (props.defaultCollapsed && !layoutStore.collapsedCards.has(props.cardId)) {
    layoutStore.toggleCard(props.cardId)
  }
})
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.config-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-xl);
  overflow: hidden;
  transition: border-color $transition-fast;

  &:hover {
    border-color: var(--border-strong);
  }
}

.card-header {
  padding: $spacing-lg $spacing-xl;
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: default;
  user-select: none;

  &.collapsible {
    cursor: pointer;
  }

  .header-title {
    display: flex;
    align-items: baseline;
    gap: $spacing-md;
  }

  .section-index {
    font-family: $font-family-mono;
    font-size: $font-size-md;
    font-weight: $font-weight-bold;
    color: $color-primary;
    letter-spacing: -0.5px;
  }

  .card-title {
    font-family: $font-family-base;
    font-size: $font-size-md;
    font-weight: $font-weight-semibold;
    color: $color-text-primary-dark;
  }

  .collapse-icon {
    color: $color-text-muted;
    transition: transform $transition-base;
    display: flex;
    align-items: center;

    &.collapsed {
      transform: rotate(-90deg);
    }
  }
}

.card-content {
  padding: 0 $spacing-xl $spacing-xl;
  max-height: 1200px;
  overflow: hidden;
  opacity: 1;
  transition: max-height $transition-base ease-out, opacity $transition-base ease-out, padding $transition-base ease-out;

  &.collapsed {
    max-height: 0;
    padding-bottom: 0;
    opacity: 0;
  }
}
</style>
```

- [ ] **Step 2: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/components/analysis/ConfigCard.vue
git commit -m "feat(ui): redesign ConfigCard with editorial styling and section index"
```

---

## Task 3: 新增通用布局与组件

**Files:**
- Create: `frontend/src/components/analysis/ConfigPageLayout.vue`
- Create: `frontend/src/components/analysis/SummaryPanel.vue`
- Create: `frontend/src/components/analysis/OptionCards.vue`
- Create: `frontend/src/components/analysis/ParamCard.vue`

### 3.1 ConfigPageLayout.vue

- [ ] **Step 1: 创建文件**

```vue
<!-- frontend/src/components/analysis/ConfigPageLayout.vue -->
<template>
  <div class="config-page-layout">
    <header class="page-header">
      <h1 class="page-title">{{ title }}</h1>
      <p v-if="subtitle" class="page-subtitle">{{ subtitle }}</p>
    </header>

    <div class="page-body">
      <div class="content-col">
        <slot name="content"></slot>
      </div>
      <aside class="summary-col">
        <slot name="summary"></slot>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
interface Props {
  title: string
  subtitle?: string
}

defineProps<Props>()
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.config-page-layout {
  height: 100%;
  padding: var(--page-padding);
  overflow-y: auto;
  background: var(--bg-page);
}

.page-header {
  max-width: 1300px;
  margin: 0 auto $spacing-xxl;

  .page-title {
    font-family: $font-family-display;
    font-size: $font-size-xl;
    font-weight: $font-weight-bold;
    color: $color-text-primary-dark;
    margin: 0 0 $spacing-sm;
    letter-spacing: -0.5px;
  }

  .page-subtitle {
    font-size: $font-size-base;
    color: $color-text-secondary-dark;
    margin: 0;
  }
}

.page-body {
  max-width: 1300px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1fr 360px;
  gap: var(--gap-lg);
  align-items: start;
}

.content-col {
  display: flex;
  flex-direction: column;
  gap: var(--gap-lg);
}

.summary-col {
  position: sticky;
  top: var(--page-padding);
  display: flex;
  flex-direction: column;
  gap: var(--gap-md);
}

@media (max-width: 1023px) {
  .page-body {
    grid-template-columns: 1fr 300px;
  }
}

@media (max-width: 767px) {
  .config-page-layout {
    padding: 20px;
  }

  .page-body {
    grid-template-columns: 1fr;
  }

  .summary-col {
    position: static;
    order: -1;
  }
}
</style>
```

### 3.2 SummaryPanel.vue

- [ ] **Step 2: 创建文件**

```vue
<!-- frontend/src/components/analysis/SummaryPanel.vue -->
<template>
  <div class="summary-panel">
    <div class="panel-section actions-section">
      <slot name="actions"></slot>
    </div>

    <div class="panel-section">
      <h3 class="panel-title">当前配置</h3>
      <dl class="summary-list">
        <div v-for="item in items" :key="item.label" class="summary-item">
          <dt>{{ item.label }}</dt>
          <dd>{{ item.value }}</dd>
        </div>
      </dl>
    </div>

    <div v-if="$slots.preview" class="panel-section preview-section">
      <h3 class="panel-title">配置预览</h3>
      <slot name="preview"></slot>
    </div>
  </div>
</template>

<script setup lang="ts">
interface SummaryItem {
  label: string
  value: string | number
}

interface Props {
  items: SummaryItem[]
}

defineProps<Props>()
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.summary-panel {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-xl);
  overflow: hidden;
}

.panel-section {
  padding: $spacing-lg $spacing-xl;

  & + .panel-section {
    border-top: 1px solid var(--border);
  }
}

.actions-section {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  background: var(--bg-subtle);
}

.panel-title {
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-secondary-dark;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin: 0 0 $spacing-md;
}

.summary-list {
  margin: 0;
}

.summary-item {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  padding: $spacing-sm 0;
  font-size: $font-size-base;

  & + .summary-item {
    border-top: 1px solid var(--border);
  }

  dt {
    color: $color-text-secondary-dark;
  }

  dd {
    margin: 0;
    color: $color-text-primary-dark;
    font-weight: $font-weight-medium;
    font-family: $font-family-mono;
  }
}

.preview-section {
  :deep(pre) {
    margin: 0;
    padding: $spacing-md;
    background: var(--bg-subtle);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    font-family: $font-family-mono;
    font-size: $font-size-sm;
    line-height: $line-height-base;
    overflow-x: auto;
  }
}
</style>
```

### 3.3 OptionCards.vue

- [ ] **Step 3: 创建文件**

```vue
<!-- frontend/src/components/analysis/OptionCards.vue -->
<template>
  <div class="option-cards" :class="{ vertical: direction === 'vertical' }">
    <div
      v-for="option in options"
      :key="option.value"
      class="option-card"
      :class="{ active: modelValue === option.value }"
      @click="select(option.value)"
    >
      <span class="option-indicator"></span>
      <div class="option-body">
        <div class="option-title">{{ option.label }}</div>
        <div v-if="option.desc" class="option-desc">{{ option.desc }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
interface Option {
  value: string
  label: string
  desc?: string
}

interface Props {
  modelValue: string
  options: Option[]
  direction?: 'horizontal' | 'vertical'
}

const props = withDefaults(defineProps<Props>(), {
  direction: 'horizontal'
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

function select(value: string) {
  emit('update:modelValue', value)
}
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.option-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: $spacing-md;

  &.vertical {
    grid-template-columns: 1fr;
  }
}

.option-card {
  position: relative;
  padding: $spacing-md $spacing-lg;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: border-color $transition-fast, background $transition-fast;

  &:hover {
    border-color: var(--border-strong);
  }

  &.active {
    border-color: $color-primary;
    background: $color-primary-subtle;

    .option-indicator {
      transform: scale(1);
    }

    .option-title {
      color: $color-primary;
    }
  }
}

.option-indicator {
  position: absolute;
  top: $spacing-md;
  right: $spacing-md;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: $color-primary;
  transform: scale(0);
  transition: transform $transition-base;
}

.option-title {
  font-size: $font-size-md;
  font-weight: $font-weight-semibold;
  color: $color-text-primary-dark;
  margin-bottom: 4px;
}

.option-desc {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;
}
</style>
```

### 3.4 ParamCard.vue

- [ ] **Step 4: 创建文件**

```vue
<!-- frontend/src/components/analysis/ParamCard.vue -->
<template>
  <div class="param-card">
    <div class="param-header">
      <el-icon v-if="icon" class="param-icon"><component :is="icon" /></el-icon>
      <span class="param-label">{{ label }}</span>
    </div>
    <div class="param-body">
      <slot></slot>
      <span v-if="unit" class="param-unit">{{ unit }}</span>
    </div>
    <div v-if="hint" class="param-hint">{{ hint }}</div>
  </div>
</template>

<script setup lang="ts">
import type { Component } from 'vue'

interface Props {
  label: string
  icon?: Component
  unit?: string
  hint?: string
}

defineProps<Props>()
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.param-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: $spacing-lg;
  transition: border-color $transition-fast;

  &:hover,
  &:has(:focus) {
    border-color: $color-primary;
  }
}

.param-header {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  margin-bottom: $spacing-md;

  .param-icon {
    color: $color-primary;
    font-size: 18px;
  }

  .param-label {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
  }
}

.param-body {
  display: flex;
  align-items: center;
  gap: $spacing-sm;

  :deep(.el-input-number) {
    flex: 1;
  }

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.param-unit {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  font-weight: $font-weight-medium;
}

.param-hint {
  margin-top: $spacing-sm;
  font-size: $font-size-xs;
  color: $color-text-muted;
}
</style>
```

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/components/analysis/ConfigPageLayout.vue \
  frontend/src/components/analysis/SummaryPanel.vue \
  frontend/src/components/analysis/OptionCards.vue \
  frontend/src/components/analysis/ParamCard.vue
git commit -m "feat(ui): add shared config page layout and input components"
```

---

## Task 4: 重设计基础参数配置页

**Files:**
- Modify: `frontend/src/views/BasicParamsForm.vue`
- Delete/Truncate: `frontend/src/styles/basic_paramsform.scss`

- [ ] **Step 1: 重写 `BasicParamsForm.vue`**

```vue
<!-- frontend/src/views/BasicParamsForm.vue -->
<template>
  <ConfigPageLayout title="算法基本参数" subtitle="定义分组结构、轮数与算法标识。">
    <template #content>
      <ConfigCard title="算法标识" cardId="algorithm-identity" :index="1">
        <el-form label-position="top" class="config-form">
          <el-form-item label="算法名称">
            <el-input
              v-model="local.algorithmName"
              placeholder="例如: ChaCha, AES, LEA, Speck"
              @input="syncToStore"
            >
              <template #prefix>
                <el-icon><Cpu /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item label="算法描述（可选）">
            <el-input
              v-model="local.note"
              type="textarea"
              :rows="2"
              placeholder="例如: 256-bit block cipher with 32 rounds"
              @input="syncToStore"
            />
          </el-form-item>
        </el-form>
      </ConfigCard>

      <ConfigCard title="几何参数" cardId="geometry-params" :index="2">
        <div class="param-grid">
          <ParamCard label="分组长度" :icon="Grid" unit="bits" hint="标准值: 64, 128, 256, 512">
            <el-input-number
              v-model="local.blockSize"
              :min="16"
              :max="512"
              :step="16"
              @change="syncToStore"
              class="full-width"
            />
          </ParamCard>

          <ParamCard label="分支数" :icon="Share" unit="个" hint="应能整除分组长度">
            <el-input-number
              v-model="local.branchNum"
              :min="1"
              :max="32"
              :step="1"
              @change="syncToStore"
              class="full-width"
            />
          </ParamCard>

          <ParamCard label="轮数" :icon="Refresh" unit="轮" hint="建议: 测试时用 2-5 轮">
            <el-input-number
              v-model="local.roundNum"
              :min="1"
              :max="64"
              :step="1"
              @change="syncToStore"
              class="full-width"
            />
          </ParamCard>
        </div>

        <div v-if="computedWordSize" class="computed-result">
          <el-icon><Operation /></el-icon>
          <div class="computed-info">
            <span class="computed-label">每分支字长</span>
            <span class="computed-value">{{ computedWordSize }} bits</span>
          </div>
        </div>
      </ConfigCard>

      <ConfigCard title="快速模板" cardId="quick-templates" :index="3" :defaultCollapsed="true">
        <div class="template-grid">
          <div
            v-for="template in algorithmTemplates"
            :key="template.name"
            class="template-card"
            @click="applyTemplate(template)"
          >
            <div class="template-icon">{{ template.icon }}</div>
            <div class="template-info">
              <div class="template-name">{{ template.name }}</div>
              <div class="template-desc">{{ template.desc }}</div>
            </div>
          </div>
        </div>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="handleSave" :loading="saving">
            <el-icon><Check /></el-icon>
            <span>保存配置</span>
          </el-button>
          <el-button class="secondary-action" @click="handleReset">
            <el-icon><RefreshRight /></el-icon>
            <span>重置</span>
          </el-button>
        </template>

        <template #preview>
          <div class="preview-block">
            <div class="preview-header">
              <span class="preview-label">JSON CONFIG</span>
              <el-button size="small" text @click="copyConfig">
                <el-icon><DocumentCopy /></el-icon>
                复制
              </el-button>
            </div>
            <pre class="preview-code">{{ prettyParams }}</pre>
          </div>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Cpu,
  Grid,
  Share,
  Refresh,
  DocumentCopy,
  Check,
  RefreshRight,
  Operation
} from '@element-plus/icons-vue'
import { useBasicParamsForm } from '@/composables/useBasicParamsForm'
import { useNodeStore } from '@/stores/useNodeStore'
import { ElMessage } from 'element-plus'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'

const { formRef, local, rules, syncToStore, onReset, store } = useBasicParamsForm()
const saving = ref(false)
const nodeStore = useNodeStore()

const algorithmTemplates = [
  { name: 'ChaCha', icon: '🔐', desc: '256-bit, 16 branches, 20 rounds', config: { algorithmName: 'ChaCha', blockSize: 512, branchNum: 16, roundNum: 20 } },
  { name: 'AES', icon: '🔒', desc: '128-bit, 4 branches, 10 rounds', config: { algorithmName: 'AES', blockSize: 128, branchNum: 4, roundNum: 10 } },
  { name: 'LEA', icon: '🛡️', desc: '128-bit, 4 branches, 24 rounds', config: { algorithmName: 'LEA', blockSize: 128, branchNum: 4, roundNum: 24 } },
  { name: 'SPECK', icon: '⚙️', desc: '32-bit, 2 branches, 22 rounds', config: { algorithmName: 'SPECK', blockSize: 32, branchNum: 2, roundNum: 22 } },
  { name: 'SIMON', icon: '🔷', desc: '64-bit, 2 branches, 32 rounds', config: { algorithmName: 'SIMON', blockSize: 64, branchNum: 2, roundNum: 32 } },
  { name: 'Custom', icon: '✏️', desc: '自定义配置', config: { algorithmName: 'Custom', blockSize: 64, branchNum: 2, roundNum: 4 } }
]

const computedWordSize = computed(() => {
  if (local.blockSize && local.branchNum && local.blockSize % local.branchNum === 0) {
    return local.blockSize / local.branchNum
  }
  return null
})

const prettyParams = computed(() => JSON.stringify(store.config, null, 2))

const summaryItems = computed(() => [
  { label: '算法名称', value: local.algorithmName || '-' },
  { label: '分组长度', value: `${local.blockSize || 0} bits` },
  { label: '分支数', value: local.branchNum || 0 },
  { label: '轮数', value: `${local.roundNum || 0} 轮` },
  { label: '每分支字长', value: computedWordSize.value ? `${computedWordSize.value} bits` : '-' }
])

function applyTemplate(template: typeof algorithmTemplates[0]) {
  Object.assign(local, template.config)
  syncToStore()
  ElMessage.success(`已加载 ${template.name} 模板`)
}

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    syncToStore()
    if (computedWordSize.value && computedWordSize.value > 0) {
      nodeStore.updateAllNodesBitwidth(computedWordSize.value)
    }
    ElMessage.success('配置已保存')
  } catch (error) {
    console.error('Validate error:', error)
  } finally {
    saving.value = false
  }
}

function handleReset() {
  onReset()
  ElMessage.info('已重置配置')
}

function copyConfig() {
  navigator.clipboard.writeText(prettyParams.value)
  ElMessage.success('已复制到剪贴板')
}
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.config-form {
  :deep(.el-form-item) {
    margin-bottom: $spacing-lg;
  }

  :deep(.el-form-item__label) {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    padding-bottom: $spacing-xs;
  }

  :deep(.el-input__wrapper),
  :deep(.el-textarea__inner) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.param-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: $spacing-lg;
  margin-bottom: $spacing-lg;
}

.computed-result {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-lg;
  background: $color-primary-subtle;
  border: 1px solid rgba($color-primary, 0.2);
  border-radius: var(--radius-lg);

  .el-icon {
    font-size: 20px;
    color: $color-primary;
  }

  .computed-label {
    font-size: $font-size-sm;
    color: $color-text-secondary-dark;
    margin-right: $spacing-sm;
  }

  .computed-value {
    font-size: $font-size-lg;
    font-weight: $font-weight-bold;
    color: $color-primary;
    font-family: $font-family-mono;
  }
}

.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: $spacing-md;
}

.template-card {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: border-color $transition-fast, transform $transition-fast;

  &:hover {
    border-color: $color-primary;
    transform: translateY(-2px);
  }

  .template-icon {
    font-size: 24px;
    width: 44px;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--bg-subtle);
    border-radius: var(--radius-md);
  }

  .template-name {
    font-size: $font-size-md;
    font-weight: $font-weight-semibold;
    color: $color-text-primary-dark;
  }

  .template-desc {
    font-size: $font-size-xs;
    color: $color-text-muted;
    margin-top: 2px;
  }
}

.preview-block {
  .preview-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: $spacing-sm;

    .preview-label {
      font-size: $font-size-xs;
      font-weight: $font-weight-semibold;
      color: $color-text-muted;
      letter-spacing: 0.5px;
    }
  }

  .preview-code {
    color: $color-text-secondary-dark;
  }
}

.primary-action {
  width: 100%;
  height: 44px;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.secondary-action {
  width: 100%;
  height: 40px;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.full-width {
  width: 100%;
}

@media (max-width: 1023px) {
  .param-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 767px) {
  .param-grid {
    grid-template-columns: 1fr;
  }

  .template-grid {
    grid-template-columns: 1fr;
  }
}
</style>
```

- [ ] **Step 2: 清空 `frontend/src/styles/basic_paramsform.scss`**

```scss
// frontend/src/styles/basic_paramsform.scss
// 样式已迁移至组件 scoped styles 与全局变量，本文件保留为空以避免破坏既有 import。
```

- [ ] **Step 3: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/views/BasicParamsForm.vue frontend/src/styles/basic_paramsform.scss
git commit -m "feat(ui): redesign BasicParamsForm with two-column editorial layout"
```

---

## Task 5: 重设计自动搜索配置页

**Files:**
- Modify: `frontend/src/views/analysis-modes/AutoModePanel.vue`

- [ ] **Step 1: 重写文件**

```vue
<!-- frontend/src/views/analysis-modes/AutoModePanel.vue -->
<template>
  <ConfigPageLayout title="自动搜索模式" subtitle="全局扫描候选路线，自动发现最优差分或线性特征。">
    <template #content>
      <ConfigCard title="分析类型" cardId="auto-analysis-type" :index="1">
        <OptionCards
          v-model="store.autoParams.analysisType"
          :options="analysisTypeOptions"
        />
        <p class="type-description">{{ analysisTypeDescription }}</p>
      </ConfigCard>

      <ConfigCard title="搜索策略" cardId="auto-search-strategy" :index="2">
        <div class="strategy-grid">
          <ParamCard label="权重阈值" unit="max" hint="较小的值会找到更优的路径">
            <el-input-number
              v-model="store.autoParams.maxWeight"
              :min="1"
              :max="512"
              :step="1"
              class="full-width"
            />
          </ParamCard>

          <div class="strategy-option">
            <label class="strategy-label">返回模式</label>
            <OptionCards
              v-model="store.autoParams.searchMode"
              :options="searchModeOptions"
              direction="vertical"
            />
          </div>
        </div>
      </ConfigCard>

      <ConfigCard title="求解引擎" cardId="auto-solver-engine" :index="3">
        <OptionCards
          v-model="store.solverConfig.engine"
          :options="engineOptions"
        />

        <transition name="expand">
          <div v-if="store.solverConfig.engine === 'milp'" class="milp-config">
            <el-form label-position="top" class="config-form">
              <el-form-item label="优化目标">
                <el-select v-model="store.solverConfig.objective" class="full-width">
                  <el-option label="最大化概率" value="max_probability" />
                  <el-option label="最小化 S-box 数量" value="min_active_sbox" />
                </el-select>
              </el-form-item>

              <div class="param-row">
                <ParamCard label="求解超时" unit="秒" hint="范围 30-3600">
                  <el-input-number
                    v-model="store.solverConfig.timeout"
                    :min="30"
                    :max="3600"
                    :step="30"
                    class="full-width"
                  />
                </ParamCard>
              </div>

              <el-form-item label="最优解间隔">
                <el-slider
                  v-model="store.solverConfig.gap"
                  :min="0"
                  :max="0.1"
                  :step="0.01"
                  :format-tooltip="formatGap"
                />
              </el-form-item>
            </el-form>
          </div>
        </transition>
      </ConfigCard>

      <ConfigCard title="方法论说明" cardId="auto-methodology" :index="4" :defaultCollapsed="true">
        <div class="methodology-content">
          <p v-if="store.autoParams.analysisType === 'diff'">
            自动差分分析通过搜索所有可能的输入差分，找到概率最高的差分路径。
          </p>
          <p v-else>
            自动线性分析通过搜索所有可能的线性掩码，找到偏差最显著的线性特征。
          </p>
          <div class="formula-box">
            <span v-if="store.autoParams.analysisType === 'diff'">
              $$ \max_{\Delta X, \Delta Y} Pr[\Delta X \to \Delta Y] $$
            </span>
            <span v-else>
              $$ \max_{\Gamma X, \Gamma Y} |Bias(\Gamma X \cdot X \oplus \Gamma Y \cdot Y)| $$
            </span>
          </div>
          <ul class="doc-notes">
            <li>自动探索最佳传播路径</li>
            <li>支持 ARX 和 SPN 类算法</li>
            <li>可结合用户约束进行定向搜索</li>
          </ul>
        </div>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="submitAnalysis">
            <el-icon><VideoPlay /></el-icon>
            <span>启动自动搜索</span>
          </el-button>
          <el-button class="secondary-action" @click="onConstraintConfig">
            <el-icon><Setting /></el-icon>
            <span>高级约束</span>
          </el-button>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>

  <ConstraintManager />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Setting, VideoPlay } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

const analysisTypeOptions = [
  { value: 'diff', label: '差分分析', desc: '搜索最优差分路径' },
  { value: 'linear', label: '线性分析', desc: '搜索最优线性特征' }
]

const searchModeOptions = [
  { value: 'best', label: '最佳路径', desc: '仅返回概率最高的一条' },
  { value: 'all', label: '所有路径', desc: '返回所有满足阈值的路线' }
]

const engineOptions = [
  { value: 'stp', label: 'STP', desc: '基于位向量的 SMT 求解器' },
  { value: 'milp', label: 'MILP', desc: '混合整数线性规划' }
]

const analysisTypeDescription = computed(() =>
  store.autoParams.analysisType === 'diff'
    ? '自动搜索最优差分路径，计算差分概率。'
    : '自动搜索最优线性特征，计算线性偏差。'
)

const formatGap = (val: number) => `${(val * 100).toFixed(0)}%`

const summaryItems = computed(() => [
  { label: '分析类型', value: store.autoParams.analysisType === 'diff' ? '差分分析' : '线性分析' },
  { label: '返回模式', value: store.autoParams.searchMode === 'best' ? '最佳路径' : '所有路径' },
  { label: '求解引擎', value: store.solverConfig.engine.toUpperCase() },
  { label: '权重阈值', value: store.autoParams.maxWeight }
])

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}

async function submitAnalysis() {
  if (store.autoParams.analysisType === 'linear') {
    await linearService.startLinearAnalysis('auto')
  } else {
    await diffService.startDifferentialAnalysis('auto')
  }
}
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.type-description {
  margin: $spacing-md 0 0;
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  padding-left: $spacing-md;
  border-left: 3px solid $color-primary;
}

.strategy-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: $spacing-lg;
}

.strategy-option {
  .strategy-label {
    display: block;
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    margin-bottom: $spacing-md;
  }
}

.milp-config {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);
}

.config-form {
  :deep(.el-form-item) {
    margin-bottom: $spacing-lg;
  }

  :deep(.el-form-item__label) {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    padding-bottom: $spacing-xs;
  }

  :deep(.el-input__wrapper),
  :deep(.el-select .el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.param-row {
  margin-bottom: $spacing-lg;
}

.methodology-content {
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;

  p {
    margin-bottom: $spacing-md;
  }
}

.formula-box {
  background: var(--bg-subtle);
  padding: $spacing-lg;
  margin: $spacing-md 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  text-align: center;
  font-family: $font-family-mono;
}

.doc-notes {
  padding-left: $spacing-lg;
  margin: $spacing-md 0 0;

  li {
    margin-bottom: $spacing-sm;
  }
}

.primary-action,
.secondary-action {
  width: 100%;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.primary-action {
  height: 44px;
}

.secondary-action {
  height: 40px;
}

.full-width {
  width: 100%;
}

.expand-enter-active,
.expand-leave-active {
  transition: opacity $transition-base, transform $transition-base;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

@media (max-width: 1023px) {
  .strategy-grid {
    grid-template-columns: 1fr;
  }
}
</style>
```

- [ ] **Step 2: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/views/analysis-modes/AutoModePanel.vue
git commit -m "feat(ui): redesign AutoModePanel with option cards and sticky summary"
```

---

## Task 6: 重设计固定路径验证页

**Files:**
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.vue`

- [ ] **Step 1: 重写文件**

```vue
<!-- frontend/src/views/analysis-modes/FixedModePanel.vue -->
<template>
  <ConfigPageLayout title="固定路径验证" subtitle="固定输入输出条件，验证特定的差分或线性传播路径。">
    <template #content>
      <ConfigCard title="分析类型" cardId="fixed-analysis-type" :index="1">
        <OptionCards
          v-model="store.fixedParams.analysisType"
          :options="analysisTypeOptions"
        />
        <p class="type-description">{{ analysisTypeDescription }}</p>
      </ConfigCard>

      <ConfigCard title="路径约束" cardId="fixed-path-constraints" :index="2">
        <div class="constraint-group">
          <label class="group-label">{{ inputLabel }}</label>
          <div class="input-combo">
            <el-select v-model="inputFormat" class="format-select">
              <el-option label="HEX" value="hex" />
              <el-option label="BIN" value="bin" />
              <el-option label="DEC" value="dec" />
            </el-select>
            <el-input
              v-model="inputValue"
              :placeholder="inputPlaceholder"
              @input="handleInputChange"
            >
              <template #prefix>
                <span class="format-prefix">{{ formatPrefix }}</span>
              </template>
            </el-input>
          </div>
          <p class="input-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ inputHint }}</span>
          </p>
        </div>

        <div class="constraint-group">
          <label class="group-label">{{ outputLabel }}</label>
          <div class="input-combo">
            <el-select v-model="outputFormat" class="format-select">
              <el-option label="HEX" value="hex" />
              <el-option label="BIN" value="bin" />
              <el-option label="DEC" value="dec" />
            </el-select>
            <el-input
              v-model="outputValue"
              :placeholder="outputPlaceholder"
              @input="handleOutputChange"
            >
              <template #prefix>
                <span class="format-prefix">{{ outputFormatPrefix }}</span>
              </template>
            </el-input>
          </div>
          <p class="input-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ outputHint }}</span>
          </p>
        </div>
      </ConfigCard>

      <ConfigCard title="搜索参数" cardId="fixed-search-params" :index="3" :defaultCollapsed="true">
        <div class="param-grid">
          <ParamCard label="搜索深度" unit="轮" hint="范围 1-32">
            <el-input-number
              v-model="store.fixedParams.searchDepth"
              :min="1"
              :max="32"
              :step="1"
              class="full-width"
            />
          </ParamCard>

          <ParamCard label="最大活跃 S-box 数" unit="个" hint="范围 0-100">
            <el-input-number
              v-model="store.fixedParams.maxActiveSBoxes"
              :min="0"
              :max="100"
              :step="1"
              class="full-width"
            />
          </ParamCard>
        </div>

        <div class="threshold-row">
          <label class="group-label">概率阈值</label>
          <el-input v-model="store.fixedParams.threshold" placeholder="例如: 2^-32" />
        </div>
      </ConfigCard>

      <ConfigCard title="方法论说明" cardId="fixed-methodology" :index="4" :defaultCollapsed="true">
        <div class="methodology-content">
          <p v-if="store.fixedParams.analysisType === 'diff'">
            差分分析通过追踪输入输出差分的传播路径，计算差分概率。
          </p>
          <p v-else>
            线性分析通过追踪线性掩码的传播，寻找具有显著偏差的线性特征。
          </p>
          <div class="formula-box">
            <span v-if="store.fixedParams.analysisType === 'diff'">
              $$ Pr[\Delta X \to \Delta Y] = \sum_{path} \prod_{i} p_i $$
            </span>
            <span v-else>
              $$ |Bias(\Gamma X \cdot X \oplus \Gamma Y \cdot Y)| $$
            </span>
          </div>
          <ul class="doc-notes">
            <li>支持 16/32/64/128 位分组算法</li>
            <li>自动识别活跃 S-box</li>
            <li>支持 ARX 和 SPN 结构</li>
          </ul>
        </div>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="submitAnalysis">
            <el-icon><VideoPlay /></el-icon>
            <span>执行验证</span>
          </el-button>
          <el-button class="secondary-action" @click="onConstraintConfig">
            <el-icon><Setting /></el-icon>
            <span>高级约束</span>
          </el-button>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>

  <ConstraintManager />
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Setting, VideoPlay, InfoFilled } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'
import { ElMessage } from 'element-plus'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

const inputValue = ref(store.fixedParams.inputDiff || '0x0001')
const outputValue = ref(store.fixedParams.outputDiff || '0x1000')
const inputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const outputFormat = ref<'hex' | 'bin' | 'dec'>('hex')

const analysisTypeOptions = [
  { value: 'diff', label: '差分分析', desc: '追踪差分传播路径' },
  { value: 'linear', label: '线性分析', desc: '追踪线性掩码传播' }
]

const inputLabel = computed(() => store.fixedParams.analysisType === 'diff' ? '输入差分' : '输入掩码')
const outputLabel = computed(() => store.fixedParams.analysisType === 'diff' ? '输出差分' : '输出掩码')
const analysisTypeDescription = computed(() =>
  store.fixedParams.analysisType === 'diff'
    ? '追踪差分传播路径，计算差分概率。'
    : '追踪线性掩码传播，寻找线性特征。'
)

const inputPlaceholder = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '例如: 80000000'
    case 'bin': return '例如: 1000...'
    case 'dec': return '例如: 2147483648'
  }
})

const outputPlaceholder = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '例如: 00000001'
    case 'bin': return '例如: 0001...'
    case 'dec': return '例如: 1'
  }
})

const inputHint = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '十六进制格式，输入 0-9 和 A-F'
    case 'bin': return '二进制格式，输入 0 和 1'
    case 'dec': return '十进制格式，输入纯数字'
  }
})

const outputHint = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '十六进制格式，输入 0-9 和 A-F'
    case 'bin': return '二进制格式，输入 0 和 1'
    case 'dec': return '十进制格式，输入纯数字'
  }
})

const formatPrefix = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
})

const outputFormatPrefix = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
})

const summaryItems = computed(() => [
  { label: '分析类型', value: store.fixedParams.analysisType === 'diff' ? '差分分析' : '线性分析' },
  { label: inputLabel.value, value: store.fixedParams.inputDiff || '-' },
  { label: outputLabel.value, value: store.fixedParams.outputDiff || '-' },
  { label: '搜索深度', value: `${store.fixedParams.searchDepth || 0} 轮` }
])

function handleInputChange() {
  const value = inputValue.value.trim()
  if (!validate(value, inputFormat.value)) return
  store.fixedParams.inputDiff = `0x${convertToHex(value, inputFormat.value)}`
}

function handleOutputChange() {
  const value = outputValue.value.trim()
  if (!validate(value, outputFormat.value)) return
  store.fixedParams.outputDiff = `0x${convertToHex(value, outputFormat.value)}`
}

function validate(value: string, format: 'hex' | 'bin' | 'dec'): boolean {
  if (format === 'hex' && !/^[0-9A-Fa-f]+$/.test(value)) {
    ElMessage.warning('请输入有效的十六进制数')
    return false
  }
  if (format === 'bin' && !/^[01]+$/.test(value)) {
    ElMessage.warning('请输入有效的二进制数')
    return false
  }
  if (format === 'dec' && !/^\d+$/.test(value)) {
    ElMessage.warning('请输入有效的十进制数')
    return false
  }
  return true
}

function convertToHex(value: string, format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return value.toUpperCase()
    case 'bin': return parseInt(value, 2).toString(16).toUpperCase()
    case 'dec': return parseInt(value, 10).toString(16).toUpperCase()
  }
}

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}

async function submitAnalysis() {
  try {
    if (store.fixedParams.analysisType === 'linear') {
      await linearService.startLinearAnalysis('fixed')
    } else {
      await diffService.startDifferentialAnalysis('fixed')
    }
  } catch (error) {
    console.error('分析执行失败:', error)
  }
}
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.type-description {
  margin: $spacing-md 0 0;
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  padding-left: $spacing-md;
  border-left: 3px solid $color-primary;
}

.constraint-group {
  & + .constraint-group {
    margin-top: $spacing-xl;
    padding-top: $spacing-xl;
    border-top: 1px solid var(--border);
  }
}

.group-label {
  display: block;
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-secondary-dark;
  margin-bottom: $spacing-md;
}

.input-combo {
  display: flex;
  gap: $spacing-sm;

  .format-select {
    width: 100px;
    flex-shrink: 0;
  }

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }

  .format-prefix {
    color: $color-text-muted;
    font-weight: $font-weight-semibold;
    font-family: $font-family-mono;
  }
}

.input-hint {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  margin: $spacing-sm 0 0;
  font-size: $font-size-xs;
  color: $color-text-muted;
}

.param-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: $spacing-lg;
  margin-bottom: $spacing-lg;
}

.threshold-row {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.methodology-content {
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;

  p {
    margin-bottom: $spacing-md;
  }
}

.formula-box {
  background: var(--bg-subtle);
  padding: $spacing-lg;
  margin: $spacing-md 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  text-align: center;
  font-family: $font-family-mono;
}

.doc-notes {
  padding-left: $spacing-lg;
  margin: $spacing-md 0 0;

  li {
    margin-bottom: $spacing-sm;
  }
}

.primary-action,
.secondary-action {
  width: 100%;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.primary-action {
  height: 44px;
}

.secondary-action {
  height: 40px;
}

.full-width {
  width: 100%;
}

@media (max-width: 767px) {
  .param-grid {
    grid-template-columns: 1fr;
  }

  .input-combo {
    flex-direction: column;

    .format-select {
      width: 100%;
    }
  }
}
</style>
```

- [ ] **Step 2: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/views/analysis-modes/FixedModePanel.vue
git commit -m "feat(ui): redesign FixedModePanel with unified input groups and summary"
```

---

## Task 7: 重设计约束挖掘页

**Files:**
- Modify: `frontend/src/views/analysis-modes/ConstraintModePanel.vue`

- [ ] **Step 1: 重写文件**

```vue
<!-- frontend/src/views/analysis-modes/ConstraintModePanel.vue -->
<template>
  <ConfigPageLayout title="条件约束挖掘" subtitle="基于轮次约束定向搜索满足特定条件的差分传播。">
    <template #content>
      <ConfigCard title="约束条件" cardId="constraint-conditions" :index="1">
        <div class="constraint-form">
          <div class="constraint-field">
            <label class="field-label">目标轮次</label>
            <el-input-number
              v-model="store.constraintParams.targetRound"
              :min="1"
              class="full-width"
            />
          </div>

          <div class="constraint-field">
            <label class="field-label">输入差分</label>
            <el-input
              v-model="store.constraintParams.inputPattern"
              placeholder="例如: 0x80000000"
            />
          </div>
        </div>
      </ConfigCard>

      <ConfigCard title="说明" cardId="constraint-notes" :index="2" :defaultCollapsed="true">
        <div class="methodology-content">
          <p>
            约束挖掘模式会遍历指定轮次内的所有可能传播，找出满足输入差分条件的候选路径。
          </p>
          <ul class="doc-notes">
            <li>建议先通过自动搜索缩小输入差分范围</li>
            <li>目标轮次不宜过大，以免搜索空间爆炸</li>
            <li>结果可用于后续固定路径验证</li>
          </ul>
        </div>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="store.submitTask('constraint')">
            <el-icon><VideoPlay /></el-icon>
            <span>开始遍历</span>
          </el-button>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { VideoPlay } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'

const store = useAnalysisStore()

const summaryItems = computed(() => [
  { label: '目标轮次', value: store.constraintParams.targetRound || 0 },
  { label: '输入差分', value: store.constraintParams.inputPattern || '-' }
])
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.constraint-form {
  display: flex;
  flex-direction: column;
  gap: $spacing-lg;
}

.constraint-field {
  .field-label {
    display: block;
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    margin-bottom: $spacing-sm;
  }

  :deep(.el-input__wrapper),
  :deep(.el-input-number .el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.methodology-content {
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;

  p {
    margin-bottom: $spacing-md;
  }
}

.doc-notes {
  padding-left: $spacing-lg;
  margin: $spacing-md 0 0;

  li {
    margin-bottom: $spacing-sm;
  }
}

.primary-action {
  width: 100%;
  height: 44px;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.full-width {
  width: 100%;
}
</style>
```

- [ ] **Step 2: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/views/analysis-modes/ConstraintModePanel.vue
git commit -m "feat(ui): redesign ConstraintModePanel into unified config system"
```

---

## Task 8: 调整 AnalysisLayout 与清理旧样式

**Files:**
- Modify: `frontend/src/layout/AnalysisLayout.vue`
- Modify: `frontend/src/styles/analysis/_config.scss`

- [ ] **Step 1: 调整 `AnalysisLayout.vue` 内边距**

```vue
<!-- frontend/src/layout/AnalysisLayout.vue -->
<template>
  <div class="academic-analysis-layout">
    <div class="bg-grid"></div>

    <div class="layout-container">
      <nav class="mode-top-nav">
        <router-link
          v-for="mode in modes"
          :key="mode.key"
          :to="`/analysis/${mode.key}`"
          class="mode-tab"
          active-class="is-active"
        >
          <div class="tab-content">
            <component :is="mode.icon" :size="16" class="tab-icon" />
            <span class="tab-label">{{ mode.label.toUpperCase() }}</span>
          </div>
          <div class="active-bar"></div>
        </router-link>
        <div class="nav-filler"></div>
        <div class="system-status">SYS_READY</div>
      </nav>

      <main class="mode-body">
        <router-view v-slot="{ Component }">
          <transition name="page-fade" mode="out-in">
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
import { Cpu, Search, Filter } from 'lucide-vue-next'

const modes = [
  { key: 'auto', label: '自动搜索', desc: '全局扫描多条候选路线', icon: Cpu },
  { key: 'fixed', label: '固定路径验证', desc: '固定输入输出条件进行分析', icon: Search },
  { key: 'constraint', label: '约束挖掘', desc: '基于条件约束定向搜索', icon: Filter }
]
</script>

<style lang="scss" scoped>
@use "@/styles/analysis_layout.scss" as *;

.mode-body {
  background: var(--bg-page);
}
</style>
```

- [ ] **Step 2: 精简 `analysis/_config.scss`**

```scss
// frontend/src/styles/analysis/_config.scss
@use 'variables' as *;

// ConfigCard 与通用配置组件的基础变量覆盖保留在此；
// 具体组件样式已迁移至各 Vue 组件 scoped styles。

.config-card {
  background: $color-bg-card;
  border: 1px solid $color-border-light;
  border-radius: $radius-xl;
}

.config-item {
  margin-bottom: $spacing-lg;

  &:last-child {
    margin-bottom: 0;
  }

  .config-label {
    display: block;
    font-size: $font-size-sm;
    color: $color-text-secondary-dark;
    margin-bottom: $spacing-sm;
    font-weight: $font-weight-semibold;
  }
}

.config-grid {
  display: grid;
  gap: $spacing-lg;

  &.grid-2 {
    grid-template-columns: repeat(2, 1fr);
  }

  &.grid-3 {
    grid-template-columns: repeat(3, 1fr);
  }
}
```

- [ ] **Step 3: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/layout/AnalysisLayout.vue frontend/src/styles/analysis/_config.scss
git commit -m "feat(ui): align AnalysisLayout with new visual system and clean config styles"
```

---

## Task 9: 类型检查与构建验证

**Files:** 无新增

- [ ] **Step 1: 运行类型检查**

```bash
cd /home/asuka/CryptoPlatform/frontend
npm run type-check
```

Expected: 无类型错误。

- [ ] **Step 2: 运行构建**

```bash
cd /home/asuka/CryptoPlatform/frontend
npm run build-only
```

Expected: 构建成功，无错误。

- [ ] **Step 3: 修复任何问题并提交**

```bash
cd /home/asuka/CryptoPlatform
git add .
git commit -m "fix(ui): resolve type-check and build issues for config redesign"
```

---

## 自检

### Spec 覆盖检查

| Spec 要求 | 对应 Task |
|-----------|-----------|
| 浅色学术/编辑风色彩 | Task 1 |
| Source Serif / Switzer / JetBrains Mono 字体栈 | Task 1 |
| 双栏杂志式布局（桌面 65/35） | Task 3 |
| ConfigCard 分区编号、去阴影 | Task 2 |
| 参数卡、选项卡、输入组、代码预览 | Task 3 |
| BasicParamsForm 双栏改造 | Task 4 |
| AutoModePanel 双栏 + 选项卡 | Task 5 |
| FixedModePanel 输入组 + 摘要 | Task 6 |
| ConstraintModePanel 统一设计 | Task 7 |
| AnalysisLayout 导航增加 constraint | Task 8 |
| 响应式断点 | Task 3, 各页面 scoped media queries |
| 动效与微交互 | Task 2, 各页面 transition |
| 构建与类型检查 | Task 9 |

### Placeholder 扫描

- 无 TBD / TODO / implement later。
- 每个代码步骤包含完整组件代码或样式片段。
- 命令包含具体路径与预期输出。

### 类型一致性检查

- `ConfigCard` 新增 `index` prop（number），所有使用处均传入数字。
- `OptionCards` 使用 `v-model` + `update:modelValue`，与 `store.autoParams.analysisType` 等 string 字段类型一致。
- `ParamCard` 的 `icon` prop 类型为 `Component`，与 Element Plus 图标组件一致。
- `SummaryPanel` 的 `items` 类型 `{ label: string; value: string | number }`，与所有 summary 计算属性一致。

---

## 执行方式选择

**Plan complete and saved to `docs/superpowers/plans/2026-08-06-frontend-config-pages-redesign.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**
