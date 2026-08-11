# 分析结果与轮函数库结合设计

**日期**: 2026-08-11
**状态**: 设计阶段
**作者**: Claude
**版本**: 1.0

---

## 1. 概述

### 1.1 背景

CryptoPlatform 支持差分/线性/DLCT 分析，结果通过 `ResultsDrawer`（结果抽屉）和 `ResultsHistory`（历史记录页）展示。新实现的轮函数库（`roundfunc`）让用户可以加载/保存标准轮函数。

但当前结果展示存在一个问题：**结果没有把轮函数的名称和具体参数对应上去**。`AnalysisResult` 只存了松散的 `algorithm`/`rounds`/`branches` 字段，结果面板只显示"算法/状态/耗时/引擎"，看不到"这次分析的是哪个轮函数（名称、分支数×比特数、标签）"，也无法和轮函数库关联。

### 1.2 目标

1. **结果带上轮函数上下文**：结果明确标识"分析了哪个轮函数"——名称、分支数×比特数、标签。
2. **与轮函数库结合**：从库加载的轮函数跑出的结果，自动关联库条目；点击徽标打开详情弹窗。
3. **未入库可保存**：从零搭建的画布跑出的结果显示"未入库"占位，可一键保存到库。
4. **已修改可识别**：加载库条目后改动画布再分析，结果标记"已修改"。

### 1.3 范围

- **数据模型**：`AnalysisResult` 增加 `roundFunction` 上下文字段；结构对比纯函数
- **主动上下文**：轮函数库 store 增加 `activeEntry` 状态；`setCurrentResult` 作为唯一挂载点
- **组件**：`RoundFunctionBadge` + `RoundFunctionDetailDialog`，集成到结果抽屉（线性/差分面板）与历史记录页
- **测试**：结构对比纯函数、`setCurrentResult` 挂载、徽标渲染

---

## 2. 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                        前端（Vue 3 + X6）                     │
├─────────────────────────────────────────────────────────────┤
│  useRoundFunctionStore（新增 activeEntry 状态）               │
│    从库加载 / 保存到库 → 设置 activeEntry                     │
│    清空画布 → 置 null                                        │
│                          │                                  │
│                          ▼                                  │
│  useResultsStore.setCurrentResult（唯一挂载点）               │
│    读 activeEntry → 导出当前画布 → compareRoundFunctionStructures│
│    → 挂 result.roundFunction → 存历史                          │
│                          │                                  │
│    展示层 ┌─ RoundFunctionBadge（徽标）                       │
│           └─ RoundFunctionDetailDialog（详情弹窗）             │
│   ResultsDrawer（Linear/ResultsPanel） + ResultsHistory       │
└─────────────────────────────────────────────────────────────┘
```

### 2.1 设计原则

1. **单一挂载点**：上下文挂载逻辑集中在 `setCurrentResult`，不散落在各分析模式。
2. **复用统一导出/渲染**：结构对比用现有 `exportCurrentToRoundFunction` + 规范图格式，与库数据天然同构。
3. **向后兼容**：`roundFunction` 为可选字段，旧历史结果不受影响。
4. **降级友好**：条目被删、导出异常等场景降级展示，不阻断结果。

---

## 3. 数据模型

### 3.1 `AnalysisResult.roundFunction` 上下文字段

```ts
interface RoundFunctionResultContext {
  entryId?: string                // 库条目 id（未入库时缺省）
  name: string                    // 轮函数名称（如 "SPECK"）
  branchNum: number
  bitwidth: number
  tags: string[]
  source: 'preset' | 'custom' | 'migrated' | 'none'  // 'none' = 未入库
  modified: boolean               // 结构对比结果（与库条目是否一致）
}
```

挂到 `AnalysisResult` 上（可选字段，历史结果向后兼容）。

### 3.2 结构对比纯函数（放 `utils/roundfuncGraph.ts`）

```ts
/** 返回 true 表示两图结构一致 */
export function compareRoundFunctionStructures(
  a: CanonicalRoundFunction,
  b: CanonicalRoundFunction,
): boolean
```

比较逻辑：
- **节点数相等**；按 id 匹配后逐个比较——`type` + 名称 + 归一化参数签名
- **边的多重集合相等**（不排序，按 `{source, sourcePort, target, targetPort}` 四元组匹配）
- **忽略 x/y 位置**——用户只拖动节点不算"已修改"，改了参数/结构才算
- 参数签名只取业务键（bitwidth/mode/value/offset/direction/sboxType/presetName 等），排序后序列化，避免 UI 临时字段干扰

---

## 4. 主动上下文 + 挂载点

### 4.1 轮函数库 store 增加 `activeEntry`

```ts
const activeEntry = ref<RoundFunctionEntry | null>(null)
```

设置/清除时机：
- **从库加载条目**（PropertyPanel 的"加载"）→ 设为该条目
- **从画布保存到库**（保存弹窗确认后）→ 设为新保存的条目
- **清空画布**（Clear / 新建画布）→ 置 null

### 4.2 `setCurrentResult` 作为唯一挂载点

在 `useResultsStore.setCurrentResult` 里挂上下文：

```
读 activeEntry
├─ 有条目 → 取 name/branchNum/bitwidth/tags/entryId
│          → exportCurrentToRoundFunction() 导出当前画布
│          → compareRoundFunctionStructures(画布, 条目.graph) → modified
└─ 无条目 → source:'none', modified:false
          name 取项目配置 algorithmName（为空则 "未命名"）
          branchNum/bitwidth 用 inferBranchNum / inferBitwidth 从画布推断（无输入则 0）
