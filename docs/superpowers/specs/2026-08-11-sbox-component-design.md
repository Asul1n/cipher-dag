# S 盒组件设计文档

**日期**: 2026-08-11  
**状态**: 设计阶段  
**作者**: Claude  
**版本**: 1.0

---

## 1. 概述

### 1.1 背景

CryptoPlatform 是一个密码学分析平台，支持差分分析和线性分析，使用 STP 和 MILP 求解器。目前系统支持 xor、rotate、modadd 等算子，但缺少对 S 盒（Substitution box）的支持。

### 1.2 目标

设计并实现一个完整的 S 盒组件系统，包括：

1. **配置功能**：支持预设标准 S 盒和自定义置换表输入
2. **分析功能**：计算非线性度、差分均匀度、DDT、LAT 等密码学性质
3. **可视化功能**：热力图展示 DDT/LAT，交互式探索
4. **集成功能**：深度集成到现有分析模式和图解析系统

### 1.3 范围

- **支持位宽**：灵活 1-16 bit
- **S 盒类型**：预设标准 S 盒 + 自定义置换表
- **分析模式**：FixedMode、AutoMode、ConstraintMode
- **求解器**：STP 和 MILP

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────┐
│                      前端（Vue 3）                        │
├─────────────────────────────────────────────────────────┤
│  NodeLibrary         │  FlowCanvas      │ PropertyPanel │
│  ┌────────────┐      │  ┌────────────┐  │ ┌──────────┐  │
│  │  S-box节点  │──────▶ │  放置节点    │  │ │ S-box配置│  │
│  └────────────┘      │  └────────────┘  │ │ - 类型选择│  │
│                      │                  │ │ - 参数输入│  │
│                      │                  │ │ - 预览验证│  │
│                      │                  │ └──────────┘  │
└──────────────────────┴──────────────────┴───────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────┐
│                    后端（FastAPI）                        │
├─────────────────────────────────────────────────────────┤
│  API 路由          │   GraphParser    │   STP Solver   │
│  ┌──────────────┐  │  ┌────────────┐  │ ┌────────────┐ │
│  │/analyze/...  │──┼─▶│ 解析S-box   │──┼▶│ 生成约束   │ │
│  └──────────────┘  │  │ 节点        │  │ └────────────┘ │
│                    │  └────────────┘  │                 │
│                    │                  │   MILP Solver   │
│                    │                  │ ┌────────────┐  │
│                    │                  │ │ MILP模型   │  │
│                    │                  │ └────────────┘  │
└────────────────────┴──────────────────┴─────────────────┘
```

### 2.2 设计原则

1. **渐进式实现**：先实现核心功能，逐步扩展
2. **模块化设计**：前端组件、后端分析器、可视化模块独立
3. **复用现有架构**：遵循项目现有的设计模式和编码风格
4. **性能优化**：使用缓存、流式处理等技术处理大位宽 S 盒

---

## 3. 组件详细设计

### 3.1 前端组件

#### 3.1.1 节点注册（nodeRegistry.ts）

```typescript
{
  type: 'sbox',
  shape: 'cipher-sbox',
  label: 'S盒模块',
  category: 'nonlinear',
  icon: '/icons/sbox.svg',
  vueRender: "SBoxNode",
  ports: {
    inputs: ['in'],
    outputs: ['out']
  },
  defaultData: {
    name: 'sbox_1',
    bitwidth: 8,
    sboxType: 'preset',
    presetName: 'aes',
    customTable: [],
    validationStatus: null
  }
}
```

#### 3.1.2 S 盒节点渲染组件（SBoxNode.vue）

**功能**：
- 显示 S 盒图标和基本信息
- 高亮显示节点状态（有效/无效）
- 显示配置摘要（如 "AES S-box (8-bit)"）

**状态样式**：
- 有效：绿色边框
- 无效：红色边框 + 错误提示
- 未配置：灰色虚线边框

#### 3.1.3 S 盒属性面板（SBoxPropertyEditor.vue）

**布局**：

```
┌─────────────────────────────┐
│  S盒配置                     │
├─────────────────────────────┤
│  ○ 预设S盒  ○ 自定义         │
├─────────────────────────────┤
│  预设模式时：                │
│  ┌─────────────────────┐    │
│  │ S盒类型选择          │    │
│  │ [AES ▼]              │    │
│  │ - AES (8-bit)        │    │
│  │ - DES (6×4-bit)      │    │
│  │ - PRESENT (4-bit)    │    │
│  └─────────────────────┘    │
│                              │
│  自定义模式时：              │
│  ┌─────────────────────┐    │
│  │ 位宽: [8]            │    │
│  │ 置换表输入:          │    │
│  │ [0,1,2,...,255]      │    │
│  │ [CSV/数组格式]        │    │
│  │ [验证按钮]            │    │
│  └─────────────────────┘    │
├─────────────────────────────┤
│  配置摘要                    │
│  ✓ AES S-box (8-bit)        │
│  ✓ 非线性度: 112            │
│  ✓ 差分均匀度: 4            │
└─────────────────────────────┘
```

**交互逻辑**：
1. 用户切换"预设/自定义"模式
2. 预设模式：从下拉列表选择标准 S 盒
3. 自定义模式：输入位宽和置换表
4. 点击"验证"按钮检查有效性
5. 验证通过后显示配置摘要
6. 选择节点时显示密码学分析结果

### 3.2 后端组件

#### 3.2.1 数据模型（schemas/sbox_schema.py）

```python
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Literal

