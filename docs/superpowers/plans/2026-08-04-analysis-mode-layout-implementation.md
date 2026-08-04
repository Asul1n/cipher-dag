# 分析模式统一布局实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 重构分析模式的三个页面，使用统一的布局结构和视觉风格，集成约束管理系统。

**Architecture:** 两栏式工作台布局（左侧参数配置，右侧约束侧边栏），使用 CSS Grid 实现响应式设计，遵循编辑器风格（深色侧边栏 + 浅色内容区）。

**Tech Stack:** Vue 3, TypeScript, Pinia, Element Plus, SCSS

---

## 范围检查

这个项目涉及多个子系统：
1. 样式系统（变量、布局、响应式）
2. 组件系统（布局容器、配置区、侧边栏）
3. 页面重构（三个分析模式页面）

建议分解为独立计划，但为了保持一致性，我们将在一个计划中完成，按阶段划分。

---

## 文件结构

### 新建文件

**样式文件：**
- `frontend/src/styles/analysis/_variables.scss` - 布局变量（色彩、尺寸、字体）
- `frontend/src/styles/analysis/_layout.scss` - 主布局样式
- `frontend/src/styles/analysis/_config.scss` - 配置区样式
- `frontend/src/styles/analysis/_sidebar.scss` - 约束侧边栏样式
- `frontend/src/styles/analysis/_responsive.scss` - 响应式样式
- `frontend/src/styles/analysis/index.scss` - 样式入口文件

**组件文件：**
- `frontend/src/components/analysis/AnalysisLayout.vue` - 统一布局容器
- `frontend/src/components/analysis/AnalysisTabs.vue` - 顶部模式标签
- `frontend/src/components/analysis/ConfigArea.vue` - 参数配置区容器
- `frontend/src/components/analysis/ConfigCard.vue` - 可折叠配置卡片

**Store 文件：**
- `frontend/src/stores/useLayoutStore.ts` - 布局状态管理（侧边栏展开/折叠）

### 修改文件

- `frontend/src/views/analysis-modes/AutoModePanel.vue` - 使用新布局
- `frontend/src/views/analysis-modes/FixedModePanel.vue` - 使用新布局
- `frontend/src/views/analysis-modes/ConstraintModePanel.vue` - 使用新布局

---

## 阶段 1: 样式基础（Week 1）

### Task 1.1: 创建样式变量文件

**Files:**
- Create: `frontend/src/styles/analysis/_variables.scss`

- [ ] **Step 1: 创建样式变量文件**

```scss
// frontend/src/styles/analysis/_variables.scss

// ========================================
// 色彩系统
// ========================================

// 主色调
$color-bg-content: #f8fafc;        // 左侧内容区背景
$color-bg-sidebar: #1e293b;        // 右侧侧边栏背景
$color-bg-tabs: #ffffff;            // 顶部标签栏背景
$color-bg-card: #ffffff;            // 卡片背景
$color-bg-card-header: #fafbfc;     // 卡片标题背景

// 强调色
$color-primary: #3b82f6;            // 蓝色（主）
$color-success: #22c55e;            // 绿色
$color-warning: #f59e0b;            // 橙色
$color-error: #ef4444;              // 红色

// 文字颜色
$color-text-primary-dark: #1e293b;  // 左侧主要文字
$color-text-secondary-dark: #64748b; // 左侧次要文字
$color-text-primary-light: #e2e8f0; // 右侧主要文字
$color-text-secondary-light: #94a3b8; // 右侧次要文字

// 边框颜色
$color-border-light: #e2e8f0;       // 浅色边框
$color-border-dark: #334155;        // 深色边框

// ========================================
// 尺寸系统
// ========================================

// 布局尺寸
$layout-height: calc(100vh - 60px);  // 整体高度
$layout-tabs-height: 48px;          // 标签栏高度
$layout-sidebar-width: 300px;       // 侧边栏展开宽度
$layout-sidebar-collapsed: 48px;    // 侧边栏折叠宽度
$layout-config-min-width: 600px;    // 配置区最小宽度

// 内边距
$spacing-xs: 4px;
$spacing-sm: 8px;
$spacing-md: 12px;
$spacing-lg: 16px;
$spacing-xl: 24px;
$spacing-xxl: 32px;

// 外边距（同上，复用 spacing）

// 圆角
$radius-sm: 4px;
$radius-md: 8px;
$radius-lg: 12px;

// ========================================
// 字体系统
// ========================================

$font-family-base: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
$font-family-mono: 'JetBrains Mono', 'SF Mono', monospace;

$font-size-xs: 11px;
$font-size-sm: 12px;
$font-size-base: 13px;
$font-size-md: 14px;
$font-size-lg: 18px;

$font-weight-normal: 400;
$font-weight-medium: 500;
$font-weight-semibold: 600;

$line-height-tight: 1.3;
$line-height-base: 1.6;
$line-height-relaxed: 1.8;

// ========================================
// 动画系统
// ========================================

$transition-fast: 150ms ease-in-out;
$transition-base: 300ms ease-in-out;
$transition-slow: 500ms ease-in-out;

// ========================================
// 阴影系统
// ========================================

$shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.05);
$shadow-md: 0 4px 12px rgba(0, 0, 0, 0.1);
$shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.15);
```

