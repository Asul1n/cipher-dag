# STP 线性分析完善设计规范

**版本:** 1.0
**日期:** 2026-08-05
**作者:** Claude Code
**状态:** 待审核

---

## 1. 概述

### 1.1 背景

CryptoPlatform 平台已完成 STP 差分分析的完整实现，包括：
- 单路径验证、最优搜索、路径枚举
- 约束系统
- All-SAT 和最优搜索功能

但线性密码分析部分仅有基础算子框架，缺少：
- 完整的线性分析器（`StpLinearAnalyzer`）
- 线性分析 API 端点（`/analyze/linear`）
- MODADD 等非线性操作的线性近似实现
- 前端与后端的完整集成

### 1.2 目标

完善 STP 线性密码分析功能，实现对 ARX 类算法的完整线性分析支持：
- 支持单路径验证、最优特征搜索、路径枚举
- 复用现有约束系统
- 支持 XOR, MODADD, ROTATE, PERMUTE 等 ARX 操作
- 前端 UI 复用 FixedModePanel，根据分析类型调用不同 API

### 1.3 范围

**包含：**
- `BaseAnalyzer` 抽象基类创建
- `StpLinearAnalyzer` 实现
- `StpLinearVM` 变量管理器
- MODADD 线性近似实现
- `/analyze/linear` API 端点
- 前端集成（复用现有 UI）
- 单元测试和集成测试

**不包含：**
- S-box 的线性分布表（LAT）支持（后续版本）
- MILP 线性分析（后续版本）
- 复杂的条件约束

### 1.4 关键决策

| 决策点 | 选择 | 理由 |
|--------|------|------|
| 实现方式 | 统一抽象基类 | 最大化代码复用，便于后续 MILP 支持 |
| 算子范围 | ARX 优先（XOR, MODADD, ROTATE, PERMUTE） | 避免 S-box LAT 表的复杂性，快速实现基础功能 |
| MODADD 建模 | 简化近似 + 精确近似（可选） | 简化版快速验证，精确版用于准确分析 |
| 前端集成 | 复用 FixedModePanel | 最小化前端改动，利用现有 UI |

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                     前端层 (Vue 3 + TypeScript)              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ FixedModePanel.vue                                    │  │
│  │ - 分析类型选择：差分 / 线性                            │  │
│  │ - 根据 analysisType 调用不同 API                      │  │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
│  ┌────────────────────────┴────────────────────────────┐   │
│  │                                                       │   │
│  ▼                                                       ▼   │
│ api/analyze/diff.ts                            api/analyze/linear.ts │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ HTTP POST
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                     后端层 (FastAPI + Python)                │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ API Router                                             │  │
│  │ - /analyze/differential (现有)                         │  │
│  │ - /analyze/linear (新增)                               │  │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
│  ┌────────────────────────┴────────────────────────────┐   │
│  │                                                       │   │
│  ▼                                                       ▼   │
│ StpDiffAnalyzer                           StpLinearAnalyzer  │
│ (继承 BaseAnalyzer)                      (继承 BaseAnalyzer) │
│                           │                                  │
│  ┌────────────────────────┴────────────────────────────┐   │
│  │ BaseAnalyzer (抽象基类)                              │   │
│  │ - 图解析逻辑                                          │   │
│  │ - 变量管理                                            │   │
│  │ - 约束应用                                            │   │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
│  ┌────────────────────────┴────────────────────────────┐   │
│  │ OperatorRegistry                                      │   │
│  │ - stp/diff namespace (现有)                          │   │
│  │ - stp/linear namespace (补充)                        │   │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
│  ┌────────────────────────┴────────────────────────────┐   │
│  │ STPSolver (现有)                                      │   │
│  │ - SAT/UNSAT 判定                                      │   │
│  │ - All-SAT 枚举                                        │   │
│  │ - 最优搜索                                            │   │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 类继承体系

