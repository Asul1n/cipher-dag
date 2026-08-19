# STP 线性分析 `modadd` 算子重写设计

日期：2026-08-19
状态：待评审
范围：后端 `stp/linear` 命名空间下的 `modadd` 线性算子、求解器 max_weight 推导、线性算子测试

## 1. 背景与问题

平台线性分析（`StpLinearAnalyzer` + `OperatorRegistry` 的 `stp/linear` 算子）中的
`modadd` 算子当前是占位近似（`backend/app/services/operators/stp/stp_linear/nonlinear.py`）：

```python
ASSERT({z} = BVXOR(x, y));   # 掩码关系：只保留 XOR 部分
ASSERT(weight = 0hex0008);   # 权重：常量 width//2
```

对照正确实现（`chacha_lin(1).py`，经 STP 2.3.3 实测可解）存在三处错误：

1. **掩码关系错误**：模加线性近似不是 `γ = α ⊕ β` 的硬等式。正确的进位感知模型
   需要每个加法引入进位向量 `s`，用逐位进位不等式约束 `(α, β, γ, s)`。
2. **权重恒定**：`weight = width//2` 与掩码无关。导致 `total_weight` 对固定图是常量，
   `_run_optimal_search` 只在满权重处 SAT，"最优搜索"与上报的 `total_bias = 2^-w` 失真。
3. **精确路径不存在**：`_apply_precise_modadd_approx` 是 TODO，直接回退简化版。

### 参考模型的正确结构（`chacha_lin(1).py:14-63`）

- 进位向量 `s`：`BITVECTOR(width+1)`（32 位字 → 33 位）。
- 对每一位 `i ∈ [0, width)`：8 条 `BVGE`/`BVLE` 不等式，逐位关联
  `x[i]`, `y[i]`, `z[i]`, `s[i]`, `s[i+1]`（`BVPLUS(3, 0bin00@...)` 单比特和）。
- 最高位进位固定：`ASSERT(s[width] = 0bin0)`。
- 线性相关权重 = 活跃进位位数：`weight = Σ_{j=1}^{width-1} s[j]`（跳过第 0 位与最高位）。
- 权重随掩码变化 → 不同 trail 权重不同，最优搜索有意义。

## 2. 设计决策（已与用户确认）

| 决策点 | 结论 |
|---|---|
| 建模路线 | **标准正确模型**：重写 modadd 为进位感知模型，XOR/rotate 保持精确，单输出图模型不变，前端/schema 零改动 |
| sbox 线性占位 | **延后**：本次不修，加 TODO 注释；LAT 数组 + `SboxPresets` 管道另起子任务 |
| 求解器 max_weight | **顺带修复**：`_compute_max_weight` 识别动态权重，按 BVPLUS 项数估算上界 |
| ChaCha 验证 payload | 不开（用户选择）；验证用更新后的单测 + 手动 STP 最小用例 |

## 3. 改动清单

### 3.1 `backend/app/services/operators/stp/stp_linear/nonlinear.py`

**重写 `handle_stp_linear_modadd`**，替换 `_apply_simple_modadd_approx` / `_apply_precise_modadd_approx`：

```python
@OperatorRegistry.register("modadd", namespace="stp/linear", min_srcs=2)
def handle_stp_linear_modadd(backend, dst, srcs, props):
    x_var, y_var = srcs[0], srcs[1]
    z_var = dst
    width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))

    s_var = f"carry_{z_var}"
    backend.ensure_declaration(s_var, width + 1)

    for i in range(width):            # 移植参考 chacha_lin(1).py:18-56（参数 s,x,y,z 即该处 s,In1,In2,Out）
        # 记 a=s_var[i+1], b=x_var[i], c=y_var[i], d=z_var[i], e=s_var[i]
        # 8 条不等式逐位关联 (x,y,z,s)；单比特经 0bin00@ 扩到 3 位后做 BVPLUS
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{y_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}]), "
            f"BVPLUS(3, 0bin00@{z_var}[{i}:{i}], 0bin00@{x_var}[{i}:{i}])));")                       # s[i+1]+y[i]+s[i] >= z[i]+x[i]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{z_var}[{i}:{i}], 0bin00@{x_var}[{i}:{i}]), "
            f"BVPLUS(3, 0bin00@{y_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}])));")                       # s[i+1]+z[i]+x[i] >= y[i]+s[i]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{z_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}]), "
            f"BVPLUS(3, 0bin00@{x_var}[{i}:{i}], 0bin00@{y_var}[{i}:{i}])));")                       # s[i+1]+z[i]+s[i] >= x[i]+y[i]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{x_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}]), "
            f"BVPLUS(3, 0bin00@{z_var}[{i}:{i}], 0bin00@{y_var}[{i}:{i}])));")                       # s[i+1]+x[i]+s[i] >= z[i]+y[i]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{z_var}[{i}:{i}], 0bin00@{y_var}[{i}:{i}]), "
            f"BVPLUS(3, 0bin00@{x_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}])));")                       # s[i+1]+z[i]+y[i] >= x[i]+s[i]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{x_var}[{i}:{i}], 0bin00@{y_var}[{i}:{i}]), "
            f"BVPLUS(3, 0bin00@{z_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}])));")                       # s[i+1]+x[i]+y[i] >= z[i]+s[i]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{z_var}[{i}:{i}], 0bin00@{x_var}[{i}:{i}], 0bin00@{y_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}]), "
            f"0bin00@{s_var}[{i+1}:{i+1}]));")                                                       # z[i]+x[i]+y[i]+s[i] >= s[i+1]
        backend.constraints.append(
            f"ASSERT(BVLE(BVPLUS(3, 0bin00@{s_var}[{i+1}:{i+1}], 0bin00@{z_var}[{i}:{i}], 0bin00@{x_var}[{i}:{i}], 0bin00@{y_var}[{i}:{i}], 0bin00@{s_var}[{i}:{i}]), 0bin100));")
                                                                                                     # s[i+1]+z[i]+x[i]+y[i]+s[i] <= 4

    backend.constraints.append(f"ASSERT({s_var}[{width}:{width}] = 0bin0);")

    weight_var = f"weight_{z_var}"
    backend.ensure_declaration(weight_var, 16)
    terms = [f"0bin{'0'*15}@{s_var}[{j}:{j}]" for j in range(1, width)]
    if terms:
        backend.constraints.append(f"ASSERT({weight_var} = BVPLUS(16, {', '.join(terms)}));")
    else:
        backend.constraints.append(f"ASSERT({weight_var} = 0hex0000);")
    backend.weight_vars.append(weight_var)
```

