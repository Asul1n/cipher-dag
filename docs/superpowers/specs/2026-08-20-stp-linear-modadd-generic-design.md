# STP 线性 `modadd` 通用化：位宽事实源 + 注册分发硬化

日期：2026-08-20
状态：待评审
范围：后端 `stp/linear` 算子的位宽来源统一、`StpLinearAnalyzer.emit_node` 分发走 `call()`、算子别名；**模型公式不变**。

## 1. 背景与问题

`2026-08-19` 已把 `stp/linear` 的 `modadd` 重写为进位感知 + 动态权重模型
（见 `2026-08-19-stp-linear-modadd-rewrite-design.md`），公式与 Fu 2016 线性模型一致、
Speck-32 6 轮 min weight=34 冒烟通过。但用户直觉"注册不是通用的"，排查结论：

### 1.1 模型公式本身是通用的（排除项）

- 8 条不等式/位 + `s_n = 0` + 权重 `Σ_{i=1}^{n-1} s_i` 即 Fu 2016 通用线性模加模型，
  非 ChaCha 专属（对照 `docs` 中论文 Sect 4.2）。
- 4-bit 全 4096 掩码三元组穷举验证 0 误差（见记忆 `lea-linear-timeout-diagnosis`）。
- **LEA-128 线性超时不归因于 modadd**：库里 LEA 图非真实 LEA（缺混合 XOR、`Y3=X0`），
  该图真最小权重 ≈60-75 > max_weight=60 → STP 须证明 0..59 各权重 UNSAT，边界处极慢。
  这是**图 + 搜索策略**问题，另开设计，不在本次范围。

### 1.2 真正不通用的三处"接线"

1. **位宽来源脆**：`stp_linear/nonlinear.py:85` 取 `props.get('width', props.get('bitwidth',
   backend.config.word_size))`；前端 modadd 节点默认 `bitwidth: 8`
   （`frontend/src/config/nodeRegistry.ts:87`）。图没设对 bitwidth 时模型**静默按错误位宽生成**
   （约束只作用到低位、高位随意解 → 权重全错，无任何报错）。且 rotate（`linear.py:22`）、
   permute（`linear.py:46`）取宽逻辑各不相同。
2. **分发绕过注册校验**：`stp_linear_analyzer.emit_node:217-219` 用
   `OperatorRegistry.get_handler` + 直调 handler，`min_srcs` / `required_props` 对线性路径
   完全失效（modadd 缺输入时仅 handler 内一行 warning 后静默返回）。
3. **注册 key 单一拼写**：仅 `"modadd"`。图节点若用 `add`/`addition`/`plus` 等表达模加，
   查表 miss → 约束被静默丢弃（日志"无算子，仅保留声明"）。

## 2. 设计决策（已与用户确认）

| 决策点 | 结论 |
|---|---|
| 改动范围 | **A 位宽 + 注册硬化**（模型公式不动） |
| 位宽事实源 | `backend.config.word_size`（= block_size // branch_num = 分析器 default_width）唯一；modadd 严格校验（不一致 `ValueError`），rotate/permute 沿用忽略节点位宽（validate=False） |
| 分发 | `emit_node` 走 `OperatorRegistry.call(..., strict=False)`，min_srcs/required_props 生效；未知节点类型保持宽松 |
| 别名 | `add`/`addition`/`plus` → `modadd`（防御性）；`sub` 明确不在本次范围 |
| LEA 超时 | 不做（图 + 搜索策略，另开设计） |

## 3. 改动清单

### 3.1 新增 `backend/app/services/operators/stp/shared/op_common.py`

```python
"""stp/linear 算子共享工具：位宽事实源 + 算子别名。"""

LINEAR_OP_ALIASES = {
    'add': 'modadd',
    'addition': 'modadd',
    'plus': 'modadd',
}


def resolve_op_width(backend, props, op_type="op", validate=True) -> int:
    """位宽唯一事实源 = 密码字宽 block_size // branch_num。

    validate=True（modadd）：节点 props 的 width/bitwidth 若存在且与字宽不一致 →
    直接报错，拒绝静默按错误位宽生成约束（modadd 今天会被节点 bitwidth 污染）。
    validate=False（rotate/permute）：与现状一致地忽略节点位宽，仅返回字宽
    （前端 rotate 默认 bitwidth:8，严格校验会让目前正常的用户手绘 rotate 变报错）。
    """
    cipher_width = int(backend.config.word_size)
    node_width = props.get('width', props.get('bitwidth'))
    if validate and node_width is not None and int(node_width) != cipher_width:
        raise ValueError(
            f"{op_type} 节点 bitwidth={node_width} 与密码字宽 {cipher_width} "
            f"不一致；模型始终按密码字宽生成，请修正图或去掉节点 bitwidth。")
    return cipher_width
```