```
BaseAnalyzer (新建抽象基类)
├── StpDiffAnalyzer (重构为子类)
│   └── namespace="stp/diff"
├── StpLinearAnalyzer (新建)
│   └── namespace="stp/linear"
├── MilpDiffAnalyzer (未来扩展)
└── MilpLinearAnalyzer (未来扩展)
```

### 2.3 数据流

```
用户选择"线性分析" → FixedModePanel
  ↓
调用 linearService.startLinearAnalysis('fixed')
  ↓
POST /analyze/linear { graphData, constraints }
  ↓
StpLinearAnalyzer.parse() → CVC 代码
  ↓
STPSolver.solve() → 线性特征解
  ↓
格式化响应（input_mask, output_mask, bias）
  ↓
前端 LinearResultPanel 显示结果
```

---

## 3. 核心组件设计

### 3.1 BaseAnalyzer 抽象基类

**职责：**
- 提供图解析、变量管理的公共逻辑
- 定义抽象方法供子类实现

**关键方法：**

```python
class BaseAnalyzer(ABC):
    """密码分析器抽象基类"""
    
    def __init__(self, payload: Dict, config: Dict = None):
        # 初始化基本参数
        # 提取图数据（nodes, edges）
        # 初始化约束系统
    
    # 公共方法
    def set_user_constraints(self, constraints: List[Dict]) -> None:
        """设置用户约束"""
    
    def parse(self) -> Dict[str, Any]:
        """解析图并生成约束（模板方法）"""
    
    # 抽象方法
    @abstractmethod
    def _parse_round(self, round_idx: int) -> None:
        """解析单轮约束（子类实现）"""
    
    @abstractmethod
    def _get_namespace(self) -> str:
        """获取算子命名空间"""
    
    @abstractmethod
    def _build_result(self) -> Dict[str, Any]:
        """构建最终结果"""
    
    @abstractmethod
    def _apply_user_constraints(self) -> None:
        """应用用户约束"""
    
    # 辅助方法
    def get_var(self, node_id: str, round_idx: int) -> str:
        """获取节点在指定轮次的变量名"""
    
    def ensure_declaration(self, var_name: str, width: int) -> None:
        """确保变量已声明"""
```

**设计要点：**
- 使用模板方法模式：`parse()` 定义骨架，子类填充细节
- 抽象方法最小化：只要求子类实现差异部分
- 提供默认实现：辅助方法可直接使用或覆盖

### 3.2 StpLinearAnalyzer 线性分析器

**职责：**
- 生成线性掩码传播的 CVC 约束
- 使用转置矩阵处理置换操作
- 应用线性特定的用户约束

**关键差异点（vs. 差分分析）：**

| 特性 | 差分分析 | 线性分析 |
|------|----------|----------|
| 变量含义 | 差分值 (ΔX) | 线性掩码 (ΓX) |
| 置换操作 | 使用原矩阵 M | 使用转置矩阵 M^T |
| 概率度量 | 差分概率 | 线性偏差 (bias) |
| 目标函数 | 最小化权重 | 最小化偏差（或最大化 bias） |

**核心方法实现：**

```python
class StpLinearAnalyzer(BaseAnalyzer):
    def _get_namespace(self) -> str:
        return "stp/linear"
    
    def _parse_round(self, round_idx: int) -> None:
        # 1. 声明输入输出掩码变量
        # 2. 遍历节点，调用线性算子
        # 3. 使用转置矩阵连接轮间变量
    
    def _link_rounds(self, round_idx: int) -> None:
        """使用转置矩阵连接相邻轮"""
        # 关键：output_mask_r1 = M^T * input_mask_r2
        # 而非差分的：output_diff_r1 = M * input_diff_r2
    
    def _apply_user_constraints(self) -> None:
        """应用线性约束"""
        # 固定输入掩码：ASSERT(input_mask_1_r1 = 0x80000000)
        # 固定输出掩码：ASSERT(output_mask_1_r3 = 0x00000001)
```

### 3.3 StpLinearVM 变量管理器

**职责：**
- 管理线性掩码变量的声明和索引
- 支持变量固定（用于约束系统）
- 生成初始非零约束（至少一个输入掩码非零）

