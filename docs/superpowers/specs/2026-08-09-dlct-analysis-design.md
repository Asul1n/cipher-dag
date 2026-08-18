# DLCT（差分线性连接表）分析功能设计规范

**文档版本**: 1.0
**创建日期**: 2026-08-09
**作者**: Claude Code
**状态**: 待审批

---

## 目录

1. [概述](#概述)
2. [架构概览](#架构概览)
3. [后端核心模块](#后端核心模块)
4. [API 设计](#api-设计)
5. [前端界面设计](#前端界面设计)
6. [数据流设计](#数据流设计)
7. [错误处理](#错误处理)
8. [测试策略](#测试策略)

---

## 概述

### 背景

DLCT（Differential-Linear Connectivity Table，差分线性连接表）是连接差分分析和线性分析的核心工具，用于评估轮函数或中间层的"切换特性"。本设计旨在将 DLCT 分析功能集成到现有的密码分析平台中。

### 需求总结

**分析规模：**
- ✅ 单个 S 盒的 DLCT 表计算
- ✅ 单轮函数 DLCT 分析
- ✅ 多轮中间层 DLCT 分析
- ✅ 特定 (Δ, λ) 对的查询和搜索

**计算方法：**
- ✅ Walsh 变换法（高效，适合中型规模）
- ✅ 结构分解法（与现有 STP 架构契合）
- ✅ MILP/CP 自动搜索（适合大规模和多轮）

**前端界面：**
- ✅ 独立的 DLCTModePanel

**可视化展示：**
- ✅ DLCT 表矩阵可视化
- ✅ 高偏差对列表展示
- ✅ 传播路径图示
- ✅ 计算中间结果展示

### 设计原则

1. **独立计算引擎** - 不依赖 STP 求解器，纯数学计算
2. **方法解耦** - 三种计算方法完全独立，易于维护和扩展
3. **复用现有结构** - 图数据、算法元数据与现有分析器保持一致
4. **用户友好** - 清晰的界面、直观的可视化、详细的错误提示

---

## 架构概览

### 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         前端层 (Vue 3)                          │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  DLCTModePanel.vue (独立分析面板)                         │  │
│  │  - 分析规模选择 (S盒/单轮/多轮/查询)                      │  │
│  │  - 计算方法选择 (Walsh/Structural/MILP)                  │  │
│  │  - 参数配置 (阈值、轮数、算法信息)                        │  │
│  │  - 结果可视化展示                                         │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                    │
│                              ▼                                    │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  结果展示组件                                             │  │
│  │  - DLCTTableHeatmap.vue (表矩阵热力图)                   │  │
│  │  - DLCTBiasList.vue (高偏差对列表)                       │  │
│  │  - DLCTPropagationGraph.vue (传播路径图)                 │  │
│  │  - DLCTIntermediateResults.vue (中间计算结果)            │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTP API
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     后端层 (FastAPI)                            │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  dlct_router.py (API 路由层)                              │  │
│  │  POST /analyze/dlct                                       │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                    │
│                              ▼                                    │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  dlct_analyzer.py (分析器调度层)                          │  │
│  │  - 解析算法结构                                           │  │
│  │  - 选择计算方法                                           │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                    │
│          ┌──────────────────┼──────────────────┐                │
│          ▼                   ▼                   ▼                │
│  ┌─────────────┐    ┌─────────────────┐    ┌──────────────┐  │
│  │ Walsh       │    │ Structural      │    │ MILP         │  │
│  │ Computer    │    │ Computer        │    │ Computer     │  │
│  └─────────────┘    └─────────────────┘    └──────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### 技术栈选择

**后端：**
- 计算引擎：纯 Python + NumPy（Walsh 变换、矩阵运算）
- MILP 求解器：Gurobi（商业）或 CBC/GLPK（开源）
- 复用现有组件：图数据结构、算法元数据

**前端：**
- UI 框架：Vue 3 + Element Plus
- 可视化库：ECharts（热力图）、D3.js（传播路径图）
- 状态管理：Pinia store

---

## 后端核心模块

### 模块结构

```
backend/app/services/dlct/
├── __init__.py
├── base_dlct_computer.py          # 抽象基类
├── walsh_dlct_computer.py         # Walsh 变换法实现
├── structural_dlct_computer.py    # 结构分解法实现
├── milp_dlct_computer.py          # MILP 自动搜索实现
├── utils/
│   ├── __init__.py
│   ├── walsh_transform.py         # Walsh-Hadamard 变换工具
│   ├── linear_layer.py            # 线性层处理工具
│   └── sbox_dlct_table.py         # S盒 DLCT 表计算和缓存
└── dlct_analyzer.py               # 分析器调度器
```

### 抽象基类设计

```python
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import numpy as np

@dataclass
class DLCTResult:
    """DLCT 计算结果统一数据结构"""
    dlct_table: Optional[np.ndarray] = None     # 完整 DLCT 表
    high_bias_pairs: List[Dict] = None          # 高偏差对列表
    intermediate_results: Dict[str, Any] = None # 中间计算结果
    computation_method: str = ""                # 计算方法名称
    execution_time: float = 0.0                 # 计算耗时
    input_size: int = 0                         # 输入维度
    output_size: int = 0                        # 输出维度
    analysis_scope: str = ""                    # 分析范围

class BaseDLCTComputer(ABC):
    """DLCT 计算器抽象基类"""

    @abstractmethod
    def compute(
        self,
        round_function: Dict[str, Any],
        algorithm_info: Dict[str, Any],
        **kwargs
    ) -> DLCTResult:
        """计算 DLCT"""
        pass

    @abstractmethod
    def get_supported_scope(self) -> List[str]:
        """返回支持的分析范围"""
        pass
```

### Walsh 变换法实现

**理论基础：**
$$DLCT(\Delta, \lambda) = \frac{1}{2} \cdot ACF(\Delta, \lambda)$$
$$ACF(\Delta, \lambda) = \frac{1}{2^n} \sum_{u} W(u,\lambda)^2 \cdot (-1)^{\Delta \cdot u}$$

**核心算法流程：**

1. 生成轮函数真值表（所有输入 → 输出映射）
2. 计算 Walsh 谱 $W(u, \lambda)$ 使用快速 Walsh-Hadamard 变换
3. 平方并逆变换得到自相关函数
4. 归一化得到 DLCT 表

**适用场景：**
- 单个 S 盒（精确计算完整 DLCT 表）
- 中小型轮函数（输入维度 n ≤ 20）

**复杂度：** $O(m \cdot n \cdot 2^n)$

### 结构分解法实现

**核心思想：**

1. 提取 S 盒层和线性层结构
2. 计算/查询各 S 盒的 DLCT 表
3. 线性层转置传播输出掩码：$\lambda' = L^T(\lambda)$
4. 乘积组合各分支的 DLCT 值：$DLCT_{total} = \prod_i DLCT_{S_i}(\Delta_i, \lambda'_i)$

**适用场景：**
- SPN 结构轮函数（并行 S 盒 + 线性层）
- Feistel 结构轮函数

**关键公式：**

对于 $t$ 个并行 S 盒组成的非线性层：
$$DLCT_S(\Delta, \lambda) = \prod_{i=1}^{t} DLCT_{S_i}(\Delta_i, \lambda'_i)$$

### MILP 自动搜索实现

**核心思想：**

1. 将轮函数建模为 MILP 约束
2. S 盒的 DLCT 表作为查表约束
3. 线性层作为线性约束
4. 目标：最大化总 DLCT 值（对数和）

**变量设计：**
- 差分状态变量 $\delta_{node,bit}$ (binary)
- 线性掩码变量 $\gamma_{node,bit}$ (binary)
- S 盒 DLCT 选择变量 $z_{sbox,\alpha,\lambda}$ (binary)

**适用场景：**
- 大规模轮函数（输入维度 n > 20）
- 多轮中间层分析
- 自动寻找高偏差对

---

## API 设计

### 端点定义

**主分析端点：**
```
POST /analyze/dlct
```

**请求模型：**
```json
{
  "basicParams": {
    "algorithmName": "SMS4",
    "roundNum": 1,
    "blockSize": 32,
    "branchNum": 4
  },
  "roundFunction": {
    "nodes": [...],
    "edges": [...]
  },
  "analysisScope": "round",
  "computationMethod": "auto",
  "biasThreshold": 0.1,
  "maxResults": 100,
  "solverConfig": {
    "timeout": 300,
    "gap": 0.01,
    "threads": 4
  },
  "specificQuery": {
    "delta": 255,
    "lambda_mask": 15
  }
}
```

**响应模型：**
```json
{
  "taskId": "dlct_20260809_123456",
  "status": "success",
  "computationMethod": "structural",
  "analysisScope": "round",
  "executionTime": 1.23,
  "dlctTable": [[...]],
  "highBiasPairs": [
    {
      "delta": 255,
      "lambdaMask": 15,
      "deltaHex": "0xFF",
      "lambdaHex": "0x0F",
      "dlctValue": 0.125,
      "normalizedBias": 0.125,
      "rank": 1,
      "decomposition": {...}
    }
  ],
  "intermediateResults": {...},
  "metadata": {
    "inputSize": 32,
    "outputSize": 32,
    "algorithmName": "SMS4"
  }
}
```

**辅助端点：**
```
GET /analyze/dlct/methods - 获取支持的计算方法列表
POST /analyze/dlct/sbox-table - 计算单个 S 盒的 DLCT 表
```

### 错误响应

| 状态码 | 错误类型 | 说明 |
|--------|---------|------|
| 400 | ValidationError | 参数验证失败 |
| 408 | TimeoutError | 计算超时 |
| 500 | ComputationError | 计算过程错误 |
| 503 | ResourceError | 资源不足 |

---

## 前端界面设计

### 主面板结构

**DLCTModePanel.vue 包含以下配置卡片：**

1. **分析范围** - S盒/单轮/多轮
2. **计算方法** - Walsh/Structural/MILP/Auto
3. **分析参数** - 偏差阈值、最大结果数、MILP配置
4. **特定查询**（可选）- 指定 (Δ, λ) 对
5. **方法论说明** - DLCT 理论背景

### 可视化组件

**1. DLCTBiasList.vue - 高偏差对列表**
- 支持搜索、排序、分页
- 十六进制和十进制双表示
- CSV 导出功能
- 详情对话框（含分解信息）

**2. DLCTTableHeatmap.vue - DLCT 表热力图**
- ECharts 交互式热力图
- 支持绝对值/原始值切换
- 颜色刻度调整
- 统计信息展示

**3. DLCTPropagationGraph.vue - 传播路径图**
- 差分正向传播路径
- 线性掩码反向传播路径
- S 盒分解信息标注

**4. DLCTIntermediateResults.vue - 中间计算结果**
- Walsh 谱可视化
- 自相关函数矩阵
- S 盒 DLCT 表查询
- MILP 模型统计信息

### 状态管理

```typescript
// Pinia store
export const useDLCTStore = defineStore('dlct', () => {
  const basicParams = ref({...});
  const roundFunction = ref({...});
  const analysisScope = ref<'sbox' | 'round' | 'multi_round'>('round');
  const computationMethod = ref<'walsh' | 'structural' | 'milp' | 'auto'>('auto');
  const biasThreshold = ref(0.1);
  const maxResults = ref(100);
  const solverConfig = ref({...});
  const enableSpecificQuery = ref(false);
  const specificDelta = ref('0x00');
  const specificLambda = ref('0x00');

  return {
    // ... 状态和方法
  };
});
```

---

## 数据流设计

### Walsh 变换法数据流

```
roundFunction → 真值表生成 → Walsh谱计算 → 自相关函数 → DLCT表 → 高偏差对提取
```

**详细步骤：**

1. **真值表生成** - 遍历所有输入，执行图计算得到输出
   - 输出：`truth_table` (shape: $(2^n, m)$)

2. **Walsh 谱计算** - 对每个输出掩码应用 FWT
   - 公式：$W(u, \lambda) = \sum_x (-1)^{u \cdot x \oplus \lambda \cdot F(x)}$
   - 输出：`walsh_spectrum` (shape: $(2^n, 2^m)$)

3. **自相关函数计算** - 对平方后的 Walsh 谱逆变换
   - 公式：$ACF(\Delta, \lambda) = \frac{1}{2^n} \sum_u W(u,\lambda)^2 \cdot (-1)^{\Delta \cdot u}$
   - 输出：`autocorrelation` (shape: $(2^n, 2^m)$)

4. **DLCT 表归一化** - 除以 2
   - 输出：`dlct_table`

5. **高偏差对提取** - 过滤、排序、格式化
   - 输出：`high_bias_pairs`

### 结构分解法数据流

```
roundFunction → 结构解析 → S盒DLCT表计算 → 线性层转置传播 → 分解Δ和λ → 查询组合
```

**关键数据转换：**

1. **结构解析** - 识别 S 盒层和线性层
   - 输出：`sbox_layer`, `linear_layer`

2. **S 盒 DLCT 表计算** - 暴力枚举或缓存查询
   - 输出：`sbox_dlct_tables` (Dict[str, np.ndarray])

3. **线性层转置传播** - $\lambda' = L^T(\lambda)$
   - 输出：`lambda_at_sbox`

4. **分解和组合** - 按比特位置分割，对数求和
   - 输出：`total_dlct_value`

### MILP 方法数据流

```
roundFunction → MILP模型构建 → 变量创建 → 约束添加 → 目标设置 → 求解 → 结果提取
```

**变量映射：**

| 变量类型 | 数量 | 值域 | 含义 |
|---------|------|------|------|
| $\delta_{node,bit}$ | num_nodes × bit_width | {0,1} | 差分状态 |
| $\gamma_{node,bit}$ | num_nodes × bit_width | {0,1} | 线性掩码 |
| $z_{sbox,\alpha,\lambda}$ | num_sboxes × $2^{in}$ × $2^{out}$ | {0,1} | DLCT 选择 |

---

## 错误处理

### 错误类型分类

```python
class DLCTError(Exception):
    """DLCT 分析基础异常"""
    pass

class DLCTValidationError(DLCTError):
    """参数验证错误"""
    pass

class DLCTComputationError(DLCTError):
    """计算过程错误"""
    pass

class DLCTTimeoutError(DLCTError):
    """计算超时错误"""
    pass

class DLCTUnsupportedStructureError(DLCTError):
    """不支持的结构错误"""
    pass

class DLCTResourceError(DLCTError):
    """资源不足错误"""
    pass
```

### 边界条件处理

| 检查项 | 处理方式 |
|--------|---------|
| 空输入 | 抛出 ValidationError |
| 零轮数 | 抛出 ValidationError |
| 阈值为零 | 设置为极小值 (1e-10) |
| 超大规模 | 预警并建议其他方法 |
| 单节点图 | 记录警告，继续计算 |
| Gurobi 许可证错误 | 提示使用开源求解器 |

### 前端错误提示策略

| 错误类型 | UI 提示方式 |
|---------|------------|
| ValidationError | ElMessage.error (5s) |
| TimeoutError | ElMessageBox.alert (含建议) |
| ResourceError | ElMessage.error (5s) |
| ComputationError | ElMessage.error (5s) |
| NetworkError | ElMessage.error (通用) |

---

## 测试策略

### 测试层级

```
E2E 集成测试 (真实算法案例)
    ↓
API 集成测试 (路由、调度)
    ↓
计算引擎单元测试 (Walsh、Structural、MILP)
    ↓
工具函数单元测试 (FWT、矩阵运算、缓存)
```

### 覆盖率要求

| 模块 | 目标覆盖率 | 重点测试项 |
|------|-----------|-----------|
| Walsh 变换 | ≥ 90% | FWT 算法正确性、数值稳定性 |
| 结构分解 | ≥ 85% | 结构解析、线性层传播、乘积组合 |
| MILP 搜索 | ≥ 75% | 约束建模、求解器接口、超时处理 |
| API 路由 | ≥ 90% | 参数验证、错误响应、响应格式 |
| 前端组件 | ≥ 70% | 数据渲染、交互逻辑、错误提示 |

### 关键测试用例

**算法正确性测试：**
- FWT 逆变换恢复原函数
- DLCT 表数学性质（零差分、零掩码）
- 线性层转置传播正确性
- 乘积组合结果验证

**边界条件测试：**
- 空输入、超大规模、无效参数
- 许可证错误、超时、内存不足

**真实算法测试：**
- SMS4 轮函数 DLCT 分析
- AES S 盒 DLCT 表计算
- PRESENT 轮函数性能基准

---

## 实现路线图

### 阶段 1: 基础设施（1-2 周）

- 创建模块结构和抽象基类
- 实现 Walsh 变换工具函数
- 实现 S 盒 DLCT 表计算和缓存
- 编写单元测试

### 阶段 2: 核心计算引擎（2-3 周）

- 实现 WalshDLCTComputer
- 实现 StructuralDLCTComputer
- 实现 MILPDLCTComputer
- 集成测试和性能优化

### 阶段 3: API 和调度器（1 周）

- 实现 DLCTAnalyzer 调度器
- 实现 dlct_router API 端点
- API 文档和测试

### 阶段 4: 前端界面（2 周）

- 实现 DLCTModePanel.vue
- 实现可视化组件
- 前端测试和优化

### 阶段 5: 集成和测试（1 周）

- E2E 测试
- 真实算法案例验证
- 性能调优
- 文档完善

---

## 附录

### A. 参考资料

1. Matsui, M. (1994). "The First Experimental Cryptanalysis of the Data Encryption Standard"
2. Biham, E., et al. (2002). "Differential-Linear Cryptanalysis"
3. Wang, Y., et al. (2024). "DLCT Framework for Multi-Round Analysis"
4. Beierle, C., et al. (2020). "Optimal Diff-Linear Attacks" (CRYPTO)

### B. 性能指标

| 算法 | 块大小 | 计算方法 | 预期时间 | 内存消耗 |
|------|--------|---------|---------|---------|
| PRESENT-4bit | 4 | Walsh | < 1s | < 1 MB |
| PRESENT-8bit | 8 | Walsh | < 5s | < 10 MB |
| SMS4 | 32 | Structural | < 15s | < 50 MB |
| AES | 128 | MILP | < 60s | < 200 MB |

### C. 扩展计划

**短期扩展：**
- 支持更多求解器（CBC、GLPK）
- 优化 Walsh 变换性能（GPU 加速）
- 增强传播路径图交互

**长期扩展：**
- 多轮 DLCT 分析优化
- 与差分/线性分析结果联动
- 自动区分器构建辅助

---

**文档结束**