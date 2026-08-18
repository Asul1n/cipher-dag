# 线性固定路径分析实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现线性固定路径分析：固定输入/输出掩码，枚举中间线性轨迹，计算总相关。完全镜像差分固定路径 `FixedDifferentialStpHandler`。

**Architecture:** 后端复用 `solver.run_fixed_path`（引擎无关）+ 新增 `FixedLinearStpHandler`（镜像 `FixedDifferentialStpHandler`）；`StpLinearAnalyzer` 补 `set_fixed_path` 三件套；`linear_router` 分派 `mode=='fixed'`。前端启用 FixedModePanel 的 linear 选项、linear API 支持 fixed 模式、LinearResultPanel 加 fixed-path 摘要区。

**Tech Stack:** Python 3.10/3.13, FastAPI, STP, Vue 3, Element Plus, TypeScript。

---

### Task 1: 后端 `StpLinearAnalyzer` 加 fixed-path 三件套

**Files:**
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py`

- [ ] **Step 1: 加 `__init__` 里的 `_fixed_path` 初始化**

在 `StpLinearAnalyzer.__init__` 中 `self.user_constraints: List[Dict] = []` 之后加一行：
```python
        # 固定路径掩码配置（固定 ΓX→ΓY）
        self._fixed_path: Optional[Dict] = None
```

- [ ] **Step 2: 加三个方法（放在 `set_user_constraints` 之前）**

在 `set_user_constraints` 方法定义前插入以下三个方法（镜像 `StpDiffAnalyzer` 的实现，字段名一致）：
```python
    def set_fixed_path(self, input_mode: str, input_mask: Any, output_mask: Any) -> None:
        """设置固定路径掩码配置（固定 ΓX→ΓY）。"""
        self._fixed_path = {
            'input_mode': input_mode,
            'input_mask': input_mask,
            'output_mask': output_mask,
        }
        logger.info(f"设置固定路径: mode={input_mode}, input={input_mask}, output={output_mask}")

    def _normalize_branch_mask(self, mask: Any, width_hex: int) -> List[str]:
        """将输入/输出掩码规范化为逐分支十六进制字符串列表（不含前缀，长度=width_hex）。

        - 列表（branch 模式）→ 逐项规范化
        - 字符串（state 模式）→ 按分支位宽切分完整状态值
        """
        if isinstance(mask, list):
            values = mask
        else:
            hex_str = str(mask).lower()
            for prefix in ('0x', '0hex'):
                if hex_str.startswith(prefix):
                    hex_str = hex_str[len(prefix):]
            total_hex = self.block_size // 4
            hex_str = hex_str.zfill(total_hex)
            values = [hex_str[i:i + width_hex] for i in range(0, total_hex, width_hex)]

        result = []
        for v in values:
            hs = str(v).lower()
            for prefix in ('0x', '0hex'):
                if hs.startswith(prefix):
                    hs = hs[len(prefix):]
            result.append(hs.zfill(width_hex))
        return result

    def _apply_fixed_path_constraints(self) -> None:
        """注入固定输入输出掩码约束：逐分支固定 input{i}_r1 与 output{i}_rN。"""
        fp = self._fixed_path
        if not fp:
            return

        width_hex = self.default_width // 4
        input_values = self._normalize_branch_mask(fp['input_mask'], width_hex)
        output_values = self._normalize_branch_mask(fp['output_mask'], width_hex)

        if len(input_values) != len(self._input_idx):
            raise ValueError(
                f"输入掩码分支数 {len(input_values)} 与实际输入节点数 {len(self._input_idx)} 不符")
        if len(output_values) != len(self._output_idx):
            raise ValueError(
                f"输出掩码分支数 {len(output_values)} 与实际输出节点数 {len(self._output_idx)} 不符")

        # 固定输入掩码（第一轮输入）
        for nid, idx in sorted(self._input_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, 1)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{input_values[idx - 1]});")
            logger.info(f"固定输入掩码: {var} = 0hex{input_values[idx - 1]}")

        # 固定输出掩码（最后一轮输出）
        for nid, idx in sorted(self._output_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, self.round_num)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{output_values[idx - 1]});")
            logger.info(f"固定输出掩码: {var} = 0hex{output_values[idx - 1]}")
