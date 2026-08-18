# 安全性分析功能整合设计文档

**项目名称**: AnaPlatform 安全性分析功能整合  
**设计日期**: 2026-08-08  
**设计者**: Claude  
**状态**: 待批准  

---

## 1. 项目背景

### 1.1 现状分析

**AnaPlatform (CryptoPlatform) 现有功能**:
- 差分分析（自动搜索、固定路径验证、约束挖掘）
- 线性分析（自动搜索、固定路径验证、约束挖掘）
- 可视化图编辑器描述算法结构
- 基于节点的算子系统

**安全性分析平台源码功能**:
- 差分分析
- 线性分析
- 不可能差分分析
- 零相关线性分析
- 积分分析
- 基于 Python 代码描述轮函数

### 1.2 整合目标

将安全性分析平台的以下功能迁移到 AnaPlatform:
1. 不可能差分分析
2. 零相关线性分析
3. 积分分析

**整合策略**: 选择性迁移，保持 AnaPlatform 的可视化编辑风格，不迁移代码描述功能。

---

## 2. 整体架构设计

### 2.1 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                     AnaPlatform 整合后架构                    │
├─────────────────────────────────────────────────────────────┤
│  前端 (Vue3 + Element Plus)                                  │
│  ├── AutoModePanel (差分/线性自动搜索)                       │
│  ├── FixedModePanel (固定路径验证) ← 扩展                    │
│  │   ├── 差分路径验证                                        │
│  │   ├── 线性路径验证                                        │
│  │   ├── 不可能差分验证 ⭐ 新增                               │
│  │   └── 零相关线性验证 ⭐ 新增                               │
│  ├── ConstraintModePanel (约束挖掘)                          │
│  └── IntegralModePanel (积分分析) ⭐ 新增                     │
├─────────────────────────────────────────────────────────────┤
│  后端 (FastAPI + Python)                                     │
│  ├── /api/v1/diff (差分分析路由)                             │
│  ├── /api/v1/linear (线性分析路由)                           │
│  ├── /api/v1/fixed (固定路径验证) ← 扩展                     │
│  │   ├── POST /fixed/diff                                   │
│  │   ├── POST /fixed/linear                                 │
│  │   ├── POST /fixed/impossible ⭐ 新增                      │
│  │   └── POST /fixed/zero-correlation ⭐ 新增                │
│  └── /api/v1/integral (积分分析路由) ⭐ 新增                  │
│      └── POST /integral/analyze                              │
├─────────────────────────────────────────────────────────────┤
│  分析器层 (services)                                         │
│  ├── analyzers/                                              │
│  │   ├── stp_diff_analyzer.py (已有)                        │
│  │   ├── stp_linear_analyzer.py (已有)                      │
│  │   ├── stp_impossible_analyzer.py ⭐ 新增                  │
│  │   ├── stp_zero_correlation_analyzer.py ⭐ 新增            │
│  │   └── stp_integral_analyzer.py ⭐ 新增                    │
│  └── operators/                                              │
│      ├── stp/stp_diff/ (已有)                               │
│      ├── stp/stp_linear/ (已有)                             │
│      └── stp/stp_integral/ ⭐ 新增                           │
│          ├── separate.py (比特分离)                          │
│          ├── combine.py (比特合并)                           │
│          └── sbox_layer.py (S盒积分传播)                     │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 阶段划分

**第一阶段（Phase 1）：Fixed 模式扩展**
- 目标：整合不可能差分和零相关线性分析
- 开发周期：2-3 周
- 交付物：可验证不可能差分和零相关

**第二阶段（Phase 2）：Integral 模式新增**
- 目标：新增完整的积分分析功能
- 开发周期：3-4 周
- 交付物：完整的积分分析模块

---

## 3. Phase 1: 不可能差分和零相关分析

### 3.1 分析器设计

#### 类继承关系

