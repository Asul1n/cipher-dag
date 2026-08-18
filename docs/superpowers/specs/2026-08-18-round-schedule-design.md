# 多轮函数调度设计（Round Schedule）

**日期**: 2026-08-18
**状态**: 设计阶段
**作者**: Claude
**版本**: 1.0

---

## 1. 概述

### 1.1 背景

CryptoPlatform 的分析模型把密码算法建模为：**一个轮函数图 `roundFunction` 重复 `roundNum` 次**（可选的 `isLastRoundDifferent`/`lastRoundFunction` 字段虽已在 schema 中定义，但前后端从未实现）。分析器 `BaseGraphParser.parse()` 每轮解析同一份节点/边图，轮与轮之间用 `link_rounds(r)` 按分支号连接。

这一假设无法表达**轮函数会变**的密码算法。以 BALLET 为例：偶数轮与奇数轮的图结构不同（偶数轮对 b、c 加密钥并更新 a、d；奇数轮反之），且最后一轮无线性置换。这类"少数几个轮函数按固定周期交替 + 特殊末轮"的形态，正是本设计的范围。

### 1.2 目标

让平台支持**固定周期交替**的轮函数调度：

1. **数据模型**：`CipherRequest` 支持多轮函数集 + 周期索引 + 末轮覆盖，旧请求零改动。
2. **分析器引擎**：`BaseGraphParser` 按轮从图池中选择轮函数图，跨图按分支号连接轮间状态。
3. **作者侧**：复用已有轮函数库，用户把库条目排成周期序列 + 选末轮，导出为自包含分析载荷。
4. **落地已有字段**：把 `isLastRoundDifferent`/`lastRoundFunction` 从"只定义未实现"变为真正生效。

### 1.3 范围

- **分析模式**：首期只覆盖 `BaseGraphParser` 路径——差分（`StpDiffAnalyzer`）、线性（`StpLinearAnalyzer`）、统一差分（`UnifiedDiffAnalyzer`）；固定路径分析（`Fixed*StpHandler`）因包装在 graph parser 之上而间接受益。
- **不在首期**：零相关（`StpZeroCorrelationAnalyzer`）、不可能（`StpImpossibleAnalyzer`）等旧 `BaseAnalyzer` 路径；DLCT（`dlct/` 独立路径）；S-box 分析。
- **形态**：固定周期交替（含末轮覆盖），不追求"每轮完全独立"。

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    前端（Vue 3 + X6）                        │
├─────────────────────────────────────────────────────────────┤
│ 轮函数库（已有）      轮函数调度编辑器（新增）                 │
│  - useRoundFunctionStore     - 槽位选库条目/当前画布          │
│  - 条目图（规范格式）         - 末轮开关 + 预览               │
│      │                          │ useRoundScheduleStore      │
│      └──── libraryGraphToAnalysisGraph()（新增转换器）──────┐ │
│                          useExportGraph（改：展开调度）      │ │
└───────────────────────────────────┬─────────────────────────┘ │
                                    │ REST /analyze/...          │
┌───────────────────────────────────▼─────────────────────────┐ │
│                     后端（FastAPI）                          │ │
├─────────────────────────────────────────────────────────────┤ │
│ schemas/algrithm_model.py（改）                              │ │
│   CipherRequest += roundFunctions / roundCycle               │ │
│   select_round_graph(r) 调度语义（model_validator）           │ │
│ services/analyzers/GraphParser.py（改）                      │ │
│   graph_pool 预构建 + round_schedule + _activate_graph        │ │
│   link_rounds 跨图分支连接                                   │ │
│ services/analyzers/stp_diff_analyzer.py（改）                │ │
│   io_index/node_meta 按图上下文构建；get_var 读激活图          │ │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 设计原则

1. **向后兼容**：`roundFunctions` 缺省时行为与现状逐字节一致，存量测试与分析请求不受影响。
2. **自包含请求**：分析载荷内嵌完整图数据（含 S-box 表），分析器与轮函数库存储解耦；库只是作者侧工具。
3. **快照语义**：调度槽位在选中库条目时深拷贝其图，之后改库条目不影响已配置的分析。
4. **预构建零成本切换**：图池与拓扑序在 `__init__` 预构建，轮间切换只做指针切换。

---

## 3. 数据模型

### 3.1 `CipherRequest` 扩展（增量，全部可选）

```python
class CipherRequest(BaseModel):
    basicParams: BasicParams
    roundFunction: RoundFunctionGraph                              # 保留：默认轮函数（兼容旧请求）
    roundFunctions: Optional[List[RoundFunctionGraph]] = None      # 新增：多轮函数集
    roundCycle:     Optional[List[int]] = None                     # 新增：周期索引
    isLastRoundDifferent: bool = False                             # 已有字段（本次真正落地）
    lastRoundFunction: Optional[RoundFunctionGraph] = None         # 已有字段（本次真正落地）
    mode: str
    modeParams: Optional[Dict[str, Any]] = None
```

