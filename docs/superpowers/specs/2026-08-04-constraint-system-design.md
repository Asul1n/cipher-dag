# 密码分析平台约束系统设计规范

**版本:** 1.0  
**日期:** 2026-08-04  
**作者:** Claude Code  
**状态:** 待审核

---

## 1. 概述

### 1.1 背景

当前密码分析平台支持 STP 和 MILP 两种引擎进行差分和线性分析，但缺乏约束固定功能。用户无法：
- 固定输入/输出差分值或线性掩码
- 固定中间轮次的变量值
- 快速验证特定的差分特征或线性特征
- 迭代式地探索解空间

### 1.2 目标

设计并实现一个通用的约束管理系统，支持：
- 固定输入变量、输出变量、中间节点的值
- 支持十六进制、二进制、十进制和通配符格式
- 集中式约束管理面板 + 节点级快速约束设置
- 约束模板库、导入导出功能
- 与分析流程深度集成（分析前配置 + 结果后固定）
- 同时支持 STP 和 MILP 引擎

### 1.3 范围

**包含：**
- 前端约束管理 UI 组件
- 约束状态管理（Pinia store）
- 约束数据模型和解析工具
- 后端约束注入逻辑（STP 和 MILP）
- 约束模板库
- 本地持久化存储

**不包含：**
- 复杂的条件约束（如 `IF x=1 THEN y=0`）
- 约束冲突自动检测（后续版本）
- 约束优化建议（后续版本）

---

## 2. 架构设计

### 2.1 整体架构

```
┌────────────────────────────────────────────────────────────────┐
│                         前端层                                  │
│  ┌──────────────────┐       ┌──────────────────────────┐      │
│  │ 约束管理面板      │       │ 节点约束小组件            │      │
│  │ ConstraintManager │◄─────►│ NodeConstraintWidget     │      │
│  └──────────────────┘       └──────────────────────────┘      │
│           │                              │                     │
│           └──────────────┬───────────────┘                     │
│                          ▼                                      │
│           ┌──────────────────────────┐                         │
│           │ useConstraintStore       │                         │
│           │ (Pinia 状态管理)         │                         │
│           └──────────────────────────┘                         │
│                          │                                      │
│                          ▼                                      │
│           ┌──────────────────────────┐                         │
│           │ constraintParser         │                         │
│           │ (通配符解析工具)         │                         │
│           └──────────────────────────┘                         │
└────────────────────────────────────────────────────────────────┘
                           │
                           │ HTTP POST /analyze/differential
                           │ { constraints: [...] }
                           ▼
┌────────────────────────────────────────────────────────────────┐
│                         后端层                                  │
│  ┌──────────────────────────────────────────────────────┐     │
│  │  API Layer: diff_router.py                            │     │
│  │  - 接收约束数据                                        │     │
│  │  - 传递给分析器                                        │     │
│  └──────────────────────────────────────────────────────┘     │
│                          │                                      │
│                          ▼                                      │
│  ┌─────────────────────┴─────────────────────┐                │
│  │                                             │                │
│  ▼                                             ▼                │
│  ┌──────────────────┐              ┌──────────────────┐       │
│  │ STP 引擎         │              │ MILP 引擎        │       │
│  │ StpDiffAnalyzer  │              │ MILPBuilder      │       │
│  │ + 约束注入逻辑   │              │ + 约束注入逻辑   │       │
│  └──────────────────┘              └──────────────────┘       │
│           │                                  │                 │
│           └──────────────┬───────────────────┘                 │
│                          ▼                                      │
│           ┌──────────────────────────┐                         │
│           │ 约束应用逻辑              │                         │
│           │ - 变量名解析              │                         │
│           │ - ASSERT 语句生成         │                         │
│           │ - 比特级约束展开          │                         │
│           └──────────────────────────┘                         │
└────────────────────────────────────────────────────────────────┘
```

### 2.2 数据流

```
用户操作 → 前端组件 → ConstraintStore → 
导出到 payload → 后端 API → 分析器 → 
约束注入 → 求解器 → 返回结果
```

---

## 3. 数据模型

### 3.1 约束数据结构