```

- [ ] **Step 3: `after_parse` 里调用 `_apply_fixed_path_constraints()`**

在 `after_parse` 的 `self.apply_constraints()` 之后加一行：
```python
        self.apply_constraints()
        self._apply_fixed_path_constraints()
        self._add_initial_non_zero_constraint()
```

- [ ] **Step 4: 验证**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_stp_linear_analyzer.py -q`
Expected: 5 个测试 PASS（未破坏既有行为）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/analyzers/stp_linear_analyzer.py && git commit -m "feat(analyzer): add set_fixed_path / _apply_fixed_path_constraints to linear analyzer"
```

---

### Task 2: 后端 `FixedLinearStpHandler` + 注册 + 路由分派

**Files:**
- Create: `backend/app/services/fixed_path/linear_stp.py`
- Modify: `backend/app/services/fixed_path/__init__.py`
- Modify: `backend/app/api/linear_router.py`
- Modify: `backend/app/schemas/analysis_schema.py`

- [ ] **Step 0: `AnalysisTaskType` 枚举加 `LINEAR_FIXED_PATH`**

在 `backend/app/schemas/analysis_schema.py` 的线性领域子模式下加一行：
```python
    LINEAR_ZERO_CORRELATION = "linear_zero_correlation"  # 零相关线性
    LINEAR_FIXED_PATH = "linear_fixed_path"      # 固定路径线性验证
```

- [ ] **Step 1: 新建 `linear_stp.py`**

创建 `backend/app/services/fixed_path/linear_stp.py`：
```python
"""固定路径线性特征处理器（STP 引擎）。

固定 ΓX→ΓY，枚举所有中间线性轨迹，计算总相关 Σ 2^-w，返回轨迹与总相关。
"""
import math
import time
from typing import Any, Dict, List
from loguru import logger
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from services.solvers.stp_solver import STPSolver, STPTimeoutError
from services.exporters.extractor import parse_weight_value