### 3.2 调度语义 `roundSelector(r)`（1 起始）

```python
def select_round_graph(payload, r):            # r ∈ [1, roundNum]
    if not payload.roundFunctions:              # 旧请求 → 每轮同一张图
        return payload.roundFunction
    if payload.isLastRoundDifferent and r == payload.basicParams.roundNum:
        return payload.lastRoundFunction        # 末轮覆盖
    gi = payload.roundCycle[(r - 1) % len(payload.roundCycle)]   # 周期取模
    return payload.roundFunctions[gi]
```

### 3.3 BALLET 实例

`roundFunctions=[偶数轮图, 奇数轮图]`、`roundCycle=[0,1]`、`isLastRoundDifferent=True`、`lastRoundFunction=去置换的末轮图`。

第 1/3/5… 轮用偶数轮图，第 2/4/6… 轮用奇数轮图，最后一轮用末轮图。

### 3.4 要点

- **周期长度自由**：`roundCycle` 长度任意（1 = 单图等价旧行为；2 = 交替；3+ = 任意周期）。
- **末轮可二选一**：`isLastRoundDifferent` 是可选机制，也可把置换直接折进周期图。
- **`roundNum == 1` + 末轮不同**：第 1 轮即末轮 → 直接用 `lastRoundFunction`，语义自洽。

---

## 4. 后端设计

### 4.1 图池（`BaseGraphParser`）

`__init__` 构建**图池**，每个不同的轮函数图一个上下文：

```
graph_pool[gi] = {
    nodes / name_to_id / adj / reverse_adj / in_degree,   # 按图构建一次
    topological_order,                                     # 预计算（含环检测）
    input_nodes[b] / output_nodes[b],                      # 分支号 → 节点
    node_meta,                                             # 角色：input/output/key/intermediate
}
```

- 默认（无 `roundFunctions`）→ 池里只有 1 个上下文，行为与今天完全一致。
- `io_index`/`node_meta` 计算逻辑从 `StpDiffAnalyzer` 上提（`StpLinearAnalyzer`/`UnifiedDiffAnalyzer` 命名相同，共用一套）。

### 4.2 轮调度表

`round_schedule: List[int]`，长度 = `roundNum`，`round_schedule[r-1]` = 第 r 轮用的图池下标。按 `roundSelector(r)` 语义**一次性预计算**。

### 4.3 解析循环

```python
def parse(self):
    for r in range(1, self.round_num + 1):
        self.current_round = r
        self._activate_graph(self.round_schedule[r - 1])   # 指针切换，无重建
        self.before_parse()
        for node_id in self._active_order:
            self.emit_node(node_id, ...)                   # 逻辑不变
        if r < self.round_num:
            self.link_rounds(r)                            # 跨图连接
    return self.after_parse(order)                          # order = 末轮拓扑序（现状基本不使用）
```

`_activate_graph(gi)` 只切换 `self.nodes/adj/in_degree/order/node_meta` 指针，图结构与拓扑序在 `__init__` 预构建。

### 4.4 跨图轮间连接

```
第 r 轮   输出分支 b ← graph_pool[schedule[r-1]].output_nodes[b]
第 r+1 轮 输入分支 b ← graph_pool[schedule[r]].input_nodes[b]
ASSERT(input{b}_r{r+1} = output{b}_r{r})
```

**不变量**：所有轮函数图输入/输出分支数都 = `branchNum`，分支宽度一致（第 5 节校验保证）。

### 4.5 子类影响

| 组件 | 影响 |
|---|---|
| `get_var(node_id, r)` | 接口不变；内部读**当前激活图**的 `node_meta` |
| `emit_node` | **零改动** |
| `link_rounds` | 子类实现更新为跨图版；基类提供默认通用实现 |
| `before_parse`/`after_parse` | 零改动 |
| `_declared_vars` 声明注册表 | **全局跨轮保留**（CVC 每个变量只声明一次） |
| `vm.build_variable_pool` | 子类 `__init__` 池构建改为按图上下文（或确认已被 `get_var`/声明注册表取代） |

### 4.6 key-var 不变

key 节点 `get_var` 返回 None、不生成约束——每轮密钥隐式自由，与现状对密钥的处理一致。

---

## 5. 校验与错误处理

### 5.1 Schema 层（Pydantic `model_validator` → 422）

| 规则 | 错误 |
|---|---|
| `roundFunctions`/`roundCycle` 同存同缺 | "roundFunctions 与 roundCycle 必须同时提供" |
| `roundCycle` 非空且索引 ∈ `[0, len(roundFunctions))` | "roundCycle 索引越界" |
| `isLastRoundDifferent=True` ⇒ `lastRoundFunction` 必填 | "末轮不同时必须提供 lastRoundFunction" |
| 末轮图与周期图都解析为非空图 | "轮函数图缺少输入/输出节点" |