```typescript
// 约束目标类型
// - input: 输入变量（指定轮次）
// - output: 输出变量（指定轮次）
// - intermediate: 中间节点（指定轮次）
// 注意：算子传播关系不在本期实现范围内，后续版本考虑支持
type ConstraintTargetType = 'input' | 'output' | 'intermediate'

// 约束值格式
type ConstraintValueFormat = 'hex' | 'bin' | 'dec'

// 单个比特约束
interface BitConstraint {
  position: number              // 比特位置（从低到高，0-indexed）
  value: 0 | 1 | 'free'        // 固定为 0/1 或自由
}

// 约束对象
interface Constraint {
  id: string                             // 约束唯一 ID (UUID)
  
  // 目标信息
  targetType: ConstraintTargetType       // 目标类型
  targetId: string                       // 目标节点 ID
  targetName?: string                    // 目标节点名称（用于显示）
  round: number                          // 轮次
  
  // 值信息
  value: string                          // 约束值（原始输入，如 "0x80", "0b10?0"）
  format: ConstraintValueFormat         // 值格式
  width: number                          // 比特宽度（从配置获取）
  
  // 解析后的数据
  wildcardMask?: string                  // 通配符掩码（如 "110?"）
  bits: BitConstraint[]                  // 解析后的比特级约束
  
  // 元数据
  description?: string                   // 用户备注
  enabled: boolean                       // 是否启用
  createdAt: string                      // 创建时间 (ISO 8601)
  updatedAt: string                      // 更新时间 (ISO 8601)
}
```

### 3.2 约束模板

```typescript
interface ConstraintTemplate {
  id: string
  name: string                           // 模板名称
  description?: string                   // 模板描述
  algorithm?: string                     // 关联算法（可选）
  constraints: Constraint[]              // 约束列表
  createdAt: string
  updatedAt: string
}
```

### 3.3 Store 状态

```typescript
interface ConstraintStore {
  // 状态
  constraints: Map<string, Constraint>   // 所有约束（按 ID 索引）
  templates: Map<string, ConstraintTemplate>  // 约束模板
  
  // 当前编辑状态
  editingConstraintId: string | null
  isManagerVisible: boolean              // 约束管理面板是否可见
  
  // 计算属性
  enabledConstraints: Constraint[]       // 启用的约束
  constraintsByTarget: Map<string, Constraint[]>  // 按目标节点分组
  
  // 方法
  addConstraint(constraint: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'>): void
  updateConstraint(id: string, updates: Partial<Constraint>): void
  deleteConstraint(id: string): void
  toggleConstraint(id: string): void
  clearAllConstraints(): void
  
  // 批量操作
  importConstraints(constraints: Constraint[]): void
  exportConstraints(): Constraint[]
  
  // 模板操作
  saveAsTemplate(name: string, description?: string): void
  applyTemplate(templateId: string): void
  deleteTemplate(templateId: string): void
  
  // 持久化
  loadFromLocalStorage(): void
  saveToLocalStorage(): void
}
```

---

## 4. 前端设计

### 4.1 组件结构

```
frontend/src/components/constraints/
├── ConstraintManager.vue         # 约束管理面板主容器
├── ConstraintList.vue            # 约束列表表格
├── ConstraintEditor.vue          # 约束编辑表单
├── ConstraintTemplates.vue       # 模板库面板
└── NodeConstraintWidget.vue      # 节点约束小组件（用于节点属性面板）
```

### 4.2 组件详细设计

#### 4.2.1 ConstraintManager.vue

**职责：** 约束管理的主面板容器

**Props:**
- `visible: boolean` - 是否显示

**Emits:**
- `close` - 关闭面板

**子组件：**
- `ConstraintList` - 显示约束列表
- `ConstraintEditor` - 编辑单个约束
- `ConstraintTemplates` - 模板库面板

**UI 布局：**
```
┌────────────────────────────────────────────────────────────┐
│ 约束管理器                           [导入] [导出] [模板] [×]│
├────────────────────────────────────────────────────────────┤
│ [+ 添加约束]  [清空全部]                                   │
│                                                            │
│ 约束列表 (共 3 条, 2 条启用):                              │
│ ┌────┬────────┬──────────┬────┬──────┬────────┬────────┐ │
│ │ 启用│ 目标   │ 节点     │轮次│ 值    │ 描述   │ 操作   │ │
│ ├────┼────────┼──────────┼────┼──────┼────────┼────────┤ │
│ │ ✓  │ 输入   │ input1   │ 1  │ 0x80  │ 差分值 │ 编辑 删除│ │
│ │ ✓  │ 输出   │ output2  │ 3  │ 0b10? │ 线性掩码│ 编辑 删除│ │
│ │ ✗  │ 中间   │ xor_123  │ 2  │ 0xAB  │ 备用   │ 编辑 删除│ │
│ └────┴────────┴──────────┴────┴──────┴────────┴────────┘ │
└────────────────────────────────────────────────────────────┘
```