```python
# backend/app/services/analyzers/stp_impossible_analyzer.py (新增)
class StpImpossibleAnalyzer(BaseAnalyzer):
    """
    不可能差分分析器
    
    核心逻辑：
    1. 固定输入差分 ΔX 和输出差分 ΔY
    2. 生成约束：如果存在路径，则 SAT（STP 返回 Invalid）
    3. 如果 UNSAT（STP 返回 Valid），则证明该差分组合不可能存在
    
    与安全性分析平台的差异：
    - 原平台：遍历所有单比特差分组合
    - AnaPlatform：用户指定具体的差分组合
    """
    
    def __init__(self, payload: Dict[str, Any], config: Dict = None):
        super().__init__(payload, config)
        self.input_diff = payload.get('inputDiff')
        self.output_diff = payload.get('outputDiff')
    
    def _apply_impossible_constraints(self):
        """应用不可能差分的特殊约束"""
        # 固定输入差分：ASSERT(input_r1 = input_diff)
        # 固定输出差分：ASSERT(output_rN = output_diff)
        pass

# backend/app/services/analyzers/stp_zero_correlation_analyzer.py (新增)
class StpZeroCorrelationAnalyzer(BaseAnalyzer):
    """
    零相关线性分析器
    
    核心逻辑：
    1. 固定输入掩码 ΓX 和输出掩码 ΓY
    2. 生成约束：计算相关度 Bias
    3. 如果 Bias = 0，则该掩码组合为零相关
    """
```

#### 求解结果解释

| STP Output | 分析结果 | 含义 |
|------------|---------|------|
| "Invalid.\n" | SAT (存在该路径) | 不可能差分验证失败 |
| "Valid.\n" | UNSAT (不存在路径) | 不可能差分验证成功 |

### 3.2 输入方式改进

**支持两种输入模式**:

1. **按分支输入**（推荐）:
   - 根据分支数，分别输入每个分支的差分/掩码值
   - 例如：分支数=4，每个分支32位
   - 输入：branch1=0x00000001, branch2=0x00000000, ...

2. **整轮 State 输入**（高级）:
   - 直接输入完整的轮状态（支持十六进制或二进制）
   - 例如：完整状态128位：0x00000000000000000000000000000001

**转换逻辑**:

```python
def convert_branches_to_state(branches: List[str], block_size: int, branch_num: int) -> str:
    """将分支输入转换为完整 State"""
    bits_per_branch = block_size // branch_num
    hex_chars_per_branch = bits_per_branch // 4
    
    state_parts = []
    for branch in branches:
        padded = branch.ljust(hex_chars_per_branch, '0')
        state_parts.append(padded)
    
    return ''.join(state_parts)
```

### 3.3 API 接口设计

```python
# backend/app/api/fixed_router.py (新增)

@router.post("/fixed/impossible", response_model=UniversalAnalysisResponse)
async def verify_impossible(payload: dict = Body(...)):
    """
    不可能差分验证端点
    
    Request Body:
    {
        "basicParams": {
            "algorithmName": "LEA",
            "roundNum": 6,
            "blockSize": 64,
            "branchNum": 4
        },
        "roundFunction": {
            "nodes": [...],
            "edges": [...]
        },
        "inputMode": "branch",
        "inputBranches": ["00000001", "00000000", "00000000", "00000000"],
        "outputBranches": ["80000000", "00000000", "00000000", "00000000"]
    }
    
    Response:
    {
        "status": "success",
        "domain": "differential",
        "task_type": "diff_impossible",
        "data": {
            "verification_result": "VALID",
            "input_diff": "0x00000001",
            "output_diff": "0x8000",
            "rounds": 6,
            "message": "验证成功：该差分组合在 6 轮内不存在有效传播路径"
        }
    }
    """

@router.post("/fixed/zero-correlation", response_model=UniversalAnalysisResponse)
async def verify_zero_correlation(payload: dict = Body(...)):
    """零相关线性验证端点"""
```