### 5.2 分析器层（图池构建完、解析前）

1. **分支数一致**：所有图的输入分支数 = 输出分支数 = `branchNum`。
2. **分支宽度一致**：每张图 plain-var `bitwidth` 统一 = `blockSize // branchNum`。
3. 失败抛 `ValueError`（沿用现有分析器错误模式），由 router 转成明确错误消息。

### 5.3 明确失败原则

- 后端校验失败 → **不产生任何 CVC 文件**（错误在解析前抛出）。
- 前端任何失败都不污染画布状态。

---

## 6. 前端设计

### 6.1 图格式转换层（新模块）

库条目图（规范格式）→ 分析导出格式：

```
entry.graph（按ID: {id,name,type,x,y,props}）→ {id,name,type,ports,props}（按名称）
edge {source,target,sourcePort,targetPort}   → edge {source:name, target:name, ...}
        端口复用 generatePorts()（现有 portResolver）
```

转换器产出的节点/边形状与 `exportGraph()` 完全一致（节点含 `ports`/`props`，边含 `source`/`source_port`/`target`/`target_port`），后端 `CipherRequest` 无感知。

### 6.2 调度状态（新 Pinia store `useRoundScheduleStore`）

```
slots:    [{entryId?, name, graphSnapshot}]     // 周期槽位，选库条目时深拷贝快照
useLastRound: boolean
lastRoundSlot: {entryId?, name, graphSnapshot}?
preview(): [{round:1→A}, {round:2→B}, ...]      // 按 roundNum 循环展开 + 末轮标注
```

槽位来源：**库条目** 或 **"当前画布"**（导出时对画布跑现有 `exportGraph` 逻辑）。

### 6.3 调度编辑器 UI

轮函数库面板下新增"轮函数调度"区：周期槽下拉（库条目/当前画布）+ 末轮开关 + 末轮条目下拉 + 按 `roundNum` 循环展开的预览表。

- 下拉数据来自 `useRoundFunctionStore`（已有 fetchAll）。
- 分支/宽度与 `basicParams` 不一致 → 黄色警告（不阻断）。
- 周期槽数 > `roundNum` → 提示"部分槽位不会用到"。

### 6.4 导出集成（改 `useExportGraph`）

```
if (调度未配置)           → 现有载荷（单 roundFunction，向后兼容）
else:
  roundFunctions[i]  = 槽位 i 的图（画布→现有逻辑；库条目→转换器）
  roundCycle         = [0, 1, ...]   // 槽位下标
  isLastRoundDifferent = useLastRound
  lastRoundFunction  = 末轮槽图（转换器）
```

### 6.5 后端无改动

轮函数库 API 原样不动；调度是纯前端概念，导出时展开为 `CipherRequest` 载荷。

---

## 7. 测试

### 7.1 后端（pytest）

**`test_round_schedule.py`（调度语义）**
- `select_round_graph(payload, r)` 纯函数：周期取模、末轮覆盖、无 `roundFunctions` 向后兼容。
- schema 校验：同存同缺、索引越界、末轮必填。

**`test_multi_round_parser.py`（图池 + 跨轮）**
- 两图交替 roundNum=4 `roundCycle=[0,1]`：第 1/3 轮用图 A、第 2/4 轮用图 B。
- 跨图 `link_rounds`：`ASSERT(input{b}_r{r+1} = output{b}_r{r})` 在不同图之间正确连接。
- 末轮覆盖：roundNum=3 + `isLastRoundDifferent` → 第 3 轮用末轮图。
- 结构一致性校验：分支数/宽度不一致 → 明确报错。

**E2E（经 `StpDiffAnalyzer`/`StpLinearAnalyzer`）**
- BALLET 式小型交替例子（2 图、4 分支）→ 生成 CVC → 断言逐轮变量名、轮间 ASSERT、无命名冲突、CVC 语法合法。

**回归（看门）**：默认路径下**现有全部分析器测试原样通过**。

### 7.2 前端（vitest）

- 转换器：库规范图 → 分析形状（端口正确性、名称化边）。
- 导出：配置调度 → 载荷正确内嵌；未配置 → 与现状逐字段一致。
- 调度 store：增删槽、末轮开关、深拷贝快照。
- 预览：周期展开逻辑。

### 7.3 关键看门测试

> **"单图行为不变"**：默认 payload 跑完整分析链路，结果与改造前一致——后端回归 + 前端载荷对比双保险。

---

## 8. 非目标（Out of Scope）

- 不支持"每轮完全独立"（无周期模式）——YAGNI，当前范围为固定周期交替。
- 不改造旧 `BaseAnalyzer` 路径（零相关/不可能）、DLCT、S-box 分析。
- 不做密钥相关的轮函数选择（轮函数结构由密钥/tweak 决定）。
- 不做单图 + 轮次参数化表达式（表达不了 BALLET 这类结构差异）。
- 不改轮函数库 API 与存储格式。