#### 4.2.2 ConstraintEditor.vue

**职责：** 编辑单个约束的表单

**Props:**
- `constraint?: Constraint` - 编辑现有约束（可选）
- `mode: 'create' | 'edit'` - 模式

**Emits:**
- `save(constraint: Constraint)` - 保存约束
- `cancel` - 取消编辑

**表单字段：**
1. **目标类型** (下拉选择): 输入变量 | 输出变量 | 中间节点
   - 注意：算子传播关系不在本期范围内
2. **目标节点** (下拉选择): 根据 `targetType` 和图数据动态生成选项
3. **轮次** (数字输入): 1 ~ `roundNum`
4. **值格式** (下拉选择): 十六进制 | 二进制 | 十进制
5. **约束值** (文本输入): 支持 `?` 通配符
   - 十六进制格式: `0x8?`, `0xAB?0`, `0x1234`
   - 二进制格式: `0b10?0`, `0b111?`
   - 十进制格式: `128`, `255`
6. **描述** (文本输入，可选): 用户备注
7. **启用** (开关): 是否立即启用

**验证规则：**
- 目标类型、目标节点、轮次、值格式、约束值为必填项
- 约束值格式必须与选择的格式匹配
- 通配符 `?` 只能出现在十六进制和二进制格式中
- 约束值的比特宽度必须与节点变量的宽度匹配

**实时解析：**
- 用户输入约束值时，实时调用 `constraintParser` 解析
- 显示解析结果（如 `0x8?` → `Bits: 1 0 0 ?`）
- 格式错误时显示错误提示

#### 4.2.3 ConstraintList.vue

**职责：** 显示约束列表，支持批量操作

**Props:**
- `constraints: Constraint[]` - 约束列表

**Emits:**
- `edit(id: string)` - 编辑约束
- `delete(id: string)` - 删除约束
- `toggle(id: string)` - 切换启用状态

**表格列：**
1. **启用状态** (复选框)
2. **目标类型** (文本)
3. **目标节点** (节点名称 + ID)
4. **轮次** (数字)
5. **约束值** (原始值 + 格式标签)
6. **描述** (文本)
7. **操作** (编辑按钮 + 删除按钮)

**功能：**
- 点击行展开详细信息（解析后的比特级约束）
- 支持多选批量删除
- 启用/禁用状态切换

#### 4.2.4 ConstraintTemplates.vue

**职责：** 约束模板库管理

**Props:**
- `visible: boolean` - 是否显示

**Emits:**
- `apply(templateId: string)` - 应用模板
- `close` - 关闭面板

**功能：**
- 显示模板列表（名称、描述、约束数量、关联算法）
- 新建模板（保存当前约束为模板）
- 应用模板（将模板约束添加到当前约束列表）
- 删除模板
- 导出模板为 JSON 文件
- 导入模板 JSON 文件

**模板库持久化：**
- 保存在 `localStorage` 中
- Key: `constraint_templates`
- 数据格式: `Map<string, ConstraintTemplate>`

#### 4.2.5 NodeConstraintWidget.vue

**职责：** 在节点属性面板中快速设置约束

**Props:**
- `nodeId: string` - 节点 ID
- `nodeType: string` - 节点类型
- `nodeName: string` - 节点名称
- `round: number` - 当前轮次

**Emits:**
- `constraintAdded(constraint: Constraint)` - 添加约束成功

**UI 布局：**
```
┌─────────────────────────────┐
│ 📌 约束设置                 │
│ [✓] 固定值                  │
│ 格式: [十六进制 ▼]          │
│ 值:   [0xAB        ]        │
│ 描述: [___________]         │
│ [应用] [清除]               │
└─────────────────────────────┘
```