class SBoxConfig(BaseModel):
    """S盒配置"""
    sbox_type: Literal['preset', 'custom'] = 'preset'
    bitwidth: int = Field(ge=1, le=16, description="S盒位宽")
    
    # 预设模式
    preset_name: Optional[str] = None
    
    # 自定义模式
    custom_table: Optional[List[int]] = None
    
    # 派生属性
    table_size: int = Field(init=False)
    
    def __post_init__(self):
        if self.sbox_type == 'preset':
            self._load_preset()
        self.table_size = 2 ** self.bitwidth
    
    @field_validator('custom_table')
    def validate_custom_table(cls, v, info):
        if v is None:
            return v
        
        bitwidth = info.data.get('bitwidth', 8)
        expected_size = 2 ** bitwidth
        
        if len(v) != expected_size:
            raise ValueError(f"置换表长度应为 {expected_size}，实际为 {len(v)}")
        if not all(0 <= x < expected_size for x in v):
            raise ValueError(f"置换表值应在 [0, {expected_size-1}] 范围内")
        if len(set(v)) != expected_size:
            raise ValueError("置换表必须是一个置换（所有值唯一）")
        
        return v
    
    def get_table(self) -> List[int]:
        """获取置换表"""
        return self.custom_table or []
```

#### 3.2.2 S 盒分析器（services/analyzers/sbox_analyzer.py）

```python
import numpy as np
from typing import Dict, Tuple, List

class SBoxAnalyzer:
    """S盒密码学性质分析"""
    
    def __init__(self, sbox_table: List[int]):
        self.table = np.array(sbox_table, dtype=np.uint16)
        self.n = len(sbox_table)
        self.m = int(np.log2(self.n))
        self._ddt = None
        self._lat = None
    
    def nonlinearity(self) -> int:
        """计算非线性度"""
        # Walsh-Hadamard 变换实现
        pass
    
    def differential_uniformity(self) -> int:
        """计算差分均匀度"""
        ddt = self.get_ddt()
        return int(np.max(ddt[1:, 1:]))
    
    def get_ddt(self) -> np.ndarray:
        """生成差分分布表"""
        if self._ddt is not None:
            return self._ddt
        
        self._ddt = np.zeros((self.n, self.n), dtype=np.uint16)
        for x in range(self.n):
            for dx in range(self.n):
                dy = self.table[x] ^ self.table[x ^ dx]
                self._ddt[dx, dy] += 1
        
        return self._ddt
    
    def get_lat(self) -> np.ndarray:
        """生成线性逼近表"""
        if self._lat is not None:
            return self._lat
        
        self._lat = np.zeros((self.n, self.n), dtype=np.int16)
        for a in range(self.n):
            for b in range(self.n):
                count = 0
                for x in range(self.n):
                    if bin(a & x).count('1') % 2 == bin(b & self.table[x]).count('1') % 2:
                        count += 1
                self._lat[a, b] = count - self.n // 2
        
        return self._lat
    
    def analyze(self) -> Dict:
        """完整分析"""
        return {
            'nonlinearity': self.nonlinearity(),
            'differential_uniformity': self.differential_uniformity(),
            'ddt': self.get_ddt().tolist(),
            'lat': self.get_lat().tolist()
        }