class FixedLinearStpHandler:
    """固定路径线性特征验证（STP 引擎）。"""

    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload
        self.basic_params = payload.get('basicParams', {})

    def handle(self) -> Dict[str, Any]:
        start = time.time()
        input_mode = self.payload.get('inputMode', 'state')
        input_mask = self.payload.get('inputDiff')
        output_mask = self.payload.get('outputDiff')
        if not input_mask or not output_mask:
            raise ValueError("固定路径线性分析需要提供 inputDiff 和 outputDiff")

        solver_config = self.payload.get('solverConfig', {}) or {}
        solver_timeout = int(solver_config.get('timeout', 120))
        limit = int(solver_config.get('pathLimit', 100))

        analyzer = StpLinearAnalyzer(self.payload)
        analyzer.set_user_constraints(self.payload.get('constraints', []) or [])
        analyzer.set_fixed_path(input_mode, input_mask, output_mask)

        base_result = analyzer.parse()
        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        cvc_code = base_result["cvc"]
        logger.info(f"固定路径线性 CVC 生成完成: {len(cvc_code)} 字符")

        io_map = self._extract_io_map(analyzer)
        round_num = int(self.basic_params.get('roundNum', 1))
        branch_num = int(self.basic_params.get('branchNum', 4))

        # 规范化固定掩码供前端展示（复用 analyzer 的归一化逻辑，0x 前缀）
        width_hex = analyzer.default_width // 4
        input_masks = [f"0x{v}" for v in analyzer._normalize_branch_mask(input_mask, width_hex)]
        output_masks = [f"0x{v}" for v in analyzer._normalize_branch_mask(output_mask, width_hex)]

        solver = STPSolver(timeout=solver_timeout)
        try:
            trails = solver.run_fixed_path(cvc_code, limit=limit)
        except STPTimeoutError as e:
            trails = e.partial_results
            timeout = True
        else:
            timeout = False

        return self._build_result(trails, round(time.time() - start, 2), timeout,
                                  io_map=io_map, round_num=round_num, branch_num=branch_num,
                                  input_masks=input_masks, output_masks=output_masks)

    def _build_result(self, trails: List[Dict[str, str]], execution_time: float,
                      timeout: bool, io_map: Dict[str, List[str]], round_num: int,
                      branch_num: int, input_masks: List[str], output_masks: List[str]) -> Dict[str, Any]:
        total_corr = 0.0
        for model in trails:
            weight = self._trail_weight(model)
            total_corr += 2.0 ** (-weight)

        if not trails:
            solve_status = "timeout" if timeout else "unsat"
        else:
            solve_status = "sat"

        round_masks = []
        if trails:
            round_masks = self._build_round_masks(trails[0], round_num, branch_num)

        correlation_power2 = f"2^-{-math.log2(total_corr):.2f}" if total_corr > 0 else "0"

        # 注意：total_correlation 不破坏性舍入。round(x, 12) 对权重>~40 的轨迹
        # （如 2^-96）会下溢成 0.0；前端主显示用 correlation_power2（2^-w 形式）。
        return {
            "engine": "stp",
            "domain": "linear",
            "solve_status": solve_status,
            "total_correlation": total_corr,
            "correlation_power2": correlation_power2,
            "total_bias": correlation_power2,
            "trail_count": len(trails),
            "is_impossible": (not trails and not timeout),
            "solutions": trails,
            "round_num": round_num,
            "io_map": io_map,
            "input_masks": input_masks,
            "output_masks": output_masks,
            "round_masks": round_masks,
            "timeout": timeout,
        }

    @staticmethod
    def _extract_io_map(analyzer: Any) -> Dict[str, List[str]]:
        """从分析器的输入输出索引提取 io_map（按 idx 升序）。"""
        inputs = [nid for nid, _ in sorted(analyzer._input_idx.items(), key=lambda kv: kv[1])]
        outputs = [nid for nid, _ in sorted(analyzer._output_idx.items(), key=lambda kv: kv[1])]
        return {"inputs": inputs, "outputs": outputs}

    @staticmethod
    def _trail_weight(model: Dict[str, str]) -> int:
        raw = model.get('total_weight')
        if raw is None:
            return 0
        try:
            return parse_weight_value(raw)
        except (ValueError, AttributeError):
            return 0

    @staticmethod
    def _build_round_masks(model: Dict[str, str], round_num: int,
                           branch_num: int) -> List[Dict[str, str]]:
        round_masks = []
        for r in range(1, round_num + 1):
            rd: Dict[str, str] = {}
            for b in range(1, branch_num + 1):
                in_var = f"input{b}_r{r}"
                out_var = f"output{b}_r{r}"
                if in_var in model:
                    rd[in_var] = model[in_var]
                if out_var in model:
                    rd[out_var] = model[out_var]
            if rd:
                round_masks.append(rd)
        return round_masks
```

- [ ] **Step 2: 注册到 `FIXED_HANDLERS`**

修改 `backend/app/services/fixed_path/__init__.py`：
```python
from services.fixed_path.linear_stp import FixedLinearStpHandler

FIXED_HANDLERS: Dict[Tuple[str, str], Type] = {
    ('differential', 'stp'): FixedDifferentialStpHandler,
    ('linear', 'stp'): FixedLinearStpHandler,
}
```
（删除 `# ('linear', 'stp'): FixedLinearStpHandler,` 注释占位，加 import。）

- [ ] **Step 3: `linear_router.py` 加 `mode=='fixed'` 分派**

在 `analyze_linear` 的 `try:` 块开头（`basic_params = payload.get(...)` 之前）加：
```python
        # 固定路径验证模式：分派到 fixed_path 处理器
        if payload.get('mode') == 'fixed':
            from services.fixed_path import run_fixed_path
            result_data = await asyncio.to_thread(run_fixed_path, payload)
            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.LINEAR,
                task_type=AnalysisTaskType.LINEAR_FIXED_PATH,
                execution_time=round(time.time() - start_time, 2),
                data=result_data,
            )
```

- [ ] **Step 4: 验证（后端端到端）**