**逻辑：**
1. 用户勾选"固定值"复选框
2. 选择值格式，输入约束值
3. 点击"应用"按钮
4. 组件调用 `constraintStore.addConstraint()`
5. 显示成功通知，同步到约束管理面板
6. 如果节点已有约束，显示当前约束值，提供"清除"按钮

### 4.3 工具函数

#### 4.3.1 constraintParser.ts

**职责：** 解析约束值（含通配符）

```typescript
/**
 * 解析约束值，支持通配符
 * @param value 约束值（如 "0x8?", "0b10?0", "128"）
 * @param format 值格式
 * @param width 比特宽度
 * @returns 比特级约束数组
 */
export function parseConstraintValue(
  value: string,
  format: ConstraintValueFormat,
  width: number
): BitConstraint[] {
  // 实现逻辑：
  // 1. 根据格式解析数值
  // 2. 检测通配符 '?'
  // 3. 展开为比特数组
  // 4. 验证宽度匹配
}
```

**十六进制解析示例：**
```typescript
输入: "0x8?", width=8
解析: '8' = 0b1000, '?' = 任意
输出: [
  {position: 7, value: 0},
  {position: 6, value: 0},
  {position: 5, value: 0},
  {position: 4, value: 1},
  {position: 3, value: 0},
  {position: 2, value: 0},
  {position: 1, value: 0},
  {position: 0, value: 'free'}  // ? 通配符
]
```

**二进制解析示例：**
```typescript
输入: "0b10?0", width=4
解析: '1' = 1, '0' = 0, '?' = 任意, '0' = 0
输出: [
  {position: 3, value: 1},
  {position: 2, value: 0},
  {position: 1, value: 'free'},
  {position: 0, value: 0}
]
```

**验证函数：**
```typescript
/**
 * 验证约束值格式
 */
export function validateConstraintValue(
  value: string,
  format: ConstraintValueFormat,
  width: number
): { valid: boolean; error?: string } {
  // 检查格式匹配、通配符位置、宽度匹配等
}
```

---

## 5. 后端设计

### 5.1 API 扩展

#### 5.1.1 差分分析接口

**现有接口：** `POST /analyze/differential`

**请求体扩展：**
```json
{
  "basicParams": { ... },
  "roundFunction": { ... },
  "mode": "single",
  "solverConfig": { ... },
  "constraints": [  // 新增字段
    {
      "id": "uuid-1234",
      "targetType": "input",
      "targetId": "node-input-1",
      "targetName": "input1",
      "round": 1,
      "value": "0x80",
      "format": "hex",
      "width": 32,
      "bits": [
        {"position": 7, "value": 1},
        {"position": 6, "value": 0},
        ...
      ],
      "description": "固定输入差分值",
      "enabled": true
    }
  ]
}
```

**响应体：**（无变化）
```json
{
  "task_id": "uuid",
  "status": "SUCCESS",
  "data": {
    "solve_status": "SAT",
    "solutions": [...],
    ...
  }
}
```

### 5.2 约束注入逻辑

#### 5.2.1 STP 引擎约束注入

**位置：** `backend/app/services/analyzer/stp_diff_analyzer.py`

**新增方法：**
```python
def apply_constraints(self, constraints: List[Dict]) -> None:
    """
    应用用户约束到 STP 模型
    
    Args:
        constraints: 约束列表（从前端传来的解析后数据）
    """
    for constraint in constraints:
        if not constraint.get('enabled', True):
            continue
            
        # 解析目标变量名
        var_name = self._resolve_constraint_var(constraint)
        if not var_name:
            logger.warning(f"无法解析约束目标: {constraint['targetId']}")
            continue
        
        # 确保变量已声明
        self.ensure_declaration(var_name, constraint['width'])
        
        # 生成约束语句
        constraint_stmt = self._build_constraint_statement(var_name, constraint)
        self.backend.constraints.append(constraint_stmt)
        logger.info(f"应用约束: {constraint_stmt}")

def _resolve_constraint_var(self, constraint: Dict) -> Optional[str]:
    """
    根据约束目标解析变量名
    
    Args:
        constraint: 约束对象
        
    Returns:
        变量名（如 "input1_r1", "v_xor_node123_r2"）
    """
    target_type = constraint['targetType']
    target_id = constraint['targetId']
    round_idx = constraint['round']
    
    # 使用现有的 get_var 方法
    return self.get_var(target_id, round_idx)

def _build_constraint_statement(self, var_name: str, constraint: Dict) -> str:
    """
    构建 STP ASSERT 语句
    
    Args:
        var_name: 变量名
        constraint: 约束对象
        
    Returns:
        CVC ASSERT 语句
    """
    bits = constraint['bits']
    width = constraint['width']
    
    # 检查是否为完全固定值（无通配符）
    is_full_fixed = all(b['value'] != 'free' for b in bits)
    
    if is_full_fixed:
        # 完全固定：ASSERT(var = value)
        value_bin = ''.join(str(b['value']) for b in reversed(bits))
        return f"ASSERT({var_name} = 0bin{value_bin});"
    else:
        # 部分固定：逐比特约束
        statements = []
        for bit in bits:
            if bit['value'] != 'free':
                pos = bit['position']
                val = bit['value']
                # 生成比特提取和比较约束
                statements.append(f"ASSERT({var_name}[{pos}:{pos}] = 0bin{val});")
        return '\n'.join(statements)
```