```

#### 3.2.3 图解析器扩展（analyzers/stp_diff_analyzer.py）

```python
class STPDiffAnalyzer(BaseGraphParser):
    def __init__(self, payload):
        super().__init__(payload)
        self.sbox_configs: Dict[str, SBoxConfig] = {}
    
    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        if node_type == 'sbox':
            self._handle_sbox_node(node_id, inputs, props)
        # ... 其他节点类型 ...
    
    def _handle_sbox_node(self, node_id: str, inputs: List[str], props: Dict):
        """处理S盒节点"""
        sbox_config_data = props.get('sboxConfig', {})
        sbox_config = SBoxConfig(**sbox_config_data)
        self.sbox_configs[node_id] = sbox_config
        
        # 调用现有操作符生成约束
        if len(inputs) >= 1:
            in_var = inputs[0]
            out_var = self._get_or_create_output_var(node_id)
            
            handler = OperatorRegistry.get_handler("sbox", namespace="stp/dif")
            if handler:
                handler(
                    self.backend, 
                    out_var, 
                    [in_var, out_var],
                    {
                        'S_Constraint': self._get_s_constraint(node_id),
                        'sbox_table': sbox_config.get_table()
                    }
                )
```

### 3.3 可视化组件（Phase 3）

#### 3.3.1 DDT 热力图（DDTHeatmap.vue）

使用 ECharts 渲染热力图，支持：
- 缩放和平移
- 点击查看详情
- 阈值过滤
- 颜色映射（低概率 → 高概率）

#### 3.3.2 LAT 热力图（LATHeatmap.vue）

类似 DDT，但使用双向颜色映射（负偏差 → 正偏差）。

---

## 4. 数据流与集成

### 4.1 用户操作流程

```
用户操作流程：
┌────────────────────────────────────────────────────────┐
│  1. 从节点库拖拽 S-box 节点到画布                        │
│     └─▶ nodeRegistry 提供 S-box 节点定义                │
└────────────────────┬───────────────────────────────────┘
                     │
                     ▼
┌────────────────────────────────────────────────────────┐
│  2. 点击 S-box 节点，PropertyPanel 显示配置面板         │
│     └─▶ PropertyPanel 加载 SBoxPropertyEditor          │
└────────────────────┬───────────────────────────────────┘
                     │
                     ▼
┌────────────────────────────────────────────────────────┐
│  3. 配置 S-box（选择预设或输入自定义表）                │
│     └─▶ 验证配置，更新节点状态                          │
└────────────────────┬───────────────────────────────────┘
                     │
                     ▼
┌────────────────────────────────────────────────────────┐
│  4. 选择节点时，显示密码学分析结果                       │
│     └─▶ 后端计算非线性度、DDT、LAT 等                   │
│     └─▶ 前端可视化展示结果                              │
└────────────────────┬───────────────────────────────────┘
                     │
                     ▼
┌────────────────────────────────────────────────────────┐
│  5. 启动分析（FixedMode/AutoMode/ConstraintMode）       │
│     └─▶ 图数据发送到后端                                │
│     └─▶ GraphParser 解析 S-box 节点                    │
│     └─▶ Solver 生成约束并求解                          │
└────────────────────────────────────────────────────────┘
```

### 4.2 与现有分析模式集成

#### 4.2.1 FixedMode 集成

- S-box 节点作为图的一部分
- 固定路径验证时，S-box 约束自动参与求解
- 无需额外配置，完全透明

#### 4.2.2 AutoMode 集成

- 自动搜索时，遍历所有可能的 S-box 输入/输出
- 根据 DDT/LAT 表计算传播概率/偏差
- 支持 STP 和 MILP 两种求解器

#### 4.2.3 ConstraintMode 集成

- 支持对特定 S-box 节点添加约束
- 例如：指定某个 S-box 的输入差分

### 4.3 API 接口设计

```python
# backend/app/api/sbox_router.py