挂到 result.roundFunction → 存入历史
```

历史结果也带上（`ResultsHistory` 存的 `data` 就是 result），历史页可追溯当时的轮函数。

---

## 5. 组件设计

### 5.1 `RoundFunctionBadge`（新组件，复用）

```vue
<RoundFunctionBadge :context="result.roundFunction" @action="..." />
```

- **有关联**：名称 + `N路 × Mbit` + 标签 chips（小）+ 若 `modified` 则加"已修改" tag。样式为可点击徽标
- **未入库**：灰色"未入库"占位徽标，点击 → 触发保存到库流程（复用现有保存弹窗）

### 5.2 `RoundFunctionDetailDialog`（新组件，徽标点击打开）

展示：
- 名称、分支数×比特数、标签、来源徽标（预设/自定义/迁移）
- **图结构摘要**：节点数、边数、节点类型分布（如 `plain-var×4 · xor×3 · rotate×2`）
- 若 `modified`：提示"当前画布与该条目结构不一致"
- 操作：
  - 有关联条目 → **加载到画布**（`renderRoundFunctionToGraph`，带确认）、**编辑**（复用库的编辑弹窗）
  - 未入库 → **保存到轮函数库** 按钮（走保存流程）

**关联条目查找**：用 `entryId` 在轮函数库 store 里查；若条目已被删，降级为只展示上下文数据。

### 5.3 集成位置

- `LinearResultPanel`：基础信息区顶部加徽标
- `ResultsPanel`（差分）：同上
- `ResultsHistory.vue`：每条结果卡片上显示徽标（点击同样打开详情弹窗）

---

## 6. 错误处理

- 徽标点击 → 按 `entryId` 查库条目：**条目已被删** → 详情弹窗降级只展示上下文数据，"加载到画布"禁用并提示"条目已删除"
- `exportCurrentToRoundFunction` 异常 / 画布未就绪 → `modified` 判定**保守置 false**（不误报"已修改"）+ console.warn，不阻断结果展示
- 未入库保存：复用现有保存流程的校验与错误提示

---

## 7. 测试

### 7.1 结构对比纯函数

- 相同结构 → true；只改位置 → true（忽略位置）
- 改 bitwidth / 删节点 / 改连线 → false

### 7.2 `setCurrentResult` 挂载

mock 导出 + activeEntry，验证 关联 / 未入库 / 已修改 三种情况生成的 `result.roundFunction` 正确。

### 7.3 组件（可选）

徽标在 happy-dom 下渲染三种状态（关联 / 未入库 / 已修改）。

---

## 8. 非目标（Out of Scope）

- 不做结果里内嵌完整轮函数图预览（方案 C 的增强，留作后续）
- 不强制"分析前必须选库条目"（用户选择"加载即关联"，从零搭建也能分析）
- 不修改分析后端；纯前端 + 复用现有规范格式
