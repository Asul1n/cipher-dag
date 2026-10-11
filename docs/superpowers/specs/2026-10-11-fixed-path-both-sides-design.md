# 固定路径「固定哪端」设计：一端或两端可选，差分/线性共用一份注入实现

日期：2026-10-11
状态：待评审
范围：后端固定路径分析（差分 + 线性）的注入/校验/枚举去重，前端固定模式面板与结果面板。

## 1. 背景与问题

现状：`inputDiff` 必填、`outputDiff` 可选（留空 = 输出自由）。即只能"固定输入，输出可再固定"，
无法只固定输出。

1. **语义受限**。问不出"哪些输入能到达这个输出差分/掩码"——而 Niu 2022 那类
   "任意输出线性掩码"的分析正需要这个方向（给定输出掩码，反查输入与最省路径）。
2. **信息藏在字段的有无里**。"固定哪端"这件事隐含在"哪个字段非空"中，而注入、校验、
   枚举去重键三处都写死在输入侧：`_apply_fixed_path_constraints` 先注入输入再可选注入输出、
   分支数校验只对输入强制、"只固定输入"分支的枚举去重键写死为 `input{b}_r1`。
3. **注入实现被复制了两份**。`stp_diff_analyzer._apply_fixed_path_constraints` 与
   `stp_linear_analyzer._apply_fixed_path_constraints` 用 `difflib` 逐行比对确认**逐字符相同**，
   只差日志里的"差分/掩码"一词；两个分支配额归一化函数（`_normalize_branch_diff` /
   `_normalize_branch_mask`）同样如此。而"固定"的语义是域无关的：**给某一端每个分支写一句
   `ASSERT(var = 0hex<值>)`**，两侧变量命名（`input{b}_r1` / `output{b}_r{round_num}`）与取图上下文的
   方式完全一致。

## 2. 设计决策（已与用户逐项确认）

| 决策 | 选择 |
|---|---|
| 只固定输出时的能力 | 与输入侧**完全对称**：`enumerate` + `optimal` 都支持 |
| 前端控件 | 单选「固定哪端」：输入 / 输出 / 两端；默认**两端**（= 现有默认 `fixOutput: true`） |
| 枚举去重键 | 一并参数化为"**自由端**"，接受只固定输入模式的既有行为变更（见 3.5） |
| 注入实现 | **只写一份**，差分与线性共用（域相关部分只有日志措辞） |

## 3. 后端设计

### 3.1 新增 `backend/app/services/analyzers/fixed_sides.py`

**为什么放在 `analyzers/` 而不是 `services/fixed_path/`**：`services/fixed_path/__init__.py`
在模块级 import 两个 handler，handler 又 import 分析器；若把共享模块放进 `fixed_path/` 而让分析器
import 它，就会形成循环导入（已实测：`import services.fixed_path` 会连带拉起两个分析器模块）。
放在 `analyzers/` 下，分析器与 handler 都能导入且无环。

```python
class Side(str, Enum):
    INPUT = 'input'
    OUTPUT = 'output'

def resolve_fixed_sides(input_value, output_value, *, kind: str = '差分') -> tuple[Side, ...]:
    """哪端给了值就固定哪端（一端或两端均可）；两端都没给 → ValueError。"""

def dedupe_side(fixed: tuple[Side, ...]) -> str:
    """枚举去重键 = 自由的那一端。

    规则：仅固定输入 → 'output'；其余（仅固定输出、或自动搜索的两端全自由）→ 'input'。
    两端都固定时不应调用（该情形走 run_fixed_path），实现上返回 'input' 以保证函数全定义。
    """

def side_var(side: Side, branch: int, round_num: int) -> str:
    """input{b}_r1 / output{b}_r{round_num}"""

def normalize_branch_values(value, width_hex: int, block_size: int) -> list[str]:
    """归一化某一端的值为逐分支十六进制串（list → 逐项；字符串 → 按分支位宽切分）。"""

class FixedSidesMixin:
    """固定 = 给某端每个分支写一句 ASSERT(var = 0hex<值>)。差分/线性同此一份实现。"""
    _fixed_noun = '差分'     # 子类覆盖为 '掩码'，只影响日志与报错措辞
    _fixed_path = None

    def _apply_fixed_path_constraints(self) -> None: ...
```

要点：

- **方法名 `_apply_fixed_path_constraints` 保持不变**。`tests/unit/test_fixed_path_analyzer.py`
  有 5 处直接调用它，且断言依赖报错文案含"输入差分分支数"——`_fixed_noun` 保住措辞，那批测试
  应**原样通过**，正好作为本次重构的回归网。
