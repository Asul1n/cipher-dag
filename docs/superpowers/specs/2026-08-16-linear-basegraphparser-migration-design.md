# Linear 分析迁移到 BaseGraphParser 设计

日期：2026-08-16
状态：已确认（方案 A）
分支：feature/milp-auto-search

## 背景与问题

平台本质是「前端图语言 → 后端按图解析」的图驱动架构。差分分析（`StpDiffAnalyzer`）已迁移到图感知的 `BaseGraphParser` 并正常工作；而线性分析（`StpLinearAnalyzer`）仍继承旧的 `BaseAnalyzer`，且自己手搓解析循环，导致**一直报错**。

端到端排查（LEA-128 真实 roundFunction payload）确认 4 个独立 bug：

| # | 严重度 | 位置 | 问题 |
|---|--------|------|------|
| 1 | 🔴 启动级 | `api/linear_router.py:8` | 导入 `services.analyzer.stp_linear_analyzer`（单数旧路径，目录已删），`ModuleNotFoundError`，**整个后端启动即崩溃** |
| 2 | 🔴 求解报错 | `analyzers/stp_linear_analyzer.py:368` | 初始非零约束用 `!=`，STP CVC 格式不识别（须用 `/=`），触发 `CVC syntax error` |
| 3 | 🔴 语义 | `stp_linear_analyzer.py` parse() + 算子层 | 输出掩码永不闭合：`stp/linear` 无 `plain-var` 算子，且 parse() 跳过 output 节点，`output1_r1` 悬空 |
| 4 | 🔴 语义 | `stp_linear_analyzer.py` parse() | 轮间从不连接：缺 `input{b}_r{r+1} = output{b}_r{r}`，多轮线性迹断开 |

其中 Bug 3、4 的根子是同源的：linear 用 ad-hoc 的 parse 循环，而非 `BaseGraphParser` 的 `emit_node` + `link_rounds` 钩子结构。

## 目标

将 `StpLinearAnalyzer` 迁移到 `BaseGraphParser`，结构完全对齐已被验证的 `StpDiffAnalyzer` 模式，一次性消除上述 4 个 bug，使 linear 与 diff 共享同一套图驱动解析抽象。

## 设计

### 1. 架构

```
StpLinearAnalyzer(BaseGraphParser)        ← 继承替换（原 BaseAnalyzer）
├── __init__   super().__init__(payload)  → 自动构建 adj/reverse_adj/in_degree/name→id/拓扑序
│   ├── _build_io_index()   从 diff 复制：name 数字排序 + plain-var I/O 识别
│   ├── _build_node_meta()  从 diff 复制：按拓扑序分配 input/output/key/intermediate
│   ├── config = CipherConfig(block_size, rounds, branch_number, nonlinear_type='add', ...)
│   ├── backend = StpBackendContext(config=config, vm=StpLinearVM(config))   ← 算子运行时
│   └── user_constraints / _declared_vars:set / stp_declarations:list
├── before_parse()   设置 backend.round_num，追加轮起始注释（照抄 diff）
├── emit_node()      dst/src 变量解析 + OperatorRegistry.get_handler(node_type, "stp/linear")
│   │                输出 plain-var 节点这次会命中新注册的算子（修复 Bug 3）
│   └── sbox 特判 → 复用现有 _handle_sbox_node_linear 逻辑
├── link_rounds(r)   ASSERT(input{b}_r{r+1} = output{b}_r{r}) 按分支 b 连接（修复 Bug 4）
├── after_parse()    用户约束 + 初始非零约束(/= 写法，修复 Bug 2) + BVPLUS 权重累加 + 写文件
└── get_var() / ensure_declaration() / apply_constraints() / _resolve_constraint_var()
    / _build_constraint_statements()    与 diff 逐行一致，变量命名保持不变
```

### 2. 算子层改动（一处）

在 `services/operators/stp/stp_linear/linear.py` 注册 `plain-var`（镜像 `stp/dif` 的 `handle_plain_var`）：

```python
@OperatorRegistry.register("plain-var", namespace="stp/linear", min_srcs=0)
def handle_stp_linear_plain_var(backend, dst, srcs, props):
    if srcs:
        backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")
```

这是 diff 能闭合输出、linear 不能的关键差异。

### 3. 路由修复（一行）

`api/linear_router.py:8`：
```python
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer   # 复数
```

### 4. 保持不变

- `linear_router` 调用接口：`set_user_constraints(constraints)`、`parse()` 返回 `{"cvc", "weights", "file_path"}`
- 线性权重语义：算子向 `backend.weight_vars` 追加 `weight_<var>`，`after_parse` 生成
  `total_weight : BITVECTOR(32)` + `ASSERT(total_weight = BVPLUS(32, ...))`
- 变量命名：`input{idx}_r{r}` / `output{idx}_r{r}` / `v_{type}_{sanitized}_r{r}`（与现状一致，CVC 兼容）
- `StpLinearVM` 保留（传给 backend 保持接口兼容；`test_stp_linear_vm.py` 不受影响）
- 求解器最优搜索依赖外部 `ASSERT(total_weight = <w>)` 迭代驱动，linear 不额外加 BVLE（现状即如此，非 bug）

## 文件清单

| 文件 | 动作 |
|------|------|
| `backend/app/api/linear_router.py` | 改导入路径（Bug 1） |
| `backend/app/services/analyzers/stp_linear_analyzer.py` | 重写为 BaseGraphParser 子类（Bug 2/3/4） |
| `backend/app/services/operators/stp/stp_linear/linear.py` | 注册 `plain-var` 算子（Bug 3） |
| `backend/tests/test_stp_linear_analyzer.py` | 更新过时测试（旧接口 `input_mask_*` / `_declare_round_variables`） |

## 验证

1. 端到端复现脚本（LEA-128 真实 payload）：
   - `parse()` 不抛异常，生成 CVC
   - CVC 必须包含 `ASSERT(output1_r1 = v_...)`（输出闭合）
   - CVC 必须包含 `ASSERT(input1_r2 = output1_r1)`（轮间连接）
   - 初始非零约束必须用 `/=` 或 `NOT(... AND ...)` 写法
2. `/usr/local/bin/stp <cvc>` 能正常求解并吐出反例（无 syntax error）
3. `backend` 启动正常：`python -c "from main import app"` 通过
4. 现有 diff 链路不受影响（回归确认）
