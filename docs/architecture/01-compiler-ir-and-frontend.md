# RFC-01：ARX DAG 编译器与前端 UI/UX 架构设计

> **状态**：Draft v2（已响应 Round-1 审核 P1-14、P1-15、P2-3、P2-4）  
> **对应里程碑**：M1（前端清债）+ M2（编译器重构）+ M3-6（UI 工作台升级）

---

## 1. ARX DAG 编译器架构

### 1.1 现存问题诊断

| 问题 | 代码现状 | 引发后果 |
|---|---|---|
| 两套基类打架 | `BaseAnalyzer` vs `BaseGraphParser` | 图解析逻辑重复维护 |
| 5 套分析器各自拼字符串 | `StpDiff` / `StpLinear` / `UnifiedDiff` / `StpImpossible` / `StpZeroCorr` | 后两套核心约束未写入 CVC；改算子需同步改多处 |
| 缺少编译期语义检查 | 无环检测报错、无端口/位宽推导 | 画布断线/环路直到 STP 语法报错才暴露 |
| 求解超时预算被绕过 | `FixedDifferentialStpHandler` 直接调内部方法 | `_deadline` 恒为 `None`，多轮枚举耗时失控 |

### 1.2 三段式编译管线

```mermaid
flowchart LR
    IN["CipherRequest<br/>(X6 DAG JSON + RoundSchedule)"]
    V["Pass 1: GraphValidator<br/>Kahn 拓扑排序 · 环检测<br/>端口入度检查 · 位宽推导"]
    L["Pass 2: Lowering<br/>按 RoundSchedule 多轮展开<br/>生成不可变 SSA ARX-IRProgram"]
    B["Pass 3: BoundaryPass<br/>注入 NonZero / FixedValue<br/>/ FixedBits / WeightUpper"]

    subgraph BACKENDS["Pass 4: ConstraintBackend Lowering"]
        SD["StpDiffBackend<br/>(Diff / Fixed / Impossible)"]
        SL["StpLinearBackend<br/>(Linear / Fixed / ZeroCorr)"]
        MD["MilpDiffBackend<br/>(PuLP / CBC)"]
    end

    subgraph SOLVERS["Pass 5: Unified Solver Execution"]
        STP["STPSolver(DeadlineContext)<br/>Single · BinaryOptimal · TwoPassAllSAT · Fixed"]
        MILP["MilpSolver(DeadlineContext)"]
    end

    IN --> V --> L --> B
    B --> SD & SL --> STP
    B --> MD --> MILP
```

### 1.3 统一原语清单（前端画布 / 编译器 IR / 后端算子三方严格对齐）

解决原架构中“前端 `nodeRegistry`、编译器 `OpKind`、后端 `dif_ops` 算子集合三方不一致”的问题，v1 规范原语清单唯一确定如下：

| `OpKind` | 前端节点类型 | 数据入度要求（过滤 `key-var` 后） | 差分域语义 | 线性域语义 |
|---|---|---|---|---|
| `PLAIN_IN` | `plain-var (mode=input)` | 0 | 轮输入差分变量 | 轮输入掩码变量 |
| `PLAIN_OUT` | `plain-var (mode=output)` | 1 | 轮输出差分变量 | 轮输出掩码变量 |
| `KEY` | `key-var` | 0 | 独立轮密钥假设下差分吸收为 0（不计入数据入度） | 单轮线性掩码传播仅改变符号（不改变幅值权重，校验时过滤） |
| `CONST` | `constant` | 0 | 常量异或/模加时差分视为 0（模加常量按零差分约束） | 同上，按确定性处理 |
| `XOR` | `xor` | ≥ 2（数据输入；若 `src` 仅含 1 数据输入 + 1 `key-var`/`constant`，等价直通） | 输出 = 各输入按位异或 | 分支掩码相等约束（分叉处满足异或守恒） |
| `MODADD` | `modadd` | = 2（两数据输入） | Lipmaa-Moriai 模加差分概率与权重 | Wallén/Schulte-Geers 模加线性相关与权重 |
| `ROTATE` | `rotate` | = 1 | 循环移位（`0 <= offset < width`） | 反向/同向位索引循环移位 |
| `SBOX` | `sbox` | = 1 | DDT 转移表约束（`width <= 12`，表长 = $2^{\text{width}}$） | LAT 转移表约束（`width <= 12`） |
| `PERMUTE` | `permute`（M2 扩展节点） | = 1 | 比特置换（表长 = `width` 且为 $0..\text{width}-1$ 双射） | 逆置换映射 |