### 3.4 前端组件设计

**FixedModePanel 扩展**:

- 新增分析类型选项：
  - 差分路径验证
  - 线性路径验证
  - **不可能差分** ⭐
  - **零相关线性** ⭐

- 新增输入模式选择：
  - ○ 按分支输入（推荐）
  - ○ 整轮 State 输入（高级）

- 动态渲染输入框：
  - 按分支输入：显示 branchNum 个输入框
  - 整轮 State 输入：显示单个大输入框（支持 hex/binary）

---

## 4. Phase 2: 积分分析

### 4.1 核心概念差异

| 维度 | 差分/线性分析 | 积分分析 |
|------|--------------|---------|
| **追踪对象** | 单个差分/掩码值 | 比特集合的状态 |
| **变量类型** | BITVECTOR | 枚举类型 {CONSTANT, ACTIVE, UNKNOWN} |
| **约束逻辑** | 差分传播概率 | 集合属性传播 |
| **典型算子** | XOR, S-box, 模加 | Separate, Combine, S-box Layer |

### 4.2 积分分析器设计

```python
# backend/app/services/analyzers/stp_integral_analyzer.py (新增)
class StpIntegralAnalyzer(BaseAnalyzer):
    """
    积分分析器
    
    核心概念：
    - CONSTANT (C): 该比特在所有明文中取值相同
    - ACTIVE (A): 该比特遍历所有可能值
    - UNKNOWN (U): 该比特状态未知
    """
    
    def __init__(self, payload: Dict[str, Any], config: Dict = None):
        super().__init__(payload, config)
        self.active_positions = payload.get('integralConfig', {}).get('activePositions', [])
        self.constant_positions = payload.get('integralConfig', {}).get('constantPositions', [])
```

### 4.3 积分算子系统

```python
# backend/app/services/operators/stp/stp_integral/separate.py (新增)
@OperatorRegistry.register('separate', namespace='stp/integral',
                          description='将一个字拆分成多个比特',
                          required_props=['positions'],
                          min_srcs=1)
def separate_handler(backend, dst: str, srcs: List[str], props: Dict):
    """比特分离算子"""
    pass

# backend/app/services/operators/stp/stp_integral/combine.py (新增)
@OperatorRegistry.register('combine', namespace='stp/integral',
                          description='将多个比特合并为一个字',
                          min_srcs=8)
def combine_handler(backend, dst: str, srcs: List[str], props: Dict):
    """比特合并算子"""
    pass

# backend/app/services/operators/stp/stp_integral/sbox_layer.py (新增)
@OperatorRegistry.register('sbox_layer', namespace='stp/integral',
                          description='S盒层的积分传播规则',
                          min_srcs=1)
def sbox_layer_handler(backend, dst: str, srcs: List[str], props: Dict):
    """S盒积分传播规则"""
    pass
```

### 4.4 IntegralModePanel 设计

**新增独立模式**:
- 配置积分区分器（选择激活比特集合）
- 选择积分传播轮数
- 输出积分特征

---

## 5. 数据流设计

### 5.1 Phase 1 数据流

```
用户操作                     前端组件                    后端处理
   │                           │                           │
   ├─ 选择"不可能差分" ────────>│                           │
   ├─ 输入差分值 ─────────────>│                           │
   ├─ 点击"验证不可能性" ─────>│                           │
   │                           ├─ 构建 Payload ──────────>│
   │                           │                  ┌────────┴────────┐
   │                           │                  │ StpImpossibleAnalyzer │
   │                           │                  │ 1. 解析图结构     │
   │                           │                  │ 2. 生成约束       │
   │                           │                  │ 3. 调用 STP       │
   │                           │                  └────────┬────────┘
   │                           ├<──── 返回结果 ───────────┤
   ├<── 显示验证结果 ──────────┤                           │
```

### 5.2 Phase 2 数据流