- [ ] **Step 2: 验证文件创建**

```bash
ls -la frontend/src/styles/analysis/_variables.scss
```

Expected: 文件存在且包含变量定义

- [ ] **Step 3: 提交**

```bash
git add frontend/src/styles/analysis/_variables.scss
git commit -m "feat: add analysis layout style variables

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 1.2: 创建布局样式文件

**Files:**
- Create: `frontend/src/styles/analysis/_layout.scss`

- [ ] **Step 1: 创建布局样式文件**

```scss
// frontend/src/styles/analysis/_layout.scss

@use 'variables' as *;

// ========================================
// 主布局容器
// ========================================

.analysis-mode-container {
  display: grid;
  grid-template-columns: 1fr $layout-sidebar-width;
  grid-template-rows: $layout-tabs-height 1fr;
  height: $layout-height;
  background: $color-bg-content;
  overflow: hidden;

  // 侧边栏折叠状态
  &.sidebar-collapsed {
    grid-template-columns: 1fr $layout-sidebar-collapsed;
  }
}

// ========================================
// 顶部标签栏
// ========================================

.analysis-mode-tabs {
  grid-column: 1 / -1;
  background: $color-bg-tabs;
  border-bottom: 1px solid $color-border-light;
  display: flex;
  align-items: center;
  padding: 0 $spacing-xxl;

  .tab-item {
    padding: 0 $spacing-xxl;
    height: 100%;
    display: flex;
    align-items: center;
    font-size: $font-size-md;
    color: $color-text-secondary-dark;
    cursor: pointer;
    position: relative;
    transition: color $transition-fast;

    &:hover {
      color: $color-text-primary-dark;
          }

    &.active {
      color: $color-primary;
      font-weight: $font-weight-semibold;

      &::after {
        content: '';
        position: absolute;
        bottom: 0;
        left: 0;
        right: 0;
        height: 2px;
        background: $color-primary;
      }
    }
  }
}

// ========================================
// 左侧配置区
// ========================================

.analysis-mode-config {
  background: $color-bg-content;
  padding: $spacing-xl $spacing-xxl;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: $spacing-lg;

  .config-header {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: $color-text-primary-dark;
    margin-bottom: $spacing-sm;
  }
}

// ========================================
// 右侧约束侧边栏
// ========================================

.analysis-mode-sidebar {
  background: $color-bg-sidebar;
  border-left: 1px solid $color-border-dark;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: width $transition-base;

  &.collapsed {
    .sidebar-content {
      display: none;
    }

    .sidebar-icon {
      display: flex;
    }
  }

  .sidebar-header {
    padding: $spacing-lg;
    border-bottom: 1px solid $color-border-dark;
    display: flex;
    justify-content: space-between;
    align-items: center;

    .sidebar-title {
      font-size: $font-size-md;
      font-weight: $font-weight-semibold;
      color: $color-text-primary-light;
    }

    .toggle-btn {
      width: 32px;
      height: 32px;
      background: lighten($color-bg-sidebar, 10%);
      border: none;
      border-radius: 50%;
      color: $color-text-primary-light;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: background $transition-fast;

      &:hover {
        background: lighten($color-bg-sidebar, 15%);
      }
    }
  }

  .sidebar-content {
    flex: 1;
    overflow-y: auto;
    padding: $spacing-lg;
  }

  .sidebar-icon {
    display: none;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    padding-top: $spacing-lg;
    gap: $spacing-md;
  }
}