> **显式边界**：v1 **暂不包含** `SPLIT` / `CONCAT` / `SHIFT` / `AND` / `OR`（避免在未实现前端画布组件前引入悬空 IR 算子）；若后续需要支持 Feistel 拆并字或 SIMON 按位与，作为独立 RFC 增补三端同步上线。

### 1.4 密钥调度与轮常量口径说明（`AlgorithmSpec`）

为了明确 SMT/MILP 路径与 Go SPECK32 引擎的口径边界：
- **通用 ARX 图分析（STP / MILP）**：默认采用对称密码自动化搜索标准的**独立随机轮密钥假设（Markov Cipher Assumption）**——图中的 `key-var` 节点代表独立轮密钥注入，无需在 SMT 中展开主密钥编排；若特定算法存在非对称轮结构（如末轮省略某步或轮常量改变结构），通过已有的 `roundFunctions[]` + `roundCycle` + `lastRoundFunction` 轮调度机制表达；
- **精确全枚举/密钥依赖分析（Go `compute-worker`）**：针对具体算法族（当前为 SPECK32/64）内置精确主密钥编排（`keygen.Keys22`），用于对 SMT 找出的特征做真实密钥下的 `keyed` 精确验证，两者在 UI 上明确标注「独立轮密钥（SMT 特征）」与「真实密钥编排（Go 精确验证）」。

### 1.5 编译期 5 条静态诊断规则（统一错误码）

```python
@dataclass(frozen=True)
class CompileDiagnostic:
    severity: Literal["error", "warning"]
    code: str                  # 与下表 E001..E005 严格一致
    message: str               # 人类可读中文说明
    node_id: str | None = None # 定位到前端 X6 节点 ID，前端直接标红高亮
    round_template: int = 0
```

| 诊断码 | 校验规则 |
|---|---|
| `E001_CYCLE` | Kahn 拓扑排序后 `len(order) < len(nodes)`，报告所有位于环上的节点 ID |
| `E002_IO_COUNT` | 每套轮函数模板的 `PLAIN_IN` 与 `PLAIN_OUT` 数量必须严格等于 `branch_num` 且跨模板一致 |
| `E003_ARITY` | 按 1.3 节入度规则校验（先识别 `KEY`/`CONST` 辅助输入，确保 `XOR`/`MODADD`/`ROTATE`/`SBOX`/`PERMUTE` 有效数据入度合法） |
| `E004_WIDTH_MISMATCH` | 沿拓扑序由输入位宽推导每条边位宽；任意多元算子（`XOR`/`MODADD`）的输入位宽必须严格相等 |
| `E005_ATTR_RANGE` | `ROTATE` 满足 `0 <= offset < width`；`SBOX` 满足 `2 <= width <= 12` 且表长 = `2^width`（防超大 S-Box 触发编译期 OOM）；`PERMUTE` 满足表长 = `width` 且无重复越界索引 |

### 1.6 真正不可变且可哈希的 SSA IR（`compiler/ir.py`）

修复首轮审核指出的“冻结 dataclass 持有可变 `dict`”问题，所有集合字段全部使用 `tuple`，保证整棵 `IRProgram` 真正不可变且可哈希（支持后续缓存与等价对比）：