```
用户操作                     前端组件                    后端处理
   │                           │                           │
   ├─ 进入 IntegralModePanel ─>│                           │
   ├─ 配置积分状态 ───────────>│                           │
   ├─ 点击"启动积分分析" ─────>│                           │
   │                           ├─ 构建 Payload ──────────>│
   │                           │                  ┌────────┴────────┐
   │                           │                  │ StpIntegralAnalyzer │
   │                           │                  │ 1. 声明积分变量   │
   │                           │                  │ 2. 应用积分算子   │
   │                           │                  │ 3. 检查 BALANCED  │
   │                           │                  └────────┬────────┘
   │                           ├<──── 返回结果 ───────────┤
   ├<── 显示积分轨迹 ──────────┤                           │
```

---

## 6. 错误处理设计

### 6.1 错误分类

```python
class IntegralAnalysisError(Exception):
    """积分分析专用异常"""
    pass

class ImpossibleDiffValidationError(Exception):
    """不可能差分验证专用异常"""
    pass
```

### 6.2 错误处理策略

```python
@router.post("/fixed/impossible")
async def verify_impossible(payload: dict = Body(...)):
    # 1. 参数校验
    try:
        validate_payload(payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    
    # 2. 业务逻辑执行
    try:
        analyzer = StpImpossibleAnalyzer(payload)
        result = analyzer.parse()
        # ... 求解逻辑
    except ImpossibleDiffValidationError as e:
        raise HTTPException(status_code=422, detail=f"验证过程失败: {str(e)}")
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=f"求解器错误: {str(e)}")
```

---

## 7. 测试策略

### 7.1 测试金字塔

```
                    ┌─────────────┐
                    │   E2E 测试   │
                    └───────┬─────┘
                            │
                ┌───────────┴───────────┐
                │    集成测试            │
                │  (API + 分析器)        │
                └───────────┬───────────┘
                            │
        ┌───────────────────┴───────────────────┐
        │           单元测试                      │
        │  (算子、工具函数、数据转换)             │
        └───────────────────────────────────────┘
```

### 7.2 测试覆盖率目标

| 模块 | 单元测试覆盖率 | 集成测试覆盖率 |
|------|---------------|---------------|
| 分析器 | ≥ 80% | ≥ 70% |
| 算子 | ≥ 90% | ≥ 60% |
| API 路由 | ≥ 70% | ≥ 80% |
| 工具函数 | ≥ 95% | ≥ 50% |

### 7.3 测试用例示例

**单元测试**:

```python
def test_convert_branches_to_state():
    """测试分支转换逻辑"""
    from api.fixed_router import convert_branches_to_state
    
    branches = ['00000001', '00000000', '00000000', '00000000']
    state = convert_branches_to_state(branches, 128, 4)
    
    assert state == '00000001000000000000000000000000'
```

**集成测试**:

```python
def test_verify_impossible_success():
    """测试不可能差分验证成功场景"""
    payload = {
        'basicParams': {
            'algorithmName': 'SPECK',
            'roundNum': 6,
            'blockSize': 32,
            'branchNum': 2
        },
        'roundFunction': get_sample_round_function('speck'),
        'inputMode': 'branch',
        'inputBranches': ['0001', '0000'],
        'outputBranches': ['8000', '0000']
    }
    
    response = client.post('/api/v1/fixed/impossible', json=payload)
    
    assert response.status_code == 200
    assert response.json()['data']['verification_result'] in ['VALID', 'INVALID']
```

---

## 8. 部署与风险控制

### 8.1 部署时间线

```
Week 1-2: Phase 1 后端开发
Week 2-3: Phase 1 前端开发 + 测试
Week 3:   Phase 1 部署上线
---
Week 4-5: Phase 2 后端开发（算子 + 分析器）
Week 5-6: Phase 2 前端开发 + 测试
Week 6-7: Phase 2 部署上线
```

### 8.2 风险评估