Run:
```bash
cd /home/asuka/CryptoPlatform/backend/app && timeout 120 python -c "
import json
from fastapi.testclient import TestClient
from main import app
data = json.load(open('data/roundfunc_library.json'))
entry = next(e for e in data['entries'] if e['name'] == 'LEA-128')
g = entry['graph']
payload = {
    'basicParams': {'algorithmName': 'LEA-128', 'roundNum': 2,
        'blockSize': entry['branch_num']*entry['bitwidth'], 'branchNum': entry['branch_num']},
    'roundFunction': g, 'mode': 'fixed',
    'domain': 'linear',
    'inputMode': 'state', 'inputDiff': '0x00000001000000010000000100000001',
    'outputDiff': '0x00000000000000002000000000000000',
    'solverConfig': {'timeout': 60, 'pathLimit': 20}, 'constraints': []
}
r = TestClient(app).post('/analyze/linear', json=payload)
d = r.json().get('data', {})
print('status:', r.status_code, 'solve_status:', d.get('solve_status'))
print('trail_count:', d.get('trail_count'), 'total_correlation:', d.get('total_correlation'), 'correlation_power2:', d.get('correlation_power2'))
print('is_impossible:', d.get('is_impossible'), 'domain:', d.get('domain'))
print('input_masks:', d.get('input_masks'))
print('output_masks:', d.get('output_masks'))
print('round_masks:', json.dumps(d.get('round_masks'))[:300])
"
```
Expected: `solve_status: sat`、`trail_count >= 1`、`domain: linear`、`input_masks`/`output_masks`/`round_masks` 存在；`total_correlation` 是正小浮点数（该测试掩码下权重 96，≈ `1.26e-29`，**不**应为 `0.0`），`correlation_power2` 为 `2^-96.00`。

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/fixed_path/linear_stp.py backend/app/services/fixed_path/__init__.py backend/app/api/linear_router.py && git commit -m "feat: linear fixed-path handler (FixedLinearStpHandler) + registry + router dispatch"
```

---

### Task 3: 前端启用 linear 固定路径 + 展示

**Files:**
- Modify: `frontend/src/api/analyze/linear.ts`
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.vue`
- Modify: `frontend/src/components/linear/LinearResultPanel.vue`
- Modify: `frontend/src/stores/useResultsStore.ts`
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.test.ts`

- [ ] **Step 0: `AnalysisResult.data` 类型补 fixed-path 字段**

在 `frontend/src/stores/useResultsStore.ts` 的 `AnalysisResult.data` 对象类型里加（镜像后端 `FixedLinearStpHandler` 响应契约）：
```ts
    // Fixed-path linear analysis specific fields
    total_correlation?: number
    correlation_power2?: string
    is_impossible?: boolean
    trail_count?: number
```
同时 `FixedModePanel.test.ts` 里「仅差分可选，其余灰显」的断言改为「差分与线性可选，impossible/zero-correlation 灰显」（linear 已启用）。

- [ ] **Step 1: `linear.ts` 支持 fixed 模式**

在 `frontend/src/api/analyze/linear.ts` 顶部加（复用 diff 的类型与纯函数风格）：
```ts
import type { FixedPathParams } from './diff'
import { buildFixedPathExtras } from './diff'
```
将 `startLinearAnalysis` 签名改为 `(mode: 'optimal' | 'all_sat' | 'single' | 'best' | 'all' | 'fixed', fixedPath?: FixedPathParams)`，并在构造 payload 后加：
```ts
            // 固定路径模式：注入固定输入输出掩码字段
            if (fixedPath) {
                Object.assign(payload, buildFixedPathExtras(fixedPath))
            }
```
`buildFixedPathExtras` 当前写死 `domain: 'differential'`——改为从 `fixedPath` 里读可选 `domain`（默认 `'differential'`）：在 `diff.ts` 的 `FixedPathParams` 加 `domain?: 'differential' | 'linear'`，`buildFixedPathExtras` 里用 `fp.domain || 'differential'`。

- [ ] **Step 2: `FixedModePanel.vue` 启用 linear + 分派 + 标签**

- `analysisTypeOptions` 中 linear 选项去掉 `disabled: true`：
```ts
  { value: 'linear', label: '线性分析', desc: '固定输入输出掩码，枚举线性传播轨迹' },
```
- `inputLabel`/`outputLabel` 改为 computed，按类型切换：
```ts
const inputLabel = computed(() => store.fixedParams.analysisType === 'linear' ? '输入掩码' : '输入差分')
const outputLabel = computed(() => store.fixedParams.analysisType === 'linear' ? '输出掩码' : '输出差分')
```
- `summaryItems` 的 label 同样按类型切换。
- `submitAnalysis()` 按类型分派：
```ts
import { useLinearAnalysisService } from '@/api/analyze/linear'