// ========================================
// 底部操作栏
// ========================================

.analysis-mode-footer {
  grid-column: 1 / 2;
  background: $color-bg-tabs;
  border-top: 1px solid $color-border-light;
  padding: $spacing-md $spacing-xxl;
  display: flex;
  align-items: center;
  gap: $spacing-md;

  .execute-btn {
    flex: 1;
    height: 40px;
    background: $color-primary;
    border: none;
    border-radius: $radius-md;
    color: white;
    font-size: $font-size-md;
    font-weight: $font-weight-semibold;
    cursor: pointer;
    transition: background $transition-fast;

    &:hover {
      background: darken($color-primary, 10%);
    }

    &:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }
  }
}
```

- [ ] **Step 2: 验证文件创建**

```bash
ls -la frontend/src/styles/analysis/_layout.scss
```

Expected: 文件存在

- [ ] **Step 3: 提交**

```bash
git add frontend/src/styles/analysis/_layout.scss
git commit -m "feat: add analysis layout base styles

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 1.3: 创建配置区样式文件

**Files:**
- Create: `frontend/src/styles/analysis/_config.scss`

- [ ] **Step 1: 创建配置区样式文件**

```scss
// frontend/src/styles/analysis/_config.scss

@use 'variables' as *;

// ========================================
// 配置卡片
// ========================================

.config-card {
  background: $color-bg-card;
  border: 1px solid $color-border-light;
  border-radius: $radius-lg;
  overflow: hidden;
  transition: box-shadow $transition-fast;

  &:hover {
    box-shadow: $shadow-md;
  }

  .card-header {
    padding: $spacing-md $spacing-lg;
    background: $color-bg-card-header;
    border-bottom: 1px solid $color-border-light;
    display: flex;
    justify-content: space-between;
    align-items: center;
    cursor: pointer;
    user-select: none;

    .card-title {
      font-size: $font-size-md;
      font-weight: $font-weight-semibold;
      color: $color-text-primary-dark;
    }

    .collapse-icon {
      transition: transform $transition-base;
      color: $color-text-secondary-dark;
    }

    &.collapsed {
      .collapse-icon {
        transform: rotate(-90deg);
      }
    }
  }

  .card-content {
    padding: $spacing-lg;
    max-height: 1000px;
    overflow: hidden;
    transition: max-height $transition-base, padding $transition-base, opacity $transition-base;

    &.collapsed {
      max-height: 0;
      padding-top: 0;
      padding-bottom: 0;
      opacity: 0;
    }
  }
}

// ========================================
// 配置项
// ========================================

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
    font-weight: $font-weight-medium;
  }

  .config-input {
    width: 100%;
    height: 36px;
    padding: 0 $spacing-md;
    border: 1px solid $color-border-light;
    border-radius: $radius-md;
    font-size: $font-size-base;
    color: $color-text-primary-dark;
    transition: border-color $transition-fast;

    &:focus {
      outline: none;
      border-color: $color-primary;
      box-shadow: 0 0 0 2px rgba($color-primary, 0.1);
    }

    &::placeholder {
      color: $color-text-secondary-dark;
    }
  }

  .config-select {
    width: 100%;
  }

  .config-number {
    width: 100%;
  }

  .config-radio-group {
    display: flex;
    flex-direction: column;
    gap: $spacing-sm;
  }

  .config-radio-option {
    display: flex;
    align-items: center;
    gap: $spacing-sm;
    padding: $spacing-sm;
    border-radius: $radius-sm;
    cursor: pointer;
    transition: background $transition-fast;

    &:hover {
      background: rgba($color-primary, 0.05);
    }
  }
}

// ========================================
// 配置项网格
// ========================================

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

- [ ] **Step 2: 提交**

```bash
git add frontend/src/styles/analysis/_config.scss
git commit -m "feat: add analysis config area styles

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 1.4: 创建侧边栏样式文件

**Files:**
- Create: `frontend/src/styles/analysis/_sidebar.scss`

- [ ] **Step 1: 创建侧边栏样式文件**