### 3.2 `backend/app/services/operators/stp/stp_linear/nonlinear.py` — modadd

`handle_stp_linear_modadd` 内：
- `width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))`
  改为 `width = resolve_op_width(backend, props, "modadd")`。
- handler 内 `if len(srcs) < 2` 守卫变为死代码（registry 先校验），可删。

### 3.3 `backend/app/services/operators/stp/stp_linear/linear.py` — rotate / permute

统一取宽逻辑，但**沿用"忽略节点位宽"**（validate=False，避免让目前正常的手绘 rotate
回归为报错）：

- rotate（`:22`）：`w = backend.config.word_size` → `w = resolve_op_width(backend, props, "rotate", validate=False)`。
- permute（`:46`）：`word_size = backend.config.block_size // backend.config.branch_number`
  → `word_size = resolve_op_width(backend, props, "permute", validate=False)`。

三个算子取宽都收敛到同一函数与同一事实源；只有 modadd 额外校验节点 bitwidth。

### 3.4 `backend/app/services/analyzers/stp_linear_analyzer.py` — `emit_node`

`:217-219` 改为：

```python
from services.operators.stp.shared.op_common import LINEAR_OP_ALIASES

canonical = LINEAR_OP_ALIASES.get(node_type, node_type)
OperatorRegistry.call(
    canonical, self.backend, dst_var, src_vars,
    {**local_props, '_node_id': node_id},
    namespace="stp/linear", strict=False)
```

- `call()` 对**已注册算子恒做** min_srcs/required_props 校验（strict 只影响未注册分支）
  → modadd 少于 2 输入抛 `ValueError`。
- 未注册类型（`constant` 等）→ `call(strict=False)` 返回 None，保持"仅保留声明"。

## 4. 测试

新增 `backend/tests/test_linear_op_generic.py`：

| 用例 | 断言 |
|---|---|
| modadd 无 props.bitwidth | 按字宽生成（word=16 → `carry_* : BITVECTOR(17)`） |
| modadd props.bitwidth == 字宽 | 正常生成，无异常 |
| modadd props.bitwidth != 字宽 | `raise ValueError`，含明确信息 |
| rotate / permute 走同一 `resolve_op_width` | 取字宽；节点 bitwidth 不影响、不报错（validate=False） |
| emit_node 走 call() | modadd 仅 1 输入 → `ValueError`（min_srcs 生效） |
| 别名分发 | 图中 `add` 类型节点 → 命中 modadd handler（`carry_*`/`weight_*` 出现） |
| 未知节点类型 | 不抛异常，仅保留声明（回归 `constant`） |

回归：`test_linear_operators.py`、`test_stp_linear_analyzer.py`（Speck-32）、
`test_stp_solver_weights.py` 全绿；Speck-32 6 轮 min weight 仍 = 34。

## 5. 不做（YAGNI）

- 模型公式不动：8 不等式/位、`s_n=0`、权重 `Σ_{i=1}^{n-1}s_i` 原样。
- LEA 超时（图 + 搜索策略）另开设计。
- `sub` / 多输入加法 / 带 key 的加法：不进本次范围。
- `sbox` 的专用路径（`_handle_sbox_node`）与 `stp/dif` 差分模加：不受影响，不动。
- 前端节点注册表不改（`nodeRegistry.ts` 的 `bitwidth: 8` 默认值由报错兜底，不静默出错）。

## 6. 兼容性说明

- 已全量扫描 `roundfunc_library.json`：所有条目节点 bitwidth 与入口 bitwidth 一致，
  modadd 校验收严后无既有库图会被拒绝。
- rotate / permute 走 `validate=False`，与现状一致地忽略节点位宽——用户手绘图中
  前端默认 `bitwidth: 8` 的 rotate/permute 节点不会被新逻辑报错。
- 手绘图里 modadd 节点若沿用默认 `bitwidth: 8` 且与字宽不符：从"静默生成错误模型"
  变为"启动即 `ValueError`"（预期行为，错误可见可修）。
- `call(strict=False)` 对未注册节点行为与现状一致，不破坏 `constant` 等非算子节点。