from fastapi import APIRouter, HTTPException
from app.schemas.sbox_schema import SBoxAnalyzeRequest, SBoxAnalyzeResponse

router = APIRouter(prefix="/sbox", tags=["S-box"])

@router.post("/analyze", response_model=SBoxAnalyzeResponse)
async def analyze_sbox(request: SBoxAnalyzeRequest):
    """分析S盒密码学性质"""
    try:
        analyzer = SBoxAnalyzer(request.table)
        result = analyzer.analyze()
        return SBoxAnalyzeResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/presets")
async def get_presets():
    """获取预设S盒列表"""
    return {
        "presets": [
            {"name": "aes", "bitwidth": 8, "description": "AES S-box"},
            {"name": "des", "bitwidth": 6, "description": "DES S-box (6→4)"},
            {"name": "present", "bitwidth": 4, "description": "PRESENT S-box"},
        ]
    }

@router.get("/presets/{name}")
async def get_preset(name: str):
    """获取指定预设S盒的详细信息"""
    # 返回置换表和密码学性质
    pass
```

---

## 5. 错误处理

### 5.1 前端验证

**验证规则**：
1. 位宽范围：1-16
2. 置换表长度：必须等于 2^bitwidth
3. 置换表值范围：[0, 2^bitwidth - 1]
4. 唯一性：所有值必须唯一（是有效置换）

### 5.2 后端验证

```python
class SBoxValidator:
    @staticmethod
    def validate_table(table: List[int], bitwidth: int) -> Tuple[bool, str]:
        expected_size = 2 ** bitwidth
        
        # 长度检查
        if len(table) != expected_size:
            return False, f"长度错误: 期望 {expected_size}, 实际 {len(table)}"
        
        # 值范围检查
        for i, val in enumerate(table):
            if not (0 <= val < expected_size):
                return False, f"索引 {i} 的值 {val} 超出范围"
        
        # 唯一性检查
        if len(set(table)) != expected_size:
            return False, "置换表存在重复值"
        
        return True, ""
```

### 5.3 错误提示策略

| 错误类型 | 前端提示 | 后端日志 | 处理方式 |
|---------|---------|---------|---------|
| 位宽超出范围 | 红色高亮 + 错误提示 | WARN | 阻止保存 |
| 置换表长度错误 | 红色高亮 + 错误提示 | WARN | 阻止保存 |
| 值超出范围 | 标记错误值 + 提示 | WARN | 阻止保存 |
| 重复值 | 标记重复位置 + 提示 | WARN | 阻止保存 |
| 密码学性质弱 | 黄色警告 + 建议 | INFO | 允许保存但警告 |
| 分析失败 | Toast 提示 + 重试 | ERROR | 显示错误详情 |

---

## 6. 测试策略

### 6.1 单元测试

```python
# backend/tests/test_sbox_analyzer.py

class TestSBoxAnalyzer:
    def test_aes_sbox_nonlinearity(self):
        analyzer = SBoxAnalyzer(AES_SBOX)
        assert analyzer.nonlinearity() == 112
    
    def test_aes_sbox_differential_uniformity(self):
        analyzer = SBoxAnalyzer(AES_SBOX)
        assert analyzer.differential_uniformity() == 4
    
    def test_ddt_dimensions(self):
        analyzer = SBoxAnalyzer(AES_SBOX)
        ddt = analyzer.get_ddt()
        assert ddt.shape == (256, 256)
    
    def test_custom_sbox_validation(self):
        valid_table = list(range(16))
        is_valid, msg = SBoxValidator.validate_table(valid_table, 4)
        assert is_valid
```

### 6.2 集成测试

```typescript
// frontend/tests/integration/sbox_workflow.spec.ts