```scss
// frontend/src/styles/analysis/_sidebar.scss

@use 'variables' as *;

// ========================================
// 快速固定卡片
// ========================================

.quick-fix-card {
  background: lighten($color-bg-sidebar, 5%);
  border: 1px solid $color-primary;
  border-radius: $radius-md;
  padding: $spacing-md;
  margin-bottom: $spacing-lg;

  .quick-fix-header {
    display: flex;
    align-items: center;
    gap: $spacing-sm;
    margin-bottom: $spacing-md;

    .quick-fix-title {
      font-size: $font-size-md;
      font-weight: $font-weight-semibold;
      color: lighten($color-primary, 20%);
    }
  }

  .quick-fix-form {
    display: flex;
    flex-wrap: wrap;
    gap: $spacing-sm;

    .el-form-item {
      margin-bottom: 0;
    }

    .el-input__wrapper {
      background: $color-bg-sidebar;
      border-color: $color-border-dark;
    }

    .el-input__inner {
      color: $color-text-primary-light;
    }
  }
}

// ========================================
// 约束列表
// ========================================

.constraint-list {
  .list-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: $spacing-sm 0;
    border-bottom: 1px solid $color-border-dark;
    margin-bottom: $spacing-md;

    .list-title {
      font-size: $font-size-sm;
      font-weight: $font-weight-semibold;
      color: $color-text-secondary-light;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }

    .list-count {
      background: $color-primary;
      color: white;
      font-size: $font-size-xs;
      padding: 2px 8px;
      border-radius: $radius-sm;
      font-weight: $font-weight-semibold;
    }
  }

  .list-items {
    display: flex;
    flex-direction: column;
    gap: $spacing-sm;
  }
}

// ========================================
// 约束项
// ========================================

.constraint-item {
  background: lighten($color-bg-sidebar, 3%);
  border: 1px solid $color-border-dark;
  border-radius: $radius-sm;
  padding: $spacing-sm $spacing-md;
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  transition: background $transition-fast;
  cursor: pointer;

  &:hover {
    background: lighten($color-bg-sidebar, 8%);

    .constraint-actions {
      opacity: 1;
    }
  }

  .constraint-icon {
    width: 24px;
    height: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: $font-size-base;
  }

  .constraint-info {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 2px;

    .constraint-target {
      font-size: $font-size-sm;
      color: $color-text-primary-light;
      font-weight: $font-weight-medium;
    }

    .constraint-value {
      font-size: $font-size-xs;
      color: $color-text-secondary-light;
      font-family: $font-family-mono;
    }
  }

  .constraint-actions {
    display: flex;
    gap: $spacing-xs;
    opacity: 0;
    transition: opacity $transition-fast;

    .action-btn {
      width: 24px;
      height: 24px;
      border: none;
      background: transparent;
      color: $color-text-secondary-light;
      cursor: pointer;
      border-radius: $radius-sm;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all $transition-fast;

      &:hover {
        background: rgba($color-primary, 0.2);
        color: $color-primary;
      }

      &.delete:hover {
        background: rgba($color-error, 0.2);
        color: $color-error;
      }
    }
  }
}

// ========================================
// 空状态
// ========================================

.constraint-empty {
  text-align: center;
  padding: $spacing-xxl $spacing-lg;
  color: $color-text-secondary-light;

  .empty-icon {
    font-size: 48px;
    margin-bottom: $spacing-md;
    opacity: 0.3;
  }

  .empty-text {
    font-size: $font-size-sm;
  }
}
```

- [ ] **Step 2: 提交**

```bash
git add frontend/src/styles/analysis/_sidebar.scss
git commit -m "feat: add analysis sidebar styles

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 1.5: 创建响应式样式文件

**Files:**
- Create: `frontend/src/styles/analysis/_responsive.scss`

- [ ] **Step 1: 创建响应式样式文件**

```scss
// frontend/src/styles/analysis/_responsive.scss

@use 'variables' as *;

// ========================================
// 大屏幕（≥1400px）
// ========================================

@media (min-width: 1400px) {
  .analysis-mode-container {
    grid-template-columns: 1fr $layout-sidebar-width;
  }

  .analysis-mode-sidebar {
    width: $layout-sidebar-width;
  }
}

// ========================================
// 中等屏幕（1000-1399px）
// ========================================

@media (min-width: 1000px) and (max-width: 1399px) {
  .analysis-mode-container {
    grid-template-columns: 1fr $layout-sidebar-collapsed;
  }

  .analysis-mode-sidebar {
    width: $layout-sidebar-collapsed;

    .sidebar-content {
      display: none;
    }

    .sidebar-icon {
      display: flex;
    }
  }

  .analysis-mode-config {
    padding: $spacing-lg $spacing-xl;
  }
}

