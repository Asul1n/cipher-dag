# DLCT（差分-线性）分析功能增强设计规范

**文档版本**: 1.0
**创建日期**: 2026-08-11
**作者**: Claude Code
**状态**: 待审批
**依据笔记**: `/CryptoPlatform/差分线性层分析.md`

---

## 目录

1. [背景与目标](#背景与目标)
2. [能力范围与优先级](#能力范围与优先级)
3. [后端架构](#后端架构)
4. [结构化输入与演示数据](#结构化输入与演示数据)
5. [前端交互](#前端交互)
6. [错误处理](#错误处理)
7. [测试策略](#测试策略)
8. [已确认的决策](#已确认的决策)

---

## 背景与目标

### 背景

平台已有 DLCT（差分线性连接表）分析功能（Walsh / 结构分解 / MILP 三种方法），可计算单 S 盒、单轮函数、多轮中间层的差分-线性切换特性。用户提供了一篇《差分线性层分析》笔记，系统梳理了 DLCT 的四种计算方法、ARX 密码的 DLCT、多轮扩展等内容。

### 目标

1. **学习展示（2026-08-12）**：多算法横向对比，演示笔记中不同结构的 DLCT 计算方法。
2. **功能拓展**：补齐平台缺失的 DLCT 计算能力，形成统一的分析引擎，为差分-线性区分器搜索等长期方向打基础。

### 关键现状约束

- 平台预设算法（AES/PRESENT/SPECK/SIMON/CHAM）数据不可靠，只有用户自建的 LEA 正确。演示需使用修正后的正确数据。
- 前端图编辑器仅支持 7 种节点：`plain-var / key-var / xor / rotate / modadd / constant / sbox`，无法表达矩阵/置换/扩展等线性扩散层。
- 现有 DLCT 结果组件（`DLCTBiasList`、`DLCTTableHeatmap`）为孤儿组件，未接入任何页面；`DLCTModePanel` 分析后仅弹一条提示，看不到结果。

---

## 能力范围与优先级

### P0 — 演示必需（核心工作量）

| 能力 | 现状 | 要做的 |
|------|------|--------|
| 结构化参数输入 | 无 | DLCT 分析直接接收「S盒表 + 线性层」结构化参数，不依赖图编辑 |
| 结构分解·线性层表达增强 | 仅支持单一线性层节点 | 支持组合线性层（旋转+xor 链）与矩阵/置换表；内部折叠为矩阵后做 λ′=Lᵀ(λ) 转置传播 |
| ARX 模加 DLCT | 完全缺失 | 新增 ARX DLCT 计算机：模加建模 + 分区技术 + 实验估计 |
| 正确演示数据 | 预设全错 | 内置修正后的 PRESENT S盒 / SMS4 / SPECK32 数据 |
| 前端 DLCT 面板增强 | 基础版 | 结果展示接线、结构化输入入口、ARX 方法、方法选择理由展示 |

### P1 — 功能拓展（演示后）

- Walsh 扩展到任意轮函数（真值表+FWT，n≤20，不只 S盒）
- Feistel 结构分解（扩展置换 E + P 置换）
- 直接暴力枚举方法（小规模）
- 多轮中间层：广义 DLCT + 实验估计

### P2 — 长期

- 差分-线性区分器全链路搜索（差分路径 + DLCT 切换层 + 线性路径）
- 攻击复杂度评估

---

## 后端架构

### 核心思路：统一引擎 + 双输入通道归一化

```
                  ┌─────────────────────────────┐
                  │  统一 DLCT 调度器 (analyzer)  │
                  │  1. 输入归一化                │
                  │  2. 方法自动选择（笔记表）      │
                  │  3. 分发到具体计算机           │
                  └──────────────┬──────────────┘
        ┌────────────────────────┼────────────────────────┐
        ▼                        ▼                        ▼
  ┌────────────┐         ┌─────────────┐          ┌─────────────┐
  │ Walsh      │         │ Structural  │          │ ARX (新增)   │
  │ (扩展整轮)  │         │ (扩展线性层)  │          │ 模加/分区/实验│
  └────────────┘         └─────────────┘          └─────────────┘
        │                        │                        │
        └─────────── 归一化中间表示（sbox_layer + linear_layer / arx_ops）──┘
```

### 双输入通道归一化

新增 `input_normalizer`，把两种输入转成统一内部表示：

| 输入通道 | 处理 |
|---------|------|
| 图形输入（现有 `roundFunction` 图） | 走现有图解析 → 得到 `sbox_layer` + `linear_layer`（与现状一致） |
| 结构化参数输入（新增 `structuredConfig`） | 直接填 `sbox_layer` + `linear_layer`（或 ARX 操作序列），无需画图 |

统一表示后，Walsh / Structural / ARX 计算机只认这一种表示。**两套通道对同一结构计算结果必须一致**（核心测试点）。

### 模块布局

```
backend/app/services/dlct/
├── base_dlct_computer.py        # 抽象基类（现有）
├── walsh_dlct_computer.py       # 扩展：支持任意函数真值表（P1，结构预留）
├── structural_dlct_computer.py  # 扩展：组合线性层 / 矩阵表
├── milp_dlct_computer.py        # 现有
├── arx_dlct_computer.py         # 新增：模加 DLCT / 分区 / 实验估计
├── input_normalizer.py          # 新增：图形 ↔ 结构化归一化
├── dlct_analyzer.py             # 扩展：方法选择、输入归一化调度
└── utils/
    ├── linear_layer.py          # 扩展：组合线性层折叠为矩阵、转置传播
    ├── modadd_dlct.py           # 新增：模加进位方程 / 分区 / 采样器
    └── sbox_dlct_table.py       # 现有
```

### 三个计算机改动要点

**1. Walsh — 从单 S盒扩展到任意轮函数（P1 实现，P0 预留接口）**
- 现在只接受 sbox_table；扩展为接受任意函数真值表（n≤20）。S盒是真值表特例。

**2. Structural — 线性层表达增强（P0）**
- 现在只认一个线性层节点；扩展为支持组合线性层（如 SMS4 的 `L(B)=B⊕(B<<<2)⊕(B<<<10)⊕(B<<<18)⊕(B<<<24)`）。
- 内部先把组合线性层折叠成矩阵，再做 `λ′=Lᵀ(λ)` 转置传播。
- 结构化输入下可直接给 32×32 矩阵表、置换表，或 `xor_rotations` 旋转组合表达式。

**3. ARX — 全新计算机（P0，最大新工作量）**
- 处理模加 / 旋转 / XOR 组合的轮函数。
- **模加 DLCT**：输入差分确定时进位模式确定性可利用；提供两种计算：
  - **分区技术**（笔记：Beierle et al.，条件 DLCT 精确计算）
  - **实验估计**（蒙特卡洛，偏差 ε 需 O(1/ε²) 样本，大位宽默认走这条）
- 旋转只旋转掩码；XOR 确定性（λ·(Δx⊕Δy)=0 时为 2ⁿ⁻¹，否则 −2ⁿ⁻¹）。

### 方法自动选择增强

现有逻辑：`blockSize≤16→walsh，SPN→structural，否则→milp`。升级为结构驱动：

```
结构类型 → 推荐方法（展示给用户，可手动覆盖）
  sbox（单S盒）      → Walsh（P0 实现路径）；暴力枚举为 P1
  spn（并行S盒+线性层） → 结构分解
  arx（模加族）      → 实验估计（P0 默认，大位宽）；分区技术（P0 尽力项）
  feistel           → 结构分解（P1）
  大位宽/多轮         → MILP
```

---

## 结构化输入与演示数据

### 结构化输入模型

在现有 `/analyze/dlct` 请求上新增 `structuredConfig` 字段，与 `roundFunction` 二选一：

```jsonc
{
  "basicParams": { "algorithmName": "SMS4", "blockSize": 32, "branchNum": 4 },
  "analysisScope": "round",
  "computationMethod": "auto",
  "structuredConfig": {
    "structure": "spn",          // sbox | spn | arx | feistel
    "sboxes": [
      { "inputSize": 8, "outputSize": 8, "table": [/* 256项 */] }  // 并列S盒
    ],
    "linearLayer": {             // 结构为 spn 时提供
      "type": "xor_rotations",   // matrix | permutation | xor_rotations | none
      "rotations": [0, 2, 10, 18, 24],   // SMS4: L(B)=⊕ rotate(B, r)
      "bitwidth": 32
    },
    "arxOps": []                 // 结构为 arx 时提供
  }
}
```

- `xor_rotations` 类型为 SMS4 专用：`rotations=[0,2,10,18,24]` 等价于 `L(B)=B⊕B<<<2⊕B<<<10⊕B<<<18⊕B<<<24`，后端展开成矩阵。也支持通用 `matrix`（32×32）与 `permutation`（置换表）。
- ARX 结构用 `arxOps` 表达操作序列：
  ```jsonc
  "arxOps": [
    { "op": "modadd", "inputs": ["x", "y"], "output": "z", "bitwidth": 32 },
    { "op": "rotate", "input": "x", "shift": 7, "direction": "left" },
    { "op": "xor", "inputs": ["a", "b"], "output": "c" }
  ]
  ```

### 演示数据（内置为可选预设，开箱即用，可现场编辑）

| 预设 | 结构 | 关键数据 | P0 对应方法 |
|------|------|---------|------------|
| PRESENT S盒 | sbox | 16项表 `[C,5,6,B,9,0,A,D,3,E,F,8,4,7,1,2]` | Walsh（现有能力）；暴力枚举为 P1 |
| SMS4 轮函数 | spn | 4×8bit S盒（标准256项）+ L=[0,2,10,18,24] | 结构分解 |
| SPECK32 轮函数 | arx | 模加 2³²、旋转 (7,2) | 实验估计（默认）；分区技术为 P0 尽力项，若时间不足可延至 P1 |

- 内置数据即修正后的正确数据，演示零配置。
- 预设以可编辑形式呈现，支持现场改参数（换 S盒、改旋转量）。

### 响应教学增强

在 `DLCTAnalysisResponse` 增加 `methodSelection` 字段：

```jsonc
"methodSelection": {
  "detectedStructure": "spn",        // 结构识别结果
  "recommendedMethod": "structural", // 推荐方法
  "reasoning": "检测到4个并行S盒+线性扩散层，适用结构分解法"
}
```

---

## 前端交互

增强现有 `DLCTModePanel`，不新建页面。

### 1. 结果展示接线（P0，最要紧）

把已存在的 `DLCTBiasList.vue`（高偏差对列表）+ `DLCTTableHeatmap.vue`（热力图）接入面板：
- 分析完成后结果区展示高偏差对列表 + DLCT 表热力图。
- store 增加 `result` 状态承接响应。

### 2. 输入通道切换（P0）

新增「输入方式」配置卡片：
- **图形输入**（默认，现有行为）。
- **结构化参数**：内嵌「演示预设」下拉（PRESENT S盒 / SMS4 / SPECK32），选中即填充表单；可手动编辑 S盒表、线性层、ARX 操作。

### 3. 方法选项与选择理由展示

- 方法下拉增加 **ARX（分区/实验估计）** 选项。
- 结果区顶部展示 `methodSelection.reasoning`——「为什么用这个方法」（对应笔记第五节）。

### 4. Store 扩展

`useDLCTStore` 增加：
- `structuredConfig` 状态
- `inputChannel: 'graph' | 'structured'`
- `result`、`methodSelection` 状态
- `presetName`（选中的演示预设）

### 布局（沿用现有 ConfigPageLayout 卡片流）

```
卡片1 分析范围     （现有）
卡片2 计算方法     （现有 + ARX）
卡片3 输入方式     （新增：图 / 结构化 + 预设下拉 + 表单）
卡片4 分析参数     （现有）
─────────────────────
结果区（新增）: 方法选择理由 + 高偏差对列表 + 热力图
```

---

## 错误处理

| 场景 | 处理 |
|------|------|
| 结构化输入 S盒表长度与 inputSize 不匹配 | ValidationError，指明是哪个 S盒 |
| 线性层矩阵维度错误 / 旋转位宽超界 | ValidationError |
| 结构类型不支持（如 feistel 在 P0 未实现） | 明确报「暂不支持该结构」，建议可用结构 |
| ARX 位宽过大、精确计算不可行 | 自动降级到实验估计，并在 metadata 注明 |
| 实验估计超时/样本不足 | 返回部分结果 + 置信度提示 |
| `roundFunction` 与 `structuredConfig` 同时提供 | 优先结构化输入，返回 warning |
| 两者都不提供 | ValidationError |

---

## 测试策略

| 测试 | 内容 |
|------|------|
| 双通道一致性 | 同一结构用图输入 vs 结构化输入，DLCT 结果必须一致（核心新测试） |
| ARX 正确性 | ① 模加 DLCT 在已知小例子上手算验证；② 分区技术 vs 实验估计在中小位宽下数值吻合（误差在 1/√N 内）；③ XOR/旋转退化情况 |
| 结构分解 | SMS4 L 变换转置传播正确性；小规模 S盒 乘积组合 vs 暴力枚举全表一致 |
| 方法选择 | 三种结构 → 推荐方法映射正确 |
| API | 新 `structuredConfig` 字段校验、`methodSelection` 响应、错误响应 |
| 回归 | 现有 Walsh/Structural/MILP 单测不破坏 |

---

## 已确认的决策

1. 深化方向为差分-线性（DLCT）攻击分析，而非线性扩散层性质分析或算子精度。
2. 演示形式为多算法横向对比（PRESENT S盒 / SMS4 / SPECK32），不新建专用演示页面，重点实现功能本身。
3. 输入方式为「图形 + 结构化参数」双通道，内部归一化为统一表示。
4. 演示算法集以 3 个核心算法为主（+ 可选 DES Feistel，P1）。
5. 预设算法数据不可靠，演示用内置修正数据；不纳入 P0 修复现有图形预设。
6. 设计文档以中文撰写。