- mixin 自带 `_fixed_path = None` 类属性默认值，保证"未设置固定路径时注入为 no-op"。
- 归一化合并为一个函数；两个 private 方法删除，调用点改指共享函数。

### 3.2 两个分析器

`StpDiffAnalyzer(FixedSidesMixin, BaseGraphParser)`、`StpLinearAnalyzer(FixedSidesMixin, BaseGraphParser)`：

- 各自删除重复的 `_apply_fixed_path_constraints` 与归一化方法
- 线性侧只多一行 `_fixed_noun = '掩码'`
- `set_fixed_path(input_mode, input_value, output_value)` 内部调 `resolve_fixed_sides` 提前报错，
  并把 `_fixed_sides` 存进 `_fixed_path`（供 handler 读取，避免两处各推一遍）
- `after_parse` 中的调用点不变

### 3.3 求解器 `stp_solver.py`

```python
def _run_all_sat(self, cvc: str, limit: int, max_w: int = 0, dedupe: str = 'input')
```

第一趟阻断的变量由 `dedupe` 决定：`'input'` → 现有 `input{b}_r1`；`'output'` → 新增
`output{b}_r{最大轮}`（最大轮从 CVC 声明里自动取，不额外传 `round_num`）。第二趟（全变量阻断
补齐内部变体）不变。

> 前提已实测：差分与线性的 CVC **都声明了** `output{b}_r{k}`（k = 1..round_num），
> 故输出侧去重变量总是存在，不需要回退分支。

- **默认 `'input'`** → `search_registry.search_all_sat`（自动搜索模式）不传该参数，语义与行为不变。
- `last_all_sat_truncated` 截断标记逻辑不变。

### 3.4 两个 handler（`fixed_path/differential_stp.py`、`linear_stp.py`）

- `sides = resolve_fixed_sides(input_diff, output_diff)` 取代原先的"inputDiff 必填"抛错
  （报错文案升级为"至少需要固定一端：输入或输出"）
- 路由：`len(sides) == 2` → `run_fixed_path()`（阻断中间变量）；
  仅固定一端 → `_run_all_sat(..., dedupe=dedupe_side(sides))`
- `optimal` 分支不改（扫描 `total_weight`，与固定哪端无关）
- 结果新增 `input_fixed: bool`（`output_fixed` 已在）；`weight_threshold` 的注释从
  "仅『只固定输入 + 枚举』"改为"仅『只固定一端 + 枚举』"

### 3.5 行为变更：只固定输入模式的枚举去重键

第一趟去重键由**输入**（被固定 → 阻断即 UNSAT，退化为"每档权重 1 条"）改为**输出**（自由端）。

| 场景 | 输入固定 | 去重键 | 变化 |
|---|---|---|---|
| 自动搜索（都不固定） | 否 | input | 不变 |
| 只固定输入 | 是 | **output** | **变更**：由"每档 1 条 + 第二趟补齐"变为"每个输出差分一条代表" |
| 只固定输出（新增） | 否 | input | — |

变更后三方语义统一为"探索自由端的多样性"，与各模式文档里既有的表述一致
（`test_fixed_path_input_only.py` 的 docstring 本就写着"探索输出差分分布"）。

连带清理：`test_fixed_path_input_only.py::test_input_only_enumerates_trails_from_that_input`
的注释称"枚举不按权重排序…实测权重 ~44 起"，这与同文件的 `weights_sorted is True` 断言及
阈值用例本就矛盾（系提交 865d2f5 之前遗留），本次一并改正。

## 4. 前端设计

### 4.1 store（`useAnalysisStore.ts`）

`fixedParams.fixOutput: boolean` → `fixedParams.fixedSide: 'input' | 'output' | 'both'`，默认 `'both'`。

### 4.2 固定模式面板（`views/analysis-modes/FixedModePanel.vue`）

- 一个 `el-radio-group`「固定哪端：输入 / 输出 / 两端」
- 未被固定的一侧整块 `disabled`（输入区/输出区，branch 与 state 两种输入模式都要处理）
- 提示语随选择变化（"只固定输出 → 枚举能到达该输出的输入差分，每个输入差分出一条代表"）
- 提交（`buildFixedPath`）：**只把被固定端的字段放进 payload**（`inputDiff` / `outputDiff` 各自可选）。
  后端 `CipherRequest` 不声明这两个字段（透传），故无需改 schema；仅 `FixedPathParams` 的
  `inputDiff` 改为可选
- 原「输出固定」开关与其联动逻辑删除

### 4.3 结果面板（`differential/ResultsPanel.vue`、`linear/LinearResultPanel.vue`）