**注入时机：** 在 `after_parse` 方法中，在生成 QUERY 语句之前调用

```python
def after_parse(self, order):
    if self.current_round < self.round_num:
        return
    
    try:
        # 应用用户约束（新增）
        if hasattr(self, 'user_constraints'):
            self.apply_constraints(self.user_constraints)
        
        # 添加初始非零约束
        self._add_initial_non_zero_constraint()
        
        # ... 其他现有逻辑
```

#### 5.2.2 MILP 引擎约束注入

**位置：** `backend/app/services/constraint_builders/milp_builder.py`

**新增方法：**
```python
def apply_constraints(self, constraints: List[Dict]) -> None:
    """
    应用用户约束到 MILP 模型
    
    Args:
        constraints: 约束列表
    """
    for constraint in constraints:
        if not constraint.get('enabled', True):
            continue
        
        # 解析目标变量
        var_name = self._resolve_constraint_var(constraint)
        if not var_name:
            logger.warning(f"无法解析约束目标: {constraint['targetId']}")
            continue
        
        # 应用比特级约束
        for bit in constraint['bits']:
            if bit['value'] != 'free':
                pos = bit['position']
                val = bit['value']
                # 添加 MILP 约束
                # model.add_constraint(var_name[pos] == val)
                # 具体实现取决于 MILP 模型的变量组织方式
```

### 5.3 约束验证

**位置：** `backend/app/services/analyzers/unified_diff_analyzer.py`

**新增验证逻辑：**
```python
def validate_constraints(self, constraints: List[Dict]) -> None:
    """
    验证约束的合法性和一致性
    
    Args:
        constraints: 约束列表
        
    Raises:
        ValueError: 如果约束不合法或冲突
    """
    # 检查约束目标是否存在
    for constraint in constraints:
        target_id = constraint['targetId']
        # 验证节点存在性
        if target_id not in self.nodes:
            raise ValueError(f"约束目标节点不存在: {target_id}")
        
        # 验证轮次范围
        round_idx = constraint['round']
        if round_idx < 1 or round_idx > self.round_num:
            raise ValueError(f"约束轮次超出范围: {round_idx}")
        
        # 验证比特宽度
        width = constraint['width']
        if len(constraint['bits']) != width:
            raise ValueError(f"约束比特数与变量宽度不匹配: 期望 {width}, 实际 {len(constraint['bits'])}")
    
    # 检查约束冲突（同一变量的不同约束）
    # TODO: 后续版本实现
```

---

## 6. 用户流程

### 6.1 分析前配置约束

```
1. 用户打开算法图编辑器
2. 点击"约束配置"按钮，打开约束管理面板
3. 点击"添加约束"
4. 在编辑表单中：
   - 选择目标类型（输入/输出/中间节点）
   - 选择目标节点（从下拉列表）
   - 选择轮次
   - 输入约束值（如 0x80）
   - 添加描述（可选）
5. 点击"保存"，约束添加到列表
6. 可以继续添加更多约束
7. 点击"关闭"，返回主界面
8. 点击"分析"按钮，执行差分/线性分析
9. 后端应用约束，求解器搜索满足约束的解
10. 结果返回，显示找到的路径
```

### 6.2 结果后固定