```python
class OpKind(str, Enum):
    PLAIN_IN = "plain_in"
    PLAIN_OUT = "plain_out"
    KEY = "key"
    CONST = "const"
    XOR = "xor"
    MODADD = "modadd"
    ROTATE = "rotate"
    SBOX = "sbox"
    PERMUTE = "permute"


@dataclass(frozen=True)
class IRValue:
    name: str
    width: int
    round_idx: int
    source_node_id: str
    role: Literal["input", "output", "intermediate", "key", "const"]


@dataclass(frozen=True)
class IRNode:
    id: str
    op: OpKind
    round_idx: int
    inputs: Tuple[IRValue, ...]
    outputs: Tuple[IRValue, ...]
    # 不可变键值元组（有序），确保 IRNode 可哈希
    attrs: Tuple[Tuple[str, Any], ...] = ()
    source_node_id: str = ""


@dataclass(frozen=True)
class IRRound:
    round_idx: int
    template_index: int
    inputs: Tuple[IRValue, ...]
    outputs: Tuple[IRValue, ...]
    nodes: Tuple[IRNode, ...]


class BoundaryKind(str, Enum):
    NONZERO_INPUT = "nonzero_input"
    FIXED_VALUE = "fixed_value"
    FIXED_BITS = "fixed_bits"
    WEIGHT_UPPER = "weight_upper"


@dataclass(frozen=True)
class IRConstraint:
    kind: BoundaryKind
    targets: Tuple[IRValue, ...]
    hex_value: str | None = None
    # 不可变 (bit_pos, 0|1) 有序元组
    bit_map: Tuple[Tuple[int, int], ...] = ()
    bound: int | None = None


@dataclass(frozen=True)
class IRProgram:
    algorithm_name: str
    block_size: int
    branch_num: int
    word_width: int
    round_num: int
    rounds: Tuple[IRRound, ...]
    round_links: Tuple[Tuple[IRValue, IRValue], ...]
    constraints: Tuple[IRConstraint, ...]
    # 不可变嵌套元组：(("inputs", ("n1", "n2")), ("outputs", ("n5", "n6")))
    io_map: Tuple[Tuple[str, Tuple[str, ...]], ...]
```

### 1.7 五类分析统一复用 IR 与零相关数学前提

| 分析模式 | 边界注入 | Backend | 求解策略 | 数学判定 |
|---|---|---|---|---|
| 差分自动搜索 | `NONZERO_INPUT` + 可选 `WEIGHT_UPPER` | `StpDiff` / `MilpDiff` | `Single` / `Optimal(Binary)` / `TwoPassAllSAT` | `SAT` → 轨迹与权重 |
| 线性自动搜索 | `NONZERO_INPUT` + 可选 `WEIGHT_UPPER` | `StpLinear` | 同上 | `SAT` → 掩码轨迹与符号聚合 |
| 固定路径（差分/线性） | 单端或双端 `FIXED_VALUE` + 可选 `WEIGHT_UPPER` | `StpDiff` / `StpLinear` | 双端 `FixedEnum` / 单端 `AllSAT(dedupe)` | 聚合 $\sum 2^{-w}$ 或 $\sum c_{\text{trail}}$ |
| 不可能差分 | 首轮 `FIXED_VALUE(ΔX)` + 末轮 `FIXED_VALUE(ΔY)` | `StpDiff` | `Single` | `UNSAT` ⇒ **不存在有效差分轨迹**（不可能差分成立） |
| 零相关线性 | 首轮 `FIXED_VALUE(ΓX)` + 末轮 `FIXED_VALUE(ΓY)` | `StpLinear` | `Single` | `UNSAT` ⇒ **不存在非零相关线性轨迹** ⇒ 线性包络精确为零（零相关成立） |

> **零相关判定的数学前提与 Golden 验收**：`StpLinearBackend` 的所有算子（XOR 分叉、模加 Wallén 有效性约束、S-Box 非零 LAT 条目）仅编码**具有非零单轨迹相关度的有效线性传播**。因此当首末掩码固定后模型为 `UNSAT` 时，不存在任何非零轨迹，从而总线性相关 $\sum c_{\text{trail}} = 0$ 严格成立。M2 验收必须包含已知文献 Golden 用例（如 SPECK-32 经典不可能差分、LEA-128 已知不可能差分与零相关掩码对）验证 `SAT`/`UNSAT` 均正确，而非仅跑空图测试。

### 1.8 API/IR 兼容过渡与数据迁移方案（P1-15）