- 判定从 `output_fixed === false` 改为 `!(input_fixed && output_fixed)`（旧结果无 `input_fixed`
  → 视为已固定，保持原样）
- 文案按自由端区分："未固定输出差分/掩码" / "未固定输入差分/掩码"，并说明统计值只是
  「已枚举轨迹的概率和/相关和」，不是真实值
- 线性侧的相关度提示与既有的"线性相关度必须**带符号**相加（Σc，而非 Σ|c|）"提示并存：
  两者独立——一个讲"求和范围不全"，一个讲"求和方式要带符号"

## 5. 数据流

```
前端单选 fixedSide
  → payload 只含被固定端（inputDiff / outputDiff）
  → handler: resolve_fixed_sides → (input,) | (output,) | (input, output)
      ├ 两端 → run_fixed_path()           阻断中间变量，枚举全部轨迹（顺序任意）
      ├ 仅一端 → _run_all_sat(dedupe=自由端)  按权重升序，自由端每值一条代表，第二趟补齐
      └ optimal → _run_optimal_search()    扫描 total_weight，与固定端无关
  → 结果: solutions + input_fixed/output_fixed + weights_sorted/truncated/weight_threshold
  → 前端: 单端固定 → 出"统计值仅为已枚举轨迹之和"提示；两端固定 → 不出
```

## 6. 测试策略

**后端（新增）**

- `resolve_fixed_sides`：只给输入 / 只给输出 / 两端 / 两端都不给（`ValueError`）
- 共享注入的**同形性**：同一组值与图上下文下，差分与线性分析器产出的断言语句**完全一致**
  （把"只写一份实现"钉住；两侧措辞差异只允许出现在日志里）
- 只固定输出（差分，Speck-32 4 轮）：每条解的 `output{b}_r4` 等于给定值、输入互异、权重升序
- 只固定输出（线性，Speck-32 4 轮掩码）：同上，且 `Σc` 与 `Σ|c|` 都可用
- 只固定输出 + `optimal`：最小权重及其对应输入
- 只固定输出 + 权重阈值：返回权重全部 ≤ 阈值且升序
- 三种固定组合下 `input_fixed` / `output_fixed` 的取值
- `_run_all_sat(dedupe='output')` 的直接单测

**后端（回归，必须全绿）**

- `tests/unit/test_fixed_path_analyzer.py`（5 处直接调用注入方法 + 文案断言）
- `tests/test_all_sat_diversity.py` / `test_all_sat_ordered.py`（自动搜索仍按输入去重）
- `tests/test_fixed_path_input_only.py`（只固定输入；注释更新后语义不变）
- `tests/test_stp_linear_analyzer.py` / `test_linear_op_generic.py`（线性注入重构）

**前端（新增）**

- 单选切换 → `buildFixedPath` 产出的 payload 只含被固定端
- 只固定输出时输入区 disabled（branch 与 state 两种模式）
- 单端固定 → 结果面板出现"已枚举轨迹之和"提示；两端固定 → 不出现

## 7. 明确不做

- 不新增 payload 字段表达"固定哪端"：由 `inputDiff` / `outputDiff` 的有无驱动，后端零 schema 改动
- 不新增 `fixedStrategy='reverse'` 之类的策略值：会与 `enumerate/optimal` 正交组合爆炸（3×3）
- 不支持"两端都不固定"：全局搜索已由自动搜索模式（`search_registry`）覆盖
- 不改 `optimal` 的搜索实现（线性扫描 / 二分的取舍与本次无关）
- 不动 MILP 等后续引擎的扩展位

## 附录：验收用真实数据（本次实测）

只固定输出（无输入约束，打补丁注入输出约束后跑现有枚举路径）：

| 域 | 固定值 | 轮数 | 结果 | 耗时 |
|---|---|---|---|---|
| 差分 | 输出差分 (8000, 840A) | 4 | 20 条，权重 5→11 升序，20 个**互异**输入差分，输出全 = 固定值 | 0.79s |
| 线性 | 输出掩码 (5820, 4020) | 4 | 15 条，权重全 = 5，15 个互异输入掩码 | 1.60s |

线性该组的聚合（同时验证带符号求和）：`Σc = +2^-5.00`、`Σ|c| = 2^-1.09`
（15 条同权重轨迹正负相消，只剩净 1 条）；`optimal` = 权重 5，对应输入 (81E0, 2102)。

对照的**两端固定**基准（Speck-32 4 轮、(0008,0008)→(5820,4020)、60 条）：
`Σc = +2^-23.80`、`Σ|c| = 2^-20.61`（相差 9.1 倍）——单端固定时这些数值只是"已枚举轨迹之和"，
故 4.3 的提示是必需的。