```
1. 用户执行差分分析，获得一组解
2. 在结果页面，查看解列表
3. 点击某个解旁边的"固定此解"按钮
4. 系统弹出确认框：
   "是否将此解的值添加为约束？这将固定输入差分为 0x80..."
5. 用户确认后，系统自动：
   - 提取解的输入/输出值
   - 创建约束对象
   - 添加到约束管理器
6. 用户可以调整约束（如修改某个值）
7. 重新执行分析，搜索其他解
```

### 6.3 约束模板应用

```
1. 用户打开约束管理面板
2. 点击"模板"按钮
3. 选择一个预设模板（如"Simon 算法差分特征"）
4. 点击"应用"
5. 模板中的约束自动添加到当前约束列表
6. 用户可以根据需要调整约束值
7. 执行分析
```

---

## 7. 实现计划

### 7.1 阶段划分

#### 第一阶段：核心功能（Week 1-2）
- 约束数据模型和 Store
- 通配符解析工具
- ConstraintEditor 组件
- ConstraintList 组件
- ConstraintManager 组件
- 后端 API 扩展（接收约束数据）
- STP 引擎约束注入

#### 第二阶段：节点集成（Week 3）
- NodeConstraintWidget 组件
- 与现有节点属性面板集成
- 双入口数据同步测试

#### 第三阶段：高级功能（Week 4）
- MILP 引擎约束注入
- 约束模板库
- 约束导入导出
- 本地持久化
- 结果后固定功能

#### 第四阶段：优化和测试（Week 5）
- 性能优化
- 端到端测试
- 文档编写
- Bug 修复

### 7.2 关键里程碑

- **M1:** 前端约束管理 UI 完成并可添加约束
- **M2:** STP 引擎成功应用约束并求解
- **M3:** 节点约束小组件集成完成
- **M4:** 所有高级功能完成
- **M5:** 全流程测试通过，准备发布

---

## 8. 技术细节

### 8.1 命名约定

**约束 ID:**
- 使用 UUID v4
- 例如：`550e8400-e29b-41d4-a716-446655440000`

**变量名解析：**
- 输入变量：`input{idx}_r{round}`（如 `input1_r1`）
- 输出变量：`output{idx}_r{round}`（如 `output2_r3`）
- 中间节点：`v_{type}_{sanitized_id}_r{round}`（如 `v_xor_node123_r2`）

### 8.2 持久化存储

**浏览器 localStorage:**
```javascript
// 约束数据
localStorage.setItem('constraints', JSON.stringify(constraints))

// 约束模板
localStorage.setItem('constraint_templates', JSON.stringify(templates))

// 按项目 ID 分组（如果支持多项目）
localStorage.setItem(`constraints_${projectId}`, JSON.stringify(constraints))
```

**数据版本控制：**
- 存储时添加版本号：`{version: 1, data: [...]}`
- 读取时检查版本，必要时迁移数据

### 8.3 性能考虑

**约束数量限制：**
- 单次分析约束数量建议不超过 50 条
- 超过 100 条时显示性能警告

**解析优化：**
- 缓存解析结果（相同值格式和宽度）
- 使用 Web Worker 进行异步解析（如果性能有问题）

**渲染优化：**
- 约束列表使用虚拟滚动（如果约束数量超过 100）
- 防抖输入验证（300ms 延迟）

### 8.4 错误处理

**前端错误：**
- 格式验证错误：显示具体错误信息（如"十六进制格式错误，期望 0x..."）
- 网络请求错误：显示友好提示，提供重试选项

**后端错误：**
- 约束目标不存在：返回 400 错误，提示具体哪个约束无效
- 约束冲突：返回 400 错误，列出冲突的约束对
- 引擎错误：返回 500 错误，记录详细日志

---

## 9. 测试策略

### 9.1 单元测试

**前端：**
- `constraintParser.test.ts`：测试各种格式的解析和验证
  - 十六进制、二进制、十进制解析
  - 通配符解析
  - 边界情况（空值、超宽、非法字符）
- `useConstraintStore.test.ts`：测试 Store 的各种操作
  - 添加、更新、删除约束
  - 导入导出
  - 模板操作

**后端：**
- `test_constraint_injection.py`：测试约束注入逻辑
  - STP 约束生成
  - MILP 约束生成
  - 变量名解析
  - 比特级约束展开

### 9.2 集成测试