**关键数据结构：**

```python
class StpLinearVM:
    def __init__(self):
        self.variables: Dict[str, Dict] = {}        # 变量元数据
        self.round_vars: Dict[int, List[str]] = {}  # 按轮次索引
        self.type_vars: Dict[str, List[str]] = {}   # 按类型索引
        self.fixed_values: Dict[str, str] = {}      # 固定值
    
    def register_variable(self, var_name, round_idx, var_type, branch_idx):
        """注册变量并建立索引"""
    
    def fix_variable(self, var_name, value):
        """固定变量值"""
    
    def generate_initial_mask_constraints(self) -> List[str]:
        """生成初始非零约束"""
```

---

## 4. ARX 操作实现

### 4.1 XOR 操作

**线性分析特性：**
- Γ(a ⊕ b) = Γa ⊕ Γb
- 与差分分析完全一致

**实现：**
```python
# 复用现有 handle_xor_impl
@OperatorRegistry.register("xor", namespace="stp/linear")
def handle_stp_linear_xor(backend, dst, srcs, props):
    handle_xor_impl(backend, dst, srcs, props)
```

### 4.2 ROTATE 操作

**线性分析特性：**
- 线性掩码随数据一起移动
- 如果 x' = ROTATE(x, n)，则 Γx' = ROTATE(Γx, n)
- 与差分分析一致

**实现：**
```python
@OperatorRegistry.register("rotate", namespace="stp/linear")
def handle_stp_linear_rotate(backend, dst, srcs, props):
    shift_amount = props.get('shift', 0)
    direction = props.get('direction', 'left')
    
    src_var = srcs[0]
    if direction == 'left':
        constraint = f"ASSERT({dst} = {src_var} << {shift_amount} | {src_var} >> {32-shift_amount});"
    else:
        constraint = f"ASSERT({dst} = {src_var} >> {shift_amount} | {src_var} << {32-shift_amount});"
    
    backend.constraints.append(constraint)
```

### 4.3 PERMUTE 操作

**线性分析特性（关键区别）：**
- 差分分析：output_diff = M * input_diff
- 线性分析：output_mask = M^T * input_mask（使用转置矩阵）

**实现：**
```python
# 已在 linear.py 中实现
@OperatorRegistry.register("permute", namespace="stp/linear")
def handle_stp_linear_permute(backend, dst, srcs, props):
    inP = srcs[0]
    outP = props.get('out_name', dst)
    
    inP_array = [f"{inP}_{i}" for i in range(word_size - 1, -1, -1)]
    
    # 关键：使用转置矩阵
    outP_array = backend.config.matrix_transpose_mul(inP_array)
    
    # 生成约束
    backend.constraints.append(f"ASSERT({inP} = {inP_cascade});")
    backend.constraints.append(f"ASSERT({outP} = {outP_cascade});")
```

### 4.4 MODADD 操作（核心难点）

**线性分析特性：**
- 模加法的线性近似：Γz · z ≈ Γx · x ⊕ Γy · y ⊕ bias
- 偏差取决于 Γx, Γy, Γz 的选择
- 需要引入 carry bits 的线性近似

**实现策略：**

提供两种模式：

#### 模式一：简化近似（默认）

```python
def _apply_simple_modadd_approx(backend, x_var, y_var, z_var, width):
    """
    简化近似：Γz = Γx ⊕ Γy
    
    优点：
    - 约束简单，易于理解
    - 快速验证线性特征
    
    缺点：
    - 偏差较大，不够精确
    - 适用于基础分析
    """
    constraint = f"ASSERT({z_var} = {bvxor(x_var, y_var)});"
    backend.constraints.append(constraint)
    
    # 固定权重（简化）
    weight_var = f"weight_{z_var}"
    backend.ensure_declaration(weight_var, 32)
    weight_val = width // 2
    backend.constraints.append(f"ASSERT({weight_var} = 0hex{weight_val:08X});")
    backend.weight_vars.append(weight_var)
```

#### 模式二：精确近似（可选）