要点：
- **删除** `ASSERT(z = BVXOR(x, y))`。
- **删除** `_apply_simple_modadd_approx`、`_apply_precise_modadd_approx`；`use_simple_approx` prop 废弃（读取时忽略）。
- 权重变量名 `weight_{z_var}` 与 `_compute_max_weight` 的 `weight_\w+` 正则兼容。
- 进位变量经 `backend.ensure_declaration` 声明，进入 `backend.declarations`，由分析器
  `after_parse` 写入 CVC（`stp_linear_analyzer.py:234`）。

### 3.2 `backend/app/services/operators/stp/stp_linear/nonlinear.py` — sbox

在 `handle_stp_linear_sbox` 的"简化模型"注释处补 TODO：

```
# TODO: 线性 S-box 需按 LAT 建模（array LS : ARRAY BITVECTOR(2*m) OF BITVECTOR(16)，
#       全量填充 weight+1 / 0 + 切片）。数据源：SboxPresets.get(preset_name)。
#       本次延后，另起子任务。
```

不改现有行为。

### 3.3 `backend/app/services/solvers/stp_solver.py` — `_compute_max_weight`

动态权重（`ASSERT(weight_x = BVPLUS(16, ...))`）当前匹配不到常量正则 → 推导 0 → 回退
默认 128。改为：除常量外，再识别 `ASSERT(weight_\w+ = BVPLUS(16, <terms>))`，用
`terms` 数量作为该权重变量的最大可能值（每个 term 是单个进位位 `0bin...@carry[j]`，
最多和为 term 数）。总上界 = 各变量上界之和。

```python
const_re = re.compile(r'ASSERT\(\s*weight_\w+\s*=\s*(0(?:x|hex|bin)?[0-9A-Fa-f]+)\s*\);')
bvplus_re = re.compile(r'ASSERT\(\s*weight_\w+\s*=\s*BVPLUS\(\s*16\s*,\s*([^)]+)\)\s*\);')
# 常量直接相加；BVPLUS 按逗号分隔的项数计（每项 ≤1）
```

### 3.4 `backend/tests/test_linear_operators.py`

- **重写 `test_modadd_simple_approx`** → `test_modadd_carry_model`：断言
  - 声明了 `carry_*`（`BITVECTOR(width+1)`）。
  - 存在 `BVGE`/`BVLE` 进位不等式（非 `BVXOR` 等式）。
  - 有 `ASSERT(carry_*[width:width] = 0bin0)`。
  - 权重是 `BVPLUS(16, ...)` 动态表达式，**不是**常量 `0hex0008`。
  - `weight_vars` 长度 1。
- **新增 `test_modadd_weight_bits_mapped`**：8 位 modadd，权重 BVPLUS 的项来自
  `carry_*[1:1]`..`carry_*[7:7]`（不含第 0 位与第 8 位）。
- **保留** rotate / plain-var 测试不变。

## 4. 不做的（YAGNI）

- 不引入 XOR/ADD 分裂、边 `port` 标注、schema/前端改动。
- 不修 sbox LAT（延后）。
- 不改 `total_weight` 位宽（16 位保持与求解器 `0hex{w:04x}` 注入一致）。
- 不加 ChaCha payload 测试。

## 5. 验证

1. `pytest tests/test_linear_operators.py tests/test_stp_linear_analyzer.py` 全绿。
2. 手动 STP 最小用例：8 位 modadd，固定输入掩码 a、b，生成 CVC 并求解，
   确认可解且权重 = `popcount(carry[1..7])`；改变掩码后权重随之变化（证明动态性）。
3. Speck-32 端到端回归：`total_weight` 不再是常量，optimal 搜索能找到小于
   满权重的解（人工检查生成 CVC 即可，不跑完整求解）。