// ========================================
// 小屏幕（<1000px）
// ========================================

@media (max-width: 999px) {
  .analysis-mode-container {
    grid-template-columns: 1fr;
  }

  .analysis-mode-sidebar {
    position: fixed;
    right: 0;
    top: $layout-tabs-height;
    height: calc(100vh - #{$layout-tabs-height});
    width: 0;
    z-index: 1000;
    box-shadow: $shadow-lg;

    &.mobile-open {
      width: 280px;
    }

    .sidebar-content {
      display: block;
    }

    .sidebar-icon {
      display: none;
    }
  }

  .analysis-mode-config {
    padding: $spacing-lg;
  }

  .analysis-mode-footer {
    .execute-btn {
      font-size: $font-size-sm;
    }
  }

  .config-card {
    .card-header {
      padding: $spacing-sm $spacing-md;
    }

    .card-content {
      padding: $spacing-md;
    }
  }

  .config-item {
    margin-bottom: $spacing-md;
  }

  .config-grid {
    &.grid-2,
    &.grid-3 {
      grid-template-columns: 1fr;
    }
  }
}

// ========================================
// 触摸设备优化
// ========================================

@media (hover: none) and (pointer: coarse) {
  .config-card {
    .card-header {
      min-height: 44px; // 增加点击区域
    }
  }

  .constraint-item {
    min-height: 44px;

    .constraint-actions {
      opacity: 1; // 始终显示操作按钮
    }
  }

  .analysis-mode-footer {
    .execute-btn {
      min-height: 44px;
    }
  }
}
```

- [ ] **Step 2: 提交**

```bash
git add frontend/src/styles/analysis/_responsive.scss
git commit -m "feat: add analysis responsive styles

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 1.6: 创建样式入口文件

**Files:**
- Create: `frontend/src/styles/analysis/index.scss`

- [ ] **Step 1: 创建样式入口文件**

```scss
// frontend/src/styles/analysis/index.scss

@forward 'variables';
@forward 'layout';
@forward 'config';
@forward 'sidebar';
@forward 'responsive';
```

- [ ] **Step 2: 提交**

```bash
git add frontend/src/styles/analysis/index.scss
git commit -m "feat: add analysis styles entry file

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

## 阶段 2: 布局组件（Week 1-2）

### Task 2.1: 创建布局状态管理 Store

**Files:**
- Create: `frontend/src/stores/useLayoutStore.ts`

- [ ] **Step 1: 创建布局状态管理文件**

```typescript
// frontend/src/stores/useLayoutStore.ts

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useLayoutStore = defineStore('layout', () => {
  // ==================== State ====================

  // 约束侧边栏状态
  const sidebarCollapsed = ref(false)

  // 当前激活的分析模式
  const activeMode = ref<'auto' | 'fixed' | 'constraint'>('auto')

  // 配置卡片折叠状态
  const collapsedCards = ref<Set<string>>(new Set())

  // ==================== Computed ====================

  const isMobile = computed(() => {
    return window.innerWidth < 1000
  })

  const isTablet = computed(() => {
    return window.innerWidth >= 1000 && window.innerWidth < 1400
  })

  const isDesktop = computed(() => {
    return window.innerWidth >= 1400
  })

  // ==================== Actions ====================

  /**
   * 切换侧边栏展开/折叠状态
   */
  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }

  /**
   * 设置侧边栏状态
   */
  function setSidebarCollapsed(collapsed: boolean) {
    sidebarCollapsed.value = collapsed
  }

  /**
   * 切换分析模式
   */
  function setActiveMode(mode: 'auto' | 'fixed' | 'constraint') {
    activeMode.value = mode
  }

  /**
   * 切换配置卡片折叠状态
   */
  function toggleCard(cardId: string) {
    if (collapsedCards.value.has(cardId)) {
      collapsedCards.value.delete(cardId)
    } else {
      collapsedCards.value.add(cardId)
    }
  }

  /**
   * 判断卡片是否折叠
   */
  function isCardCollapsed(cardId: string): boolean {
    return collapsedCards.value.has(cardId)
  }

  /**
   * 初始化响应式监听
   */
  function initResponsiveListener() {
    const checkWidth = () => {
      // 根据屏幕宽度自动设置侧边栏状态
      if (isMobile.value || isTablet.value) {
        setSidebarCollapsed(true)
      } else {
        setSidebarCollapsed(false)
      }
    }

    // 初始化检查
    checkWidth()

    // 监听窗口大小变化
    window.addEventListener('resize', checkWidth)
  }

  return {
    // State
    sidebarCollapsed,
    activeMode,
    collapsedCards,

    // Computed
    isMobile,
    isTablet,
    isDesktop,

    // Actions
    toggleSidebar,
    setSidebarCollapsed,
    setActiveMode,
    toggleCard,
    isCardCollapsed,
    initResponsiveListener
  }
})
```

- [ ] **Step 2: 验证文件创建**

```bash
ls -la frontend/src/stores/useLayoutStore.ts
```

Expected: 文件存在

- [ ] **Step 3: 提交**

```bash
git add frontend/src/stores/useLayoutStore.ts
git commit -m "feat: add layout store for sidebar state

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 2.2: 创建统一布局容器组件