| 风险项 | 影响等级 | 缓解措施 |
|--------|---------|---------|
| STP 求解器性能瓶颈 | 中 | 1. 添加求解超时限制<br>2. 提供求解进度反馈<br>3. 支持 MILP 求解器作为备选 |
| 积分算子实现复杂度高 | 高 | 1. 充分的原型验证<br>2. 参考 MILP-based 工具实现<br>3. 渐进式开发 |
| 输入格式解析错误 | 中 | 1. 严格的输入验证<br>2. 友好的错误提示<br>3. 单元测试覆盖边界情况 |

### 8.3 回滚计划

```bash
# Phase 1 回滚步骤
1. 检测到严重 Bug
2. Git revert 到上一个稳定版本
3. 重新部署旧版本
4. 通知用户功能暂时下线
5. 修复 Bug 后重新部署
```

---

## 9. 未来扩展性

### 9.1 扩展点预留

```python
class AnalysisDomain(str, Enum):
    DIFFERENTIAL = "differential"
    LINEAR = "linear"
    ALGEBRAIC = "algebraic"
    INTEGRAL = "integral"
    SIDE_CHANNEL = "side_channel"
    BOOMERANG = "boomerang"  # 未来：回旋镖分析
    RELATED_KEY = "related_key"  # 未来：相关密钥分析

class AnalyzerPluginInterface(ABC):
    """分析器插件接口（未来支持第三方分析器）"""
    
    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """返回分析器元数据"""
        pass
    
    @abstractmethod
    def analyze(self, payload: Dict) -> Dict:
        """执行分析"""
        pass
```

---

## 10. 交付物清单

### 10.1 Phase 1 交付物

- ✅ 不可能差分分析功能
- ✅ 零相关线性分析功能
- ✅ 双模式输入组件（按分支输入 + 整轮 State 输入）
- ✅ 完整测试套件（单元测试 + 集成测试 + E2E 测试）
- ✅ API 文档和用户手册

### 10.2 Phase 2 交付物

- ✅ 积分分析完整模块
- ✅ 积分算子系统（Separate, Combine, S-box Layer）
- ✅ 积分状态可视化
- ✅ 测试和文档

---

## 11. 附录

### 11.1 Schema 扩展

```python
# backend/app/schemas/analysis_schema.py

class AnalysisTaskType(str, Enum):
    # 差分领域
    DIFF_AUTO_SEARCH = "diff_auto_search"
    DIFF_FIXED_PATH = "diff_fixed_path"
    DIFF_IMPOSSIBLE = "diff_impossible"  # 已有
    
    # 线性领域
    LINEAR_AUTO_SEARCH = "linear_auto_search"
    LINEAR_ZERO_CORRELATION = "linear_zero_correlation"  # 新增
    
    # 积分领域
    INTEGRAL_ANALYZE = "integral_analyze"  # 新增

class IntegralConfig(BaseModel):
    active_positions: List[int] = Field(..., description="ACTIVE 状态的比特位置")
    constant_positions: List[int] = Field(..., description="CONSTANT 状态的比特位置")
    propagation_rounds: int = Field(..., description="传播轮数")
```

### 11.2 配置管理

```python
# backend/app/config/analysis_config.py

class AnalysisConfig(BaseSettings):
    # STP 求解器配置
    STP_TIMEOUT: int = 300  # 秒
    STP_MAX_MEMORY: int = 4096  # MB
    
    # 不可能差分/零相关配置
    IMPOSSIBLE_MAX_ROUNDS: int = 10
    ZERO_CORRELATION_MAX_ROUNDS: int = 10
    
    # 积分分析配置
    INTEGRAL_MAX_ROUNDS: int = 10
    INTEGRAL_MAX_ACTIVE_BYTES: int = 16
```

---

**文档版本**: v1.0  
**最后更新**: 2026-08-08  
**下一步**: 调用 writing-plans 技能创建详细实现计划