```python
def _apply_precise_modadd_approx(backend, x_var, y_var, z_var, width):
    """
    精确近似：引入 carry bits 的线性关系
    
    优点：
    - 偏差更精确
    - 适用于准确分析
    
    缺点：
    - 约束复杂，求解较慢
    - 需要声明辅助变量
    """
    # 声明 carry bits
    carry_vars = []
    for i in range(width):
        carry_var = f"carry_{z_var}_{i}"
        backend.ensure_declaration(carry_var, 1)
        carry_vars.append(carry_var)
    
    # 为每一位生成约束
    for i in range(width):
        # z[i] = x[i] XOR y[i] XOR carry[i-1]
        # carry[i] 的线性近似...
```

**属性控制：**
```python
# 在节点 props 中指定
node = {
    "type": "modadd",
    "props": {
        "use_simple_approx": True,  # True=简化，False=精确
        "width": 32
    }
}
```

---

## 5. API 设计

### 5.1 线性分析端点

**端点：** `POST /analyze/linear`

**请求格式：**

```json
{
  "basicParams": {
    "algorithmName": "ChaCha",
    "roundNum": 3,
    "blockSize": 256,
    "branchNum": 4
  },
  "roundFunction": {
    "nodes": [...],
    "edges": [...]
  },
  "mode": "single",
  "solverConfig": {
    "engine": "stp"
  },
  "constraints": [
    {
      "targetType": "input",
      "targetId": "input1",
      "round": 1,
      "bits": [...],
      "enabled": true
    }
  ]
}
```

**响应格式：**

```json
{
  "task_id": "uuid",
  "status": "SUCCESS",
  "domain": "linear",
  "task_type": "linear_auto_search",
  "execution_time": 3.24,
  "data": {
    "solve_status": "SAT",
    "solutions": [
      {
        "input_masks": {
          "branch_1": "0x80000000",
          "branch_2": "0x00000000"
        },
        "output_masks": {
          "branch_1": "0x00000001",
          "branch_2": "0x00000000"
        },
        "total_bias": "2^-12",
        "rounds": [
          {
            "round": 1,
            "input_masks": {"branch_1": "0x80000000"},
            "output_masks": {"branch_1": "0x40000000"}
          }
        ]
      }
    ],
    "engine": "stp",
    "analysis_type": "linear"
  }
}
```

### 5.2 搜索模式映射

| 前端 mode | 后端 SearchMode | 说明 |
|-----------|-----------------|------|
| single | single | 验证单条线性特征 |
| optimal | optimal | 搜索最优线性特征 |
| all_sat | all_sat | 枚举所有线性特征 |
| fixed | single | 固定模式（单解） |
| auto | all_sat | 自动模式（枚举） |

### 5.3 错误响应

```json
{
  "detail": {
    "error_code": 2002,
    "error_type": "UnsupportedOperatorError",
    "message": "当前版本不支持 S-box 线性分析",
    "suggestion": "请使用 ARX 类算法，或等待后续版本支持",
    "context": {
      "algorithm": "AES",
      "rounds": 3
    }
  }
}
```

---

## 6. 前端设计

### 6.1 复用 FixedModePanel

**修改点：**

```vue
<template>
  <el-form-item label="分析类型">
    <el-select v-model="store.fixedParams.analysisType">
      <el-option label="差分分析" value="diff" />
      <el-option label="线性分析" value="linear" />
    </el-select>
  </el-form-item>
</template>

<script setup>
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'

const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

async function submitAnalysis() {
  const analysisType = store.fixedParams.analysisType
  
  if (analysisType === 'linear') {
    await linearService.startLinearAnalysis('fixed')
  } else {
    await diffService.startDifferentialAnalysis('fixed')
  }
}
</script>
```

### 6.2 结果展示

**新增组件：** `LinearResultPanel.vue`

显示内容：
- 输入掩码（input_masks）
- 输出掩码（output_masks）
- 总偏差（total_bias）
- 各轮掩码传播详情

---

## 7. 错误处理

### 7.1 错误分类

| 错误类型 | 错误码范围 | 示例 |
|---------|-----------|------|
| 配置错误 | 1001-1999 | 参数缺失、格式错误 |
| 算子错误 | 2001-2999 | 不支持的算子、S-box 未实现 |
| 求解器错误 | 3001-3999 | STP 未安装、超时、语法错误 |
| 约束错误 | 4001-4999 | 无效约束、冲突 |

### 7.2 友好提示

```python
class LinearAnalysisErrorHandler:
    ERROR_MESSAGES = {
        ErrorCode.SBOX_NOT_SUPPORTED: {
            "message": "当前版本不支持 S-box 线性分析",
            "suggestion": "请使用 ARX 类算法（ChaCha、Salsa、SPECK等），或等待后续版本支持"
        },
        ErrorCode.STP_NOT_INSTALLED: {
            "message": "STP 求解器未安装",
            "suggestion": "请安装: sudo apt-get install stp (Ubuntu) 或 brew install stp (macOS)"
        }
    }
```

---

## 8. 测试策略

### 8.1 单元测试

**测试目标：**
- 变量管理器功能（注册、固定、索引）
- 算子注册和调用
- CVC 代码生成
- 用户约束应用

**覆盖率目标：** > 80%

### 8.2 集成测试

**测试场景：**
- 简单 XOR 路径分析
- MODADD 线性近似
- 用户约束集成
- 多轮分析

**验证点：**
- 解的有效性（满足约束）
- 响应时间（单轮 < 5s，3轮 < 30s）
- 错误处理（不支持的算子、超时等）

### 8.3 性能测试

| 场景 | 预期响应时间 |
|------|-------------|
| 单轮简单路径 | < 5 秒 |
| 3 轮 ARX 分析 | < 30 秒 |
| 5 轮分析 | < 2 分钟 |
| 用户约束（5条） | < 10 秒 |

---

## 9. 实施计划

| 阶段 | 任务 | 时间 | 输出 |
|------|------|------|------|
| **Phase 1: 基础架构** | | | |
| 1.1 | 创建 BaseAnalyzer 抽象基类 | 0.5 天 | base_analyzer.py |
| 1.2 | 重构 StpDiffAnalyzer 继承基类 | 1 天 | 重构后的分析器 |
| 1.3 | 创建 StpLinearVM 变量管理器 | 0.5 天 | stp_linear_vm.py |
| **Phase 2: 核心分析器** | | | |
| 2.1 | 实现 StpLinearAnalyzer 核心逻辑 | 1.5 天 | stp_linear_analyzer.py |
| 2.2 | 实现 MODADD 线性近似 | 1 天 | nonlinear.py |
| 2.3 | 实现 ROTATE 算子 | 0.5 天 | linear.py 补充 |
| **Phase 3: API 和前端** | | | |
| 3.1 | 创建 /analyze/linear API 端点 | 0.5 天 | linear_router.py |
| 3.2 | 实现 API 错误处理 | 0.5 天 | 错误处理模块 |
| 3.3 | 前端 API 服务层 | 0.5 天 | linear.ts |
| 3.4 | 前端 UI 集成 | 0.5 天 | 修改现有组件 |
| **Phase 4: 测试和文档** | | | |
| 4.1 | 单元测试 | 1 天 | 测试文件 |
| 4.2 | 集成测试 | 1 天 | 集成测试 |
| 4.3 | 文档编写 | 0.5 天 | 使用文档 |

**总计：约 8 天**

---

## 10. 文件结构

### 10.1 后端新增文件

```
backend/app/services/
├── analyzers/
│   ├── base_analyzer.py           # 新增：抽象基类
│   ├── stp_linear_analyzer.py     # 新增：线性分析器
│   └── linear_error_handler.py    # 新增：错误处理
│
├── vm/
│   └── stp_linear_vm.py           # 新增：变量管理器
│
├── operators/stp/stp_linear/
│   ├── linear.py                  # 已有：补充 ROTATE
│   └── nonlinear.py               # 补充：MODADD 实现
│
└── api/
    └── linear_router.py           # 新增：API 路由
```

### 10.2 前端新增文件

```
frontend/src/
├── api/analyze/
│   └── linear.ts                  # 新增：线性分析 API
│
└── components/analysis/
    └── LinearResultPanel.vue      # 新增：结果展示组件
```

---

## 11. 验收标准

### 11.1 功能验收

- ✅ 能够对 ARX 类算法进行单路径线性分析
- ✅ 支持最优线性特征搜索（optimal 模式）
- ✅ 支持所有线性路径枚举（all_sat 模式）
- ✅ 用户约束系统正常工作（固定输入/输出掩码）
- ✅ 前端能够调用 API 并正确显示结果

### 11.2 质量验收

- ✅ 单元测试覆盖率 > 80%
- ✅ 集成测试通过（所有场景）
- ✅ 错误处理完善，提示友好
- ✅ 代码符合项目规范（命名、注释、类型标注）

### 11.3 性能验收

- ✅ 单轮分析响应时间 < 5 秒
- ✅ 3 轮分析响应时间 < 30 秒
- ✅ 支持 up to 5 轮的分析

---

## 12. 后续扩展

### 12.1 Phase 2 功能（v2.0）

- S-box 线性分布表（LAT）支持
- MILP 线性分析引擎
- 复杂的条件约束
- 线性特征可视化（在图上显示掩码传播）

### 12.2 兼容性保证

- 保持与现有差分分析的完全兼容
- 线性分析为新增功能，不影响现有流程
- 后端 API 向后兼容（可选参数）
- 前端渐进式增强

---

## 13. 风险和挑战

### 13.1 技术风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| MODADD 近似精度不足 | 分析结果不够准确 | 提供简化版和精确版两种模式 |
| 重构 StpDiffAnalyzer 可能引入 bug | 影响现有功能 | 充分的单元测试和回归测试 |
| STP 求解器性能限制 | 长轮数分析超时 | 提供超时提示，建议减少轮数 |

### 13.2 进度风险

| 风险 | 概率 | 缓解措施 |
|------|------|----------|
| MODADD 实现复杂度超预期 | 中 | 预留缓冲时间，优先实现简化版 |
| 前端集成问题 | 低 | 复用现有 UI，最小化改动 |

---

## 附录 A：MODADD 线性近似数学原理

### A.1 模加法的线性近似

对于 z = x + y mod 2^n，有：

Γz · z = Γx · x ⊕ Γy · y ⊕ bias

其中 bias 取决于 Γx, Γy, Γz 的 Hamming weight 和进位传播。

### A.2 Makkarnean 近似

使用 carry bits 的线性近似：

c[i] = x[i]·y[i] ⊕ x[i]·c[i-1] ⊕ y[i]·c[i-1]

简化为：

c[i] ≈ x[i] ⊕ y[i] ⊕ c[i-1] (概率 < 1)

### A.3 偏差计算

偏差 ε 满足：

|ε| ≤ 2^(-wt(Γx) - wt(Γy) + 1)

其中 wt(Γ) 表示 Hamming weight。

---

## 附录 B：示例用法

### B.1 简单线性分析请求

```bash
curl -X POST http://localhost:8000/analyze/linear \
  -H "Content-Type: application/json" \
  -d '{
    "basicParams": {
      "algorithmName": "ChaCha",
      "roundNum": 2,
      "blockSize": 256,
      "branchNum": 4
    },
    "roundFunction": {
      "nodes": [...],
      "edges": [...]
    },
    "mode": "single"
  }'
```

### B.2 带约束的线性分析

```bash
curl -X POST http://localhost:8000/analyze/linear \
  -H "Content-Type: application/json" \
  -d '{
    "basicParams": {...},
    "roundFunction": {...},
    "mode": "optimal",
    "constraints": [
      {
        "targetType": "input",
        "targetId": "input1",
        "round": 1,
        "bits": [
          {"position": 31, "value": 1},
          {"position": 30, "value": 0},
          ...
        ],
        "enabled": true
      }
    ]
  }'
```

---

**文档结束**