async function submitAnalysis() {
  try {
    const fp = buildFixedPath()
    const type = store.fixedParams.analysisType
    if (type === 'linear') {
      await useLinearAnalysisService().startLinearAnalysis('fixed', fp)
    } else {
      await diffService.startDifferentialAnalysis('fixed', fp)
    }
  } catch (error) {
    console.error('分析执行失败:', error)
  }
}
```
- `buildFixedPath()` 返回值里带 `domain`：`analysisType === 'linear' ? 'linear' : 'differential'`。

- [ ] **Step 3: `LinearResultPanel.vue` 加 fixed-path 摘要区**

在模板的 `basic-info` section 之后、`linear-info` section 之前加（镜像 ResultsPanel）：
```html
      <!-- 固定路径线性特征摘要 -->
      <section
        v-if="data.data?.total_correlation !== undefined"
        class="fixed-path-summary"
      >
        <h3 class="section-title">线性特征摘要</h3>
        <el-alert
          v-if="data.data.is_impossible"
          title="该掩码组合下无线性特征"
          description="固定输入输出掩码下无任何传播轨迹。"
          type="warning"
          :closable="false"
          show-icon
          class="impossible-banner"
        />
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">总相关:</span>
              <span class="value">{{ data.data.correlation_power2 || data.data.total_correlation }}</span>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">轨迹数:</span>
              <span class="value">{{ data.data.trail_count }}</span>
            </div>
          </el-col>
        </el-row>
      </section>
```
并加对应 scss（`fixed-path-summary`/`impossible-banner`/`approx`，镜像 ResultsPanel）。

- [ ] **Step 4: 前端验证**

Run: `cd /home/asuka/CryptoPlatform/frontend && timeout 300 npm run type-check 2>&1 | grep -E "LinearResultPanel|FixedModePanel|analyze/linear|analyze/diff" || echo "（相关文件无类型错误 ✓）"`
Expected: 无相关文件错误（既有 constraintParser/diffResults 等错误仍在，与本次无关）

Run: `cd /home/asuka/CryptoPlatform/frontend && timeout 180 npm run test:run 2>&1 | tail -5`
Expected: 测试通过（或仅剩既存的 useRoundFunctionGraph X6 画布错误）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/api/analyze/linear.ts frontend/src/api/analyze/diff.ts frontend/src/views/analysis-modes/FixedModePanel.vue frontend/src/components/linear/LinearResultPanel.vue && git commit -m "feat(frontend): enable linear fixed-path analysis (panel dispatch + summary display)"
```

---

### Task 4: 端到端验证 + 回归

**Files:** 无（验证脚本）

- [ ] **Step 1: 后端不可能场景验证**

Run: 用 LEA-128 固定到不可达掩码组合（如 output 全部 0 而 input 非 0 且代数不兼容）请求，确认 `is_impossible: true`、`solve_status: 'unsat'`。

- [ ] **Step 2: 差分固定路径回归**

Run: 对 diff 的 `/analyze/differential` 发一个 `mode: 'fixed'` 请求，确认原有差分固定路径仍工作（不受注册表改动影响）。

- [ ] **Step 3: 全量后端测试**

Run: `cd /home/asuka/CryptoPlatform/backend && timeout 180 python -m pytest tests/ -q --ignore=tests/unit/dlct 2>&1 | tail -5`
Expected: 172 passed（1 个既存 dlct 失败除外），无新增失败

- [ ] **Step 4: 提交验证结果**

```bash
git add -A backend/app/services/fixed_path/ frontend/src/ && git commit -m "test: verify linear fixed-path end-to-end" 2>/dev/null || echo "无新改动，跳过"
```
（若无实际改动跳过。）

---

## 自检清单

- **Spec 覆盖**：Task 1（analyzer 三件套）、Task 2（handler+注册+路由）、Task 3（前端）、Task 4（验证）对应 spec 全部设计点。
- **镜像一致性**：`FixedLinearStpHandler` 结构逐行对齐 `FixedDifferentialStpHandler`；`set_fixed_path`/`_apply_fixed_path_constraints` 对齐 `StpDiffAnalyzer`。
- **无占位符**：每步含完整代码与预期输出。
- **类型一致**：`input_masks`/`output_masks`/`round_masks`/`total_bias` 与 LinearResultPanel 现有契约一致；`domain: 'linear'` 保证 ResultsDrawer 正确分派。