1. **接口过渡兼容矩阵**：
   - 保留 `api/compat.py` 将旧路径 `/analyze/differential`、`/analyze/linear`、`/analyze/fixed/{impossible,zero-correlation}`、`/analyze/dl-research/*`、`/analyze/results*` 透明适配到新 `/api/v1/*` 内部 Service；
   - camelCase 请求体（`basicParams`、`roundFunction`、`inputMask` 等）在 Schema 层通过 Pydantic `alias` / `AliasChoices` 兼容，过渡期间不破坏现有前端与既有测试用例；
   - **删除旧 5 套分析器的硬门槛**：必须先通过 Golden Test 套件对比新 `compiler/` 与旧 `StpDiffAnalyzer`/`StpLinearAnalyzer` 在 SPECK-32 / LEA-128 / BalletLike 上的最优权重与路径等价性，全部通过才删除旧代码。
2. **存量数据一次性迁移脚本（`backend/scripts/`）**：
   - `migrate_sqlite_to_pg.py`：读取 `backend/app/data/results.db` 批量导入 PostgreSQL `results` 表（按 `content_hash` 幂等跳过重复、保留原 `id` 映射日志）；
   - `seed_round_functions.py`：将 `backend/app/data/roundfunc_library.json` 与内置 ARX 预设（SPECK32/64、LEA-128、XTEA）幂等写入 PG `round_functions` 表。

### 1.9 统一求解超时预算（`DeadlineContext`）

所有求解器入口强制传入 `DeadlineContext(timeout_s, cancel_check)`；在 `solver-worker` 中启动 STP 子进程使用 `start_new_session=True`，超时或收到取消信号时向整个进程组 `os.killpg(pgid, SIGTERM)`（宽限 3s 后 `SIGKILL`），彻底杜绝孤儿 STP 进程与超时绕过。

---

## 2. 前端 UI/UX 架构重构方案

### 2.1 根治 7 项已识别设计漏洞

1. **真实健康状态**：侧边栏状态灯接入 `GET /api/v1/health/ready`，浮层展示 `API / PostgreSQL / Redis / Solver-Worker(STP版本) / Compute-Worker(Go)` 真实状态与在线数；
2. **全状态结果反馈**：`ResultsDrawer` 支持 `sat / unsat / timeout / error` 全状态弹出，不再静默吞掉 `UNSAT`（不可能差分/零相关成功证明）和 `TIMEOUT`；
3. **算法上下文条**：分析工作台顶部常驻条展示当前 `算法名 · 分组位宽 · 分支数 · 轮数 · 拓扑校验徽章`，随时可见上下文；
4. **预设库合一**：统一「快速模板」与「轮函数库」，选择预设原子同步基本参数 + X6 画布 + 轮调度；
5. **画布顶部工具栏 & 清理死代码**：增加 `缩放 / 适应画布 / 撤销重做 / 一键校验(调 /api/v1/compiler/validate 标红错误节点) / 预设加载 / 导入导出`；删除废弃 `AnfResultPanel` 与修复 `useRadialMenu.ts`；
6. **全局 SSE 任务托盘**：由 `useJobsStore` + `JobEventStream` 驱动，跨页面可见正在运行的作业进度、阶段、ETA 与一键取消；
7. **统一视觉设计系统与离线字体兜底**：
   - 全站收敛为单一 **暖石白 `#fafaf9` + 深青 `#0d9488`** 主题（覆盖 Element Plus `--el-color-primary`，替换侧边栏深蓝 `#1a2233`），侧边栏支持 `240px ↔ 64px` 折叠；
   - 统一全简体中文文案与单一 `lucide-vue-next` 图标库；
   - `JetBrains Mono` 字体采用 **npm 本地打包（`@fontsource/jetbrains-mono`）+ 系统等宽回退栈**，彻底避免无外网或离线容器环境下字体加载失败/闪烁；
   - **SSE 页面刷新恢复策略**：页面刷新会清空浏览器内存中的 `EventSource` `Last-Event-ID`，前端在 `sessionStorage` 持久化当前活跃 `job_id`，重进页面直接重连 `GET /api/v1/jobs/{id}/events`——后端建连首查 PG 快照并从 Stream 回放当前最新状态（详见 [RFC-03 §3.1](./03-async-scheduler-pg-redis.md)），无需复杂本地事件缓存。