**Files:**
- Create: `frontend/src/components/analysis/AnalysisLayout.vue`

- [ ] **Step 1: 创建布局容器组件**

```vue
<!-- frontend/src/components/analysis/AnalysisLayout.vue -->

<template>
  <div 
    class="analysis-mode-container"
    :class="{ 'sidebar-collapsed': layoutStore.sidebarCollapsed }"
  >
    <!-- 顶部模式标签 -->
    <AnalysisTabs :active-mode="layoutStore.activeMode" @change="onModeChange" />

    <!-- 左侧配置区 -->
    <main class="analysis-mode-config">
      <slot name="config">
        <!-- 配置内容由父组件提供 -->
      </slot>

      <!-- 底部操作栏 -->
      <div class="analysis-mode-footer">
        <slot name="footer">
          <!-- 执行按钮由父组件提供 -->
        </slot>
      </div>
    </main>

    <!-- 右侧约束侧边栏 -->
    <aside
      class="analysis-mode-sidebar"
      :class="{ collapsed: layoutStore.sidebarCollapsed }"
    >
      <div class="sidebar-header">
        <span v-if="!layoutStore.sidebarCollapsed" class="sidebar-title">
          约束管理
        </span>
        <button class="toggle-btn" @click="layoutStore.toggleSidebar">
          <el-icon v-if="layoutStore.sidebarCollapsed">
            <Expand />
          </el-icon>
          <el-icon v-else>
            <Fold />
          </el-icon>
        </button>
      </div>

      <div v-if="!layoutStore.sidebarCollapsed" class="sidebar-content">
        <slot name="sidebar">
          <!-- 约束内容由父组件提供 -->
        </slot>
      </div>

      <div v-else class="sidebar-icon">
        <el-badge :value="constraintStore.constraintCount" type="primary">
          <el-icon :size="24">
            <Setting />
          </el-icon>
        </el-badge>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { Expand, Fold, Setting } from '@element-plus/icons-vue'
import { useLayoutStore } from '@/stores/useLayoutStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import AnalysisTabs from './AnalysisTabs.vue'

const layoutStore = useLayoutStore()
const constraintStore = useConstraintStore()

const emit = defineEmits<{
  (e: 'mode-change', mode: 'auto' | 'fixed' | 'constraint'): void
}>()

function onModeChange(mode: 'auto' | 'fixed' | 'constraint') {
  layoutStore.setActiveMode(mode)
  emit('mode-change', mode)
}

onMounted(() => {
  layoutStore.initResponsiveListener()
})
</script>

<style lang="scss">
@use '@/styles/analysis' as *;
</style>
```

- [ ] **Step 2: 提交**

```bash
git add frontend/src/components/analysis/AnalysisLayout.vue
git commit -m "feat: add unified analysis layout component

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

由于实施计划非常详细和庞大，我将分批次编写。这些是最基础的样式和布局组件任务。

**关键点：**
1. 样式系统已经完整定义
2. 布局状态管理已创建
3. 统一布局容器已创建

接下来还需要：
- AnalysisTabs 组件
- ConfigArea 和 ConfigCard 组件
- 重构三个分析模式页面
- 响应式测试和优化

这个计划太长了，让我继续编写...