describe('S-box 工作流集成测试', () => {
  it('应成功拖拽并配置预设 S-box', async () => {
    await dragNodeToCanvas('sbox')
    await clickNode('sbox_1')
    await selectPreset('aes')
    
    const config = await getNodeConfig('sbox_1')
    expect(config.sboxType).toBe('preset')
    expect(config.presetName).toBe('aes')
  })
  
  it('应验证并拒绝无效的自定义 S-box', async () => {
    await dragNodeToCanvas('sbox')
    await clickNode('sbox_1')
    await inputCustomTable([0, 1, 2, 2])
    
    await expectValidationError('置换表存在重复值')
  })
})
```

### 6.3 端到端测试

```python
# backend/tests/e2e/test_sbox_integration.py

def test_sbox_in_diff_analysis(client):
    """测试 S-box 在差分分析中的集成"""
    graph = {
        "nodes": [
            {"id": "1", "type": "plain-var", "name": "X0"},
            {"id": "2", "type": "sbox", "name": "S1", 
             "props": {"sboxType": "preset", "presetName": "aes"}},
            {"id": "3", "type": "plain-var", "name": "Y0"}
        ],
        "edges": [
            {"source": "X0", "target": "S1"},
            {"source": "S1", "target": "Y0"}
        ]
    }
    
    response = client.post("/analyze/diff/single", json={
        "graph": graph,
        "inputDiff": "0x01",
        "outputDiff": "0x01"
    })
    
    assert response.status_code == 200
```

---

## 7. 实施路线图

### Phase 1: 核心基础（2-3 周）

**Week 1**：
- 后端：S-box 数据模型和验证器
- 后端：预设 S-box 数据库
- 前端：S-box 节点注册和基础渲染

**Week 2**：
- 前端：S-box 属性面板
- 前端：预设选择和自定义输入
- 后端：图解析器 S-box 节点支持

**Week 3**：
- 集成测试：节点拖拽 → 配置 → 分析流程
- 文档：用户手册和开发文档

### Phase 2: 密码学分析功能（1-2 周）

**Week 4**：
- 后端：S-box 分析器（非线性度、差分均匀度）
- 后端：DDT/LAT 表生成
- 前端：分析结果展示

**Week 5**：
- 性能优化：缓存机制、流式生成
- 集成测试：分析功能与现有模式对接

### Phase 3: 可视化增强（1-2 周）

**Week 6**：
- 前端：DDT/LAT 热力图组件
- 前端：交互式探索功能

**Week 7**：
- 优化和 Bug 修复
- 用户测试和反馈收集

---

## 8. 附录

### 8.1 预设 S 盒列表

| 名称 | 位宽 | 非线性度 | 差分均匀度 | 描述 |
|------|------|---------|-----------|------|
| AES | 8 | 112 | 4 | Rijndael S-box |
| DES | 6→4 | - | 16 | DES S-boxes (S1-S8) |
| PRESENT | 4 | 4 | 4 | Lightweight S-box |
| SERPENT | 4 | 4 | 4 | Serpent S-boxes |
| CAMELLIA | 8 | 112 | 4 | Camellia S-boxes |

### 8.2 技术栈

**前端**：
- Vue 3 + TypeScript
- Element Plus UI 组件库
- ECharts 可视化库
- X6 图编辑器

**后端**：
- Python 3.10+
- FastAPI
- Pydantic
- NumPy

**测试**：
- pytest（后端）
- Vitest（前端）

---

## 9. 待办事项

### 9.1 Phase 1 实施细节

- [ ] 创建前端 S-box 节点类型定义
- [ ] 实现 S-box 节点渲染组件
- [ ] 实现 S-box 属性面板
- [ ] 创建后端 S-box 数据模型
- [ ] 实现预设 S-box 数据库
- [ ] 扩展图解析器支持 S-box 节点
- [ ] 编写单元测试和集成测试

### 9.2 Phase 2 实施细节

- [ ] 实现 Walsh-Hadamard 变换算法
- [ ] 实现 DDT/LAT 表生成
- [ ] 添加缓存机制
- [ ] 实现流式生成（大位宽）
- [ ] 创建 API 端点
- [ ] 编写性能测试

### 9.3 Phase 3 实施细节

- [ ] 实现 DDT 热力图组件
- [ ] 实现 LAT 热力图组件
- [ ] 添加交互功能（缩放、点击）
- [ ] 性能优化（虚拟滚动）
- [ ] 用户体验测试