- 端到端流程测试：从前端添加约束 → 后端接收 → 引擎应用 → 求解成功
- 多约束组合测试：同时固定输入和输出，验证求解结果
- 模板应用测试：应用模板 → 分析 → 验证结果符合预期

### 9.3 性能测试

- 大量约束场景：50+ 条约束的性能影响
- 复杂通配符解析性能
- 前端渲染性能（大量约束时的列表滚动）

---

## 10. 安全考虑

### 10.1 输入验证

- 所有约束值必须经过严格格式验证
- 防止注入攻击（虽然 STP/MILP 不是 SQL，但仍需防范）
- 限制约束值长度和宽度

### 10.2 数据隔离

- 约束数据按项目隔离（如果支持多项目）
- 导出文件不包含敏感信息（如用户 ID）

---

## 11. 后续扩展

### 11.1 未来功能（v2.0）

- **算子约束：** 固定算子的传播关系，例如 `sbox_output = S-box(input)`
- **条件约束：** `IF input1_r1 = 0x80 THEN output1_r3 = 0x00`
- **约束冲突检测：** 自动检测并提示相互矛盾的约束
- **约束优化建议：** 基于历史数据推荐最优约束组合
- **约束可视化：** 在图上高亮显示被约束的节点
- **约束组：** 将多个约束分组管理，支持一键启用/禁用

### 11.2 兼容性

- 保持与现有分析的完全兼容
- 约束为可选功能，不影响现有流程
- 后端 API 向后兼容（`constraints` 字段可选）

---

## 12. 参考资源

### 12.1 相关文件

- [backend/app/services/analyzer/stp_diff_analyzer.py](../../backend/app/services/analyzer/stp_diff_analyzer.py)
- [backend/app/services/constraint_builders/milp_builder.py](../../backend/app/services/constraint_builders/milp_builder.py)
- [backend/app/api/diff_router.py](../../backend/app/api/diff_router.py)
- [frontend/src/stores/useAnalysisStore.ts](../../frontend/src/stores/useAnalysisStore.ts)

### 12.2 技术文档

- Vue 3 官方文档：https://vuejs.org/
- Pinia 状态管理：https://pinia.vuejs.org/
- Element Plus UI 组件库：https://element-plus.org/
- STP 求解器文档：https://stp.github.io/
- Gurobi MILP 求解器：https://www.gurobi.com/

---

## 附录 A：通配符解析算法

```python
def parse_hex_with_wildcard(value: str, width: int) -> List[Dict]:
    """
    解析十六进制通配符
    
    Args:
        value: 十六进制值（如 "0x8?", "0xAB?0"）
        width: 比特宽度
        
    Returns:
        比特级约束列表
    """
    # 移除 0x 前缀
    hex_str = value[2:] if value.startswith('0x') else value
    
    # 展开每个十六进制位为 4 个比特
    bits = []
    for hex_digit in hex_str:
        if hex_digit == '?':
            # 通配符：4 个自由比特
            bits.extend([{'position': i, 'value': 'free'} for i in range(4)])
        else:
            # 固定值：展开为 4 个比特
            val = int(hex_digit, 16)
            for i in range(4):
                bits.append({'position': i, 'value': (val >> i) & 1})
    
    # 调整位置编号（从低到高）
    for i, bit in enumerate(bits):
        bit['position'] = i
    
    # 截断或填充到目标宽度
    if len(bits) > width:
        bits = bits[:width]
    elif len(bits) < width:
        # 高位补零
        for i in range(len(bits), width):
            bits.append({'position': i, 'value': 0})
    
    return bits
```

---

## 附录 B：约束模板示例

```json
{
  "id": "template-001",
  "name": "Simon 算法差分特征",
  "description": "Simon-32 算法 5 轮最优差分特征",
  "algorithm": "Simon",
  "constraints": [
    {
      "targetType": "input",
      "targetId": "input1",
      "round": 1,
      "value": "0x8000",
      "format": "hex",
      "description": "输入差分高位"
    },
    {
      "targetType": "output",
      "targetId": "output1",
      "round": 5,
      "value": "0x0001",
      "format": "hex",
      "description": "输出差分低位"
    }
  ],
  "createdAt": "2026-08-04T10:00:00Z",
  "updatedAt": "2026-08-04T10:00:00Z"
}
```

---

**文档结束**