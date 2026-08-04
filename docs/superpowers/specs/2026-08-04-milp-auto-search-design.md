# MILP 自动化搜索拓展设计

## 概述

在现有 STP/SMT 求解器基础上，新增 MILP（Mixed Integer Linear Programming）求解能力，支持更强大的密码分析功能。

**目标**：
- 实现最优差分路径搜索（概率最大化）
- 实现最小活跃 S-box 搜索
- 支持差分概率精确计算
- 支持长轮数路径搜索
- 用户可灵活切换 STP/MILP 求解器

**求解器选择**：CBC/COIN-OR（开源免费）

**建模方式**：PuLP API + LP/MPS 文件导出

---

## 架构设计

### 整体架构

```
┌─────────────────────────────────────────────────────────┐
│                    API Layer (main.py)                  │
│        根据 task_type 路由到对应 Analyzer               │
└─────────────────────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│              UnifiedDiffAnalyzer (新建)                  │
│  - 继承 BaseGraphParser                                 │
│  - 统一图解析逻辑                                        │
│  - 持有 ConstraintBuilder 策略实例                       │
└─────────────────────────────────────────────────────────┘
                           │
        ┌──────────────────┴──────────────────┐
        │                                     │
┌───────▼────────┐                  ┌────────▼───────┐
│ StpConstraint  │                  │MilpConstraint  │
│    Builder     │                  │    Builder     │
│  (重构现有)    │                  │    (新建)      │
└───────┬────────┘                  └────────┬───────┘
        │                                     │
┌───────▼────────┐                  ┌────────▼───────┐
│  STPSolver     │                  │  MilpSolver    │
│  (现有逻辑)    │                  │   (CBC)        │
└────────────────┘                  └────────────────┘
```

### 核心组件

#### 1. ConstraintBuilder 抽象接口

```python
class ConstraintBuilder(ABC):
    """约束构建器抽象接口"""

    @abstractmethod
    def declare_variable(self, var_name: str, width: int) -> None:
        """声明一个变量"""
        pass

    @abstractmethod
    def add_constraint(self, constraint: str) -> None:
        """添加一条约束"""
        pass

    @abstractmethod
    def link_rounds(self, r: int, output_vars: List[str], input_vars: List[str]) -> None:
        """连接相邻轮的变量"""
        pass

    @abstractmethod
    def get_result(self) -> ConstraintResult:
        """获取构建结果"""
        pass

    @abstractmethod
    def get_output_format(self) -> str:
        """返回输出格式: 'cvc' 或 'milp'"""
        pass
```

#### 2. 算子处理器复用 OperatorRegistry

**关键决策**：复用现有的 `OperatorRegistry` 架构，通过 namespace 区分不同后端。

现有架构：
```python
@OperatorRegistry.register("xor", namespace="stp/dif", min_srcs=2)
def handle_stp_diff_xor(backend, dst, srcs, props):
    ...
```

新增 MILP 算子：
```python
@OperatorRegistry.register("xor", namespace="milp/dif", min_srcs=2)
def handle_milp_xor(backend, dst, srcs, props):
    """MILP 版本的 XOR 约束"""
    width = props.get('width', 32)
    for i in range(width):
        dst_bit = f"{dst}_{i}"
        src_bits = [f"{src}_{i}" for src in srcs]

        aux = backend.create_aux_variable()
        backend.problem += (
            backend.variables[dst_bit] ==
            pulp.lpSum(backend.variables[sb] for sb in src_bits) - 2 * aux
        )
```

#### 3. MilpConstraintBuilder

```python
class MilpConstraintBuilder(ConstraintBuilder):
    """MILP 约束构建器"""

    def __init__(self, config: Dict[str, Any]):
        self.problem = pulp.LpProblem("DiffAnalysis", pulp.LpMaximize)
        self.variables: Dict[str, pulp.LpVariable] = {}
        self.sbox_active_vars: List[pulp.LpVariable] = []

    def build_xor(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        handler = OperatorRegistry.get_handler("xor", namespace="milp/dif")
        if handler:
            handler(self, dst_var, src_vars, props)

    def build_sbox(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        handler = OperatorRegistry.get_handler("sbox", namespace="milp/dif")
        if handler:
            handler(self, dst_var, src_vars, props)

    def set_objective_max_probability(self) -> None:
        """最大化差分概率"""
        # 使用负对数概率作为权重
        self.problem += pulp.lpSum(self.weight_vars), "MaxProbability"

    def set_objective_min_active_sbox(self) -> None:
        """最小化活跃 S-box 数量"""
        self.problem += pulp.lpSum(self.sbox_active_vars), "MinActiveSbox"

    def export_lp_file(self, filepath: str) -> None:
        """导出为 .lp 文件"""
        self.problem.writeLP(filepath)
```

#### 4. MilpSolver

```python
class MilpSolver(BaseSolver):
    """MILP 求解器后端 (CBC)"""

    def __init__(self, solver_name: str = "CBC", timeout: int = 300):
        self.solver_name = solver_name.lower()
        self.timeout = timeout

    def solve(self, constraints: ConstraintResult, config: SearchConfig) -> List[Dict]:
        problem = constraints.metadata.get('problem')

        solver = pulp.PULP_CBC_CMD(
            timeLimit=self.timeout,
            fracGap=config.params.get('gap', 0.01)
        )

        status = problem.solve(solver)

        # 提取解并格式化
        return self._format_solution(problem)

    def export_to_file(self, constraints: ConstraintResult, filepath: str):
        """导出为 LP/MPS 文件"""
        problem = constraints.metadata.get('problem')
        if filepath.endswith('.lp'):
            problem.writeLP(filepath)
        elif filepath.endswith('.mps'):
            problem.writeMPS(filepath)
```

---

## 新分析功能实现

### 1. 最优差分路径搜索（概率最大化）

**原理**：
- 差分路径概率 = ∏ p_i（各 S-box 概率乘积）
- 取对数：log P = Σ log(p_i)
- MILP 目标：最大化 Σ log(p_i)

**实现**：
```python
def set_objective_max_probability(self, sbox_ddt: Dict) -> None:
    """最大化差分概率"""
    import math

    for active_var in self.sbox_active_vars:
        for in_diff, out_probs in sbox_ddt.items():
            for out_diff, prob in out_probs.items():
                if prob > 0:
                    weight = -int(math.log2(prob) * 100)
                    w_var = pulp.LpVariable(f"weight_{active_var.name}")
                    self.problem += w_var >= weight * active_var
                    self.weight_vars.append(w_var)

    self.problem += pulp.lpSum(self.weight_vars), "MinNegLogProb"
```

### 2. 最小活跃 S-box 搜索

**实现**：
```python
def set_objective_min_active_sbox(self) -> None:
    """最小化活跃 S-box 数量"""
    self.problem += pulp.lpSum(self.sbox_active_vars), "MinActiveSbox"
```

### 3. 差分概率精确计算

**实现**：
```python
class ProbabilityCalculator:
    def calculate_path_probability(self, solution: Dict, sbox_positions: List) -> float:
        """计算差分路径的精确概率"""
        import math
        log_prob = 0.0

        for sbox in sbox_positions:
            input_diff = self._extract_diff_value(solution, sbox['input_var'])
            output_diff = self._extract_diff_value(solution, sbox['output_var'])

            prob = self.ddt[input_diff][output_diff]
            if prob > 0:
                log_prob += math.log2(prob)

        return 2 ** log_prob
```

### 4. 长轮数路径搜索

**实现**：
```python
def solve_long_rounds(self, constraints: ConstraintResult, config: SearchConfig):
    """长轮数路径搜索优化"""
    solver = pulp.PULP_CBC_CMD(
        timeLimit=config.params.get('timeout', 600),
        fracGap=config.params.get('gap', 0.01),
        msg=True
    )

    problem = constraints.metadata.get('problem')
    status = problem.solve(solver)

    return {
        'status': self._parse_status(status),
        'solution': self._format_solution(problem),
        'statistics': {
            'objective_value': pulp.value(problem.objective),
            'solve_time': solver.solution.get('solve_time'),
            'gap': solver.solution.get('gap'),
        }
    }
```

---

## 数据流

```
用户请求
    │
    ▼
API Layer (解析参数，选择引擎)
    │
    ▼
UnifiedDiffAnalyzer (创建 Builder + Solver)
    │
    ▼
BaseGraphParser.parse()
    │
    ├─► declare_variable()
    ├─► build_xor/build_sbox/... (调用 OperatorRegistry)
    └─► link_rounds()
    │
    ▼
ConstraintResult (声明 + 约束 + 目标)
    │
    ▼
MilpSolver.solve() (调用 CBC)
    │
    ▼
ProbabilityCalculator (计算精确概率)
    │
    ▼
返回结果 (status + solutions + probability)
```

---

## 错误处理

```python
class AnalyzerErrorHandler:
    @staticmethod
    def handle_solve_error(status: SolveStatus, engine: str, context: dict) -> dict:
        error_messages = {
            SolveStatus.UNSAT: {
                'stp': "在指定轮数内不存在差分路径",
                'milp': "不存在满足约束的差分路径"
            },
            SolveStatus.TIMEOUT: {
                'stp': "求解超时，请减少轮数或放宽约束",
                'milp': "求解超时，建议：减少轮数 / 增大 gap 参数"
            },
        }
        # ... 返回友好错误信息
```

---

## 前端兼容设计

### API 接口变更

#### 请求参数扩展

现有的 `/analyze/differential` 接口保持兼容，新增可选参数：

```typescript
// 前端请求类型
interface DifferentialAnalysisRequest {
  // 现有参数（保持不变）
  basicParams: {
    algorithmName: string;
    roundNum: number;
    blockSize: number;
    branchNum: number;
  };
  roundFunction: {
    nodes: Node[];
    edges: Edge[];
  };
  mode: 'auto' | 'fixed';

  // 新增参数（可选，默认使用 STP）
  solverConfig?: {
    engine: 'stp' | 'milp';           // 求解引擎，默认 'stp'

    // MILP 专属参数（仅当 engine='milp' 时有效）
    objective?: 'max_probability' | 'min_active_sbox';  // 优化目标
    timeout?: number;                  // 求解超时（秒），默认 300
    gap?: number;                      // 最优解间隔，默认 0.01
    exportModel?: boolean;             // 是否导出 LP/MPS 模型文件
  };
}
```

#### 响应格式扩展

```typescript
// 前端响应类型
interface DifferentialAnalysisResponse {
  status: 'success' | 'error';
  domain: string;
  task_type: string;

  data: {
    solve_status: 'sat' | 'unsat' | 'timeout' | 'unknown';
    found_paths: DifferentialPath[];
    total_count: number;
    is_exhausted: boolean;

    // 新增字段
    engine: 'stp' | 'milp';            // 实际使用的引擎

    // MILP 专属字段（仅当 engine='milp' 时返回）
    exact_probability?: number;        // 精确概率（如 0.0000234）
    probability_bits?: number;         // 概率比特表示（如 2^-15.6）
    active_sbox_count?: number;        // 活跃 S-box 数量
    statistics?: {
      objective_value: number;
      solve_time: number;              // 求解耗时（秒）
      gap: number;                     // 实际最优解间隔
      node_count?: number;             // 搜索节点数
    };

    // 模型导出信息（如果请求了 exportModel）
    exported_files?: {
      lp?: string;                     // LP 文件路径
      mps?: string;                    // MPS 文件路径
    };
  };

  execution_time: number;
}
```

### 前端 Store 变更

#### useAnalysisStore 扩展

```typescript
// stores/useAnalysisStore.ts
export const useAnalysisStore = defineStore('analysisStore', {
  state: () => ({
    // 现有参数
    autoParams: { ... },
    fixedParams: { ... },
    constraintParams: { ... },

    // 新增：求解器配置
    solverConfig: {
      engine: 'stp' as 'stp' | 'milp',
      objective: 'max_probability' as 'max_probability' | 'min_active_sbox',
      timeout: 300,
      gap: 0.01,
      exportModel: false
    },

    lastResult: null as any | null,
    isAnalyzing: false as boolean,
  }),

  actions: {
    // 新增：切换求解引擎
    setEngine(engine: 'stp' | 'milp') {
      this.solverConfig.engine = engine;
    },

    // 新增：设置优化目标
    setObjective(objective: 'max_probability' | 'min_active_sbox') {
      this.solverConfig.objective = objective;
    },

    // 现有方法保持不变
    async submitTask(mode: 'auto' | 'fixed' | 'constraint') {
      const paramsMap = { ... };
      const payload = {
        ...paramsMap[mode],
        solverConfig: this.solverConfig  // 注入求解器配置
      };
      // ...
    }
  }
});
```

### 前端 UI 变更

#### 1. 分析模式配置页面新增求解器选择

```vue
<!-- views/AnalysisConfig.vue -->
<template>
  <div class="analysis-config">
    <!-- 现有配置项 -->

    <!-- 新增：求解引擎选择 -->
    <div class="solver-section">
      <h3>求解引擎配置</h3>

      <el-radio-group v-model="solverConfig.engine" @change="handleEngineChange">
        <el-radio-button label="stp">
          <el-icon><Cpu /></el-icon>
          STP (SMT Solver)
        </el-radio-button>
        <el-radio-button label="milp">
          <el-icon><TrendCharts /></el-icon>
          MILP (CBC)
        </el-radio-button>
      </el-radio-group>

      <!-- MILP 专属参数 -->
      <transition name="slide-fade">
        <div v-if="solverConfig.engine === 'milp'" class="milp-options">
          <el-form-item label="优化目标">
            <el-select v-model="solverConfig.objective">
              <el-option
                label="最大概率差分路径"
                value="max_probability"
              />
              <el-option
                label="最小活跃 S-box"
                value="min_active_sbox"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="求解超时">
            <el-input-number
              v-model="solverConfig.timeout"
              :min="30"
              :max="3600"
              :step="30"
            /> 秒
          </el-form-item>

          <el-form-item label="最优解间隔">
            <el-slider
              v-model="solverConfig.gap"
              :min="0"
              :max="0.1"
              :step="0.01"
              :format-tooltip="formatGap"
            />
          </el-form-item>

          <el-form-item>
            <el-checkbox v-model="solverConfig.exportModel">
              导出数学模型 (LP/MPS)
            </el-checkbox>
          </el-form-item>
        </div>
      </transition>
    </div>
  </div>
</template>
```

#### 2. 结果展示优化

```vue
<!-- components/AnalysisResult.vue -->
<template>
  <div class="analysis-result">
    <!-- 现有展示内容 -->

    <!-- 新增：MILP 专属结果展示 -->
    <div v-if="result.engine === 'milp'" class="milp-result">
      <div class="probability-display">
        <span class="label">精确概率:</span>
        <span class="value">{{ formatProbability(result.data.exact_probability) }}</span>
        <span class="bits">≈ 2^{{ result.data.probability_bits?.toFixed(2) }}</span>
      </div>

      <div class="stats-grid">
        <div class="stat-item">
          <el-icon><Timer /></el-icon>
          <span>求解耗时: {{ result.data.statistics?.solve_time?.toFixed(2) }}s</span>
        </div>
        <div class="stat-item">
          <el-icon><Grid /></el-icon>
          <span>活跃 S-box: {{ result.data.active_sbox_count }}</span>
        </div>
        <div class="stat-item">
          <el-icon><Aim /></el-icon>
          <span>最优解间隔: {{ ((result.data.statistics?.gap || 0) * 100).toFixed(1) }}%</span>
        </div>
      </div>

      <!-- 导出的模型文件链接 -->
      <div v-if="result.data.exported_files" class="exported-files">
        <h4>数学模型文件</h4>
        <el-link
          v-if="result.data.exported_files.lp"
          :href="result.data.exported_files.lp"
          target="_blank"
        >
          <el-icon><Document /></el-icon> 下载 LP 文件
        </el-link>
      </div>
    </div>
  </div>
</template>

<script setup>
const formatProbability = (prob: number) => {
  if (prob >= 0.01) {
    return `${(prob * 100).toFixed(2)}%`;
  } else {
    return `${prob.toExponential(2)}`;
  }
};

const formatGap = (val: number) => `${(val * 100).toFixed(0)}%`;
</script>
```

#### 3. API 服务层变更

```typescript
// api/analyze/diff.ts
export const useDiffAnalysisService = () => {
  const { exportGraph } = useExportGraph();
  const analysisStore = useAnalysisStore();

  const startDifferentialAnalysis = async (mode: 'auto' | 'fixed') => {
    const loading = ElLoading.service({
      text: analysisStore.solverConfig.engine === 'milp'
        ? '正在构建 MILP 模型并优化求解...'
        : '正在构建数学模型并搜索路径...'
    });

    try {
      const graphData = exportGraph();

      // 注入求解器配置
      const payload = {
        ...graphData,
        mode: mode,
        solverConfig: analysisStore.solverConfig  // 新增
      };

      const { data } = await apiClient.post('/analyze/differential', payload);

      // 根据引擎类型显示不同的通知
      if (data.data.engine === 'milp') {
        ElNotification({
          title: 'MILP 分析完成',
          message: `找到 ${data.data.found_paths.length} 条路径，概率 ≈ 2^${data.data.probability_bits?.toFixed(2)}`,
          type: 'success'
        });
      } else {
        ElNotification({
          title: '分析完成',
          message: `找到 ${data.data.found_paths.length} 条差分路径`,
          type: 'success'
        });
      }

      return data.data;
    } catch (error) {
      // 错误处理保持不变
    } finally {
      loading.close();
    }
  };

  return { startDifferentialAnalysis };
};
```

### 兼容性保证

1. **向后兼容**：
   - 不传 `solverConfig` 时，默认使用 STP 引擎
   - 现有前端代码无需修改即可继续工作

2. **渐进式增强**：
   - 前端可以逐步添加 MILP 功能
   - 先支持基本切换，再添加高级参数配置

3. **错误提示优化**：
   - 根据引擎类型提供不同的错误建议
   - MILP 超时时提示调整 gap 参数或减少轮数

---

## 文件结构

```
backend/app/services/
├── operators/                      # 现有架构，不变
│   ├── operator_registry.py
│   ├── stp/
│   │   ├── stp_diff/
│   │   └── stp_linear/
│   └── milp/                       # 新增
│       ├── __init__.py
│       └── dif_ops.py
│
├── constraint_builders/            # 新增
│   ├── __init__.py
│   ├── base.py
│   ├── stp_builder.py
│   └── milp_builder.py
│
├── solvers/
│   ├── stp_solver.py               # 现有
│   └── milp_solver.py              # 新增
│
├── analyzers/
│   ├── unified_diff_analyzer.py    # 新增
│   └── stp_diff_analyzer.py        # 现有
│
├── probability_calculator.py       # 新增
└── exporters/
    └── model_exporter.py           # 新增
```

### 前端文件结构

```
frontend/src/
├── stores/
│   └── useAnalysisStore.ts         # 修改：添加 solverConfig
│
├── api/analyze/
│   └── diff.ts                      # 修改：注入求解器配置
│
├── views/
│   └── AnalysisConfig.vue           # 修改：新增求解器选择 UI
│
└── components/
    └── AnalysisResult.vue           # 修改：MILP 结果展示优化
```

---

## 实施计划

### 后端实施

| 阶段 | 任务 | 时间 | 说明 |
|------|------|------|------|
| 1 | 创建 `ConstraintBuilder` 抽象接口 | 0.5 天 | 定义统一接口 |
| 2 | 重构 `StpDiffAnalyzer` 为 `StpConstraintBuilder` | 1 天 | 实现接口，抽取约束生成逻辑 |
| 3 | 实现 `MilpConstraintBuilder` + MILP 算子 | 2 天 | 核心实现 |
| 4 | 实现 `MilpSolver` (CBC) | 1 天 | 求解器后端 |
| 5 | 实现 `UnifiedDiffAnalyzer` + API 路由 | 1 天 | 统一入口 |
| 6 | 实现概率计算、导出功能 | 1 天 | 辅助功能 |
| 7 | 测试与优化 | 1 天 | 单元测试、集成测试 |

**后端总计：约 6.5 天**

### 前端实施

| 阶段 | 任务 | 时间 | 说明 |
|------|------|------|------|
| 1 | 扩展 `useAnalysisStore` | 0.5 天 | 添加 solverConfig 状态 |
| 2 | 更新 API 服务层 | 0.5 天 | 注入求解器配置到请求 |
| 3 | 实现求解器选择 UI | 1 天 | 引擎切换 + MILP 参数配置 |
| 4 | 实现结果展示优化 | 0.5 天 | 显示概率、统计信息 |
| 5 | 前端测试 | 0.5 天 | 组件测试、E2E 测试 |

**前端总计：约 3 天**

**整体总计：约 9.5 天**

---

## 测试策略

### 单元测试

- `MilpConstraintBuilder` 变量声明、约束构建
- `MilpSolver` 求解状态解析、解格式化
- `ProbabilityCalculator` 概率计算

### 集成测试

- 简单 XOR 路径搜索
- S-box 路径搜索
- 多轮路径搜索

### 性能测试

- 不同轮数的求解时间
- 大规模问题的可扩展性

---

## 依赖

```
# requirements.txt 新增
pulp>=2.7.0
```

CBC 求解器需要单独安装：
```bash
# Ubuntu/Debian
sudo apt-get install coinor-cbc

# macOS
brew install cbc
```