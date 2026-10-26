# 固定路径搜索：概率阈值生效与轮数联动 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让固定路径搜索的概率阈值真正参与求解，删除最大活跃 S-box，并让搜索深度始终等于密码设置轮数、修改时弹窗同步。

**Architecture:** 前端以 `projectStore.config.roundNum` 为轮数唯一事实源，`FixedModePanel` 不再保存独立的 `searchDepth`；阈值复用 `weightThreshold` 字段，界面显示为 `2^-N`。后端在两个固定路径 handler 中把阈值换算成 CVC 的 `BVLE(total_weight, N)` 约束，并让 optimal 搜索以 N 为上界。

**Tech Stack:** Vue 3 + Pinia + Element Plus + Vitest；Python 3 + pytest + STP solver。

---

## 文件结构

前端：
- `frontend/src/views/analysis-modes/FixedModePanel.vue` — 搜索参数 UI、深度弹窗、提交 payload
- `frontend/src/views/analysis-modes/FixedModePanel.test.ts` — 面板行为测试
- `frontend/src/stores/useAnalysisStore.ts` — 删除死字段
- `frontend/src/api/analyze/diff.ts` — `FixedPathParams` / `buildFixedPathExtras`
- `frontend/src/api/analyze/diff.test.ts` — extras 测试
- `frontend/src/components/results/TrailSummary.vue` — 阈值剪枝提示
- `frontend/src/components/results/TrailSummary.test.ts` — 提示测试
- `frontend/src/components/differential/ResultsPanel.vue` / `frontend/src/components/linear/LinearResultPanel.vue` — 传阈值

后端：
- `backend/app/services/fixed_path/weight_limit.py`（新建）— CVC 权重上限注入
- `backend/app/services/fixed_path/differential_stp.py` / `linear_stp.py` — 接入阈值
- `backend/tests/unit/test_weight_limit.py`（新建）
- `backend/tests/unit/test_fixed_path_handler.py` — handler 阈值测试
- `backend/tests/test_fixed_path_input_only.py` — 两端固定 / optimal 阈值集成测试
- `CHANGELOG.md`

---

### Task 1: 后端权重上限注入工具

**Files:**
- Create: `backend/app/services/fixed_path/weight_limit.py`
- Test: `backend/tests/unit/test_weight_limit.py`

- [ ] **Step 1: 写失败测试**

```python
"""CVC 权重上限注入工具测试。"""
from services.fixed_path.weight_limit import apply_weight_threshold


CVC = """total_weight : BITVECTOR(16);
ASSERT(BVLE(total_weight, 0bin0000000010000000));
QUERY(FALSE);
COUNTEREXAMPLE;
"""


def test_zero_threshold_is_noop():
    assert apply_weight_threshold(CVC, 0) == CVC
    assert apply_weight_threshold(CVC, -3) == CVC


def test_inserts_bvle_before_last_query():
    out = apply_weight_threshold(CVC, 10)
    assert "ASSERT(BVLE(total_weight, 0hex000a));" in out
    assert out.count("QUERY(FALSE);") == 1
    assert out.index("ASSERT(BVLE(total_weight, 0hex000a));") < out.index("QUERY(FALSE);")


def test_missing_total_weight_is_noop():
    cvc = "QUERY(FALSE);\nCOUNTEREXAMPLE;\n"
    assert apply_weight_threshold(cvc, 10) == cvc


def test_no_query_appends_constraint_and_query():
    out = apply_weight_threshold("total_weight : BITVECTOR(16);\n", 7)
    assert "ASSERT(BVLE(total_weight, 0hex0007));" in out
    assert out.rstrip().endswith("COUNTEREXAMPLE;")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && python -m pytest tests/unit/test_weight_limit.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'services.fixed_path.weight_limit'`

- [ ] **Step 3: 实现工具**

```python
"""固定路径 CVC 的权重上限注入。

概率阈值 2^-N 等价于 total_weight ≤ N。两个固定路径 handler 共用这段逻辑，
避免依赖具体分析器是否已经写出 BVLE 约束（线性分析器就没有）。
"""


def apply_weight_threshold(cvc: str, weight_threshold: int) -> str:
    """在最后一个 QUERY(FALSE); 前插入 total_weight ≤ N。

    - N <= 0：不限，原样返回。
    - CVC 里没有 total_weight 声明：无法按权重约束，原样返回。
    """
    if weight_threshold <= 0 or "total_weight : BITVECTOR" not in cvc:
        return cvc

    stmt = f"ASSERT(BVLE(total_weight, 0hex{weight_threshold:04x}));"
    query_idx = cvc.rfind("QUERY(FALSE);")
    if query_idx == -1:
        return cvc + "\n" + stmt + "\nQUERY(FALSE);\nCOUNTEREXAMPLE;"
    return cvc[:query_idx] + stmt + "\n" + cvc[query_idx:]
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd backend && python -m pytest tests/unit/test_weight_limit.py -q`
Expected: `4 passed`

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/fixed_path/weight_limit.py backend/tests/unit/test_weight_limit.py
git commit -m "feat(fixed-path): CVC 权重上限注入工具

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: 两个固定路径 handler 接入阈值

**Files:**
- Modify: `backend/app/services/fixed_path/differential_stp.py`（`handle()` 内，`base_result` 之后）
- Modify: `backend/app/services/fixed_path/linear_stp.py`（`handle()` 内，`base_result` 之后）
- Test: `backend/tests/unit/test_fixed_path_handler.py`

- [ ] **Step 1: 写失败测试**

在 `backend/tests/unit/test_fixed_path_handler.py` 的 `TestFixedDifferentialStpHandler` 末尾追加：

```python
    def test_weight_threshold_caps_optimal_search(self):
        """阈值 10 时 optimal 直接以 10 为上界，不再计算理论最大权重。"""
        payload = self._payload()
        payload['solverConfig'] = {
            'engine': 'stp', 'timeout': 30,
            'fixedStrategy': 'optimal', 'weightThreshold': 10,
        }
        handler = FixedDifferentialStpHandler(payload)
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            solver = MockSolver.return_value
            solver._run_optimal_search.return_value = []
            result = handler.handle()

        cvc_arg = solver._run_optimal_search.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight, 0hex000a));' in cvc_arg
        assert solver._run_optimal_search.call_args[0][1] == 10
        assert result['solve_status'] == 'unsat'

    def test_weight_threshold_caps_both_sides_cvc(self):
        """两端固定：注入的 CVC 必须带权重上限，run_fixed_path 收到它。"""
        payload = self._payload()
        payload['solverConfig'] = {
            'engine': 'stp', 'timeout': 30,
            'fixedStrategy': 'enumerate', 'weightThreshold': 6,
        }
        handler = FixedDifferentialStpHandler(payload)
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            solver = MockSolver.return_value
            solver.run_fixed_path.return_value = []
            handler.handle()

        cvc_arg = solver.run_fixed_path.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight, 0hex0006));' in cvc_arg


class TestFixedLinearStpHandlerThreshold:
    def test_linear_cvc_gets_weight_cap(self):
        """线性 handler 同样把阈值注入 CVC（线性分析器本身没有该上限）。"""
        from services.fixed_path.linear_stp import FixedLinearStpHandler

        payload = {
            'basicParams': {'algorithmName': 'T', 'roundNum': 1, 'blockSize': 32, 'branchNum': 2},
            'roundFunction': {'nodes': [], 'edges': []},
            'domain': 'linear', 'inputMode': 'branch',
            'inputDiff': ['0x8', '0x8'],
            'solverConfig': {'engine': 'stp', 'timeout': 30,
                             'fixedStrategy': 'enumerate', 'weightThreshold': 6},
        }
        with patch('services.fixed_path.linear_stp.StpLinearAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.linear_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            inst.default_width = 16
            inst.block_size = 32
            solver = MockSolver.return_value
            solver.run_fixed_path.return_value = []
            FixedLinearStpHandler(payload).handle()

        cvc_arg = solver.run_fixed_path.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight, 0hex0006));' in cvc_arg
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && python -m pytest tests/unit/test_fixed_path_handler.py -q`
Expected: FAIL — 注入语句不在 CVC 中 / optimal 上界不是 10。

- [ ] **Step 3: 修改差分 handler**

在 `differential_stp.py` 顶部导入：

```python
from services.fixed_path.weight_limit import apply_weight_threshold
```

在 `cvc_code = base_result["cvc"]` 之后、`solver = STPSolver(...)` 之前插入：

```python
        cvc_code = apply_weight_threshold(cvc_code, weight_threshold)
```

把 optimal 分支改成：

```python
            if strategy == 'optimal':
                # 有概率阈值时直接以它为权重上界；否则沿用理论最大权重
                max_w = weight_threshold or solver._compute_max_weight(cvc_code) or 128
                trails = solver._run_optimal_search(cvc_code, max_w, 1)
                weights_sorted = True
```

- [ ] **Step 4: 修改线性 handler**

在 `linear_stp.py` 顶部导入同样的函数，在 `cvc_code = base_result["cvc"]` 之后插入同一行，并把 optimal 分支改成同样的 `max_w` 逻辑。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && python -m pytest tests/unit/test_weight_limit.py tests/unit/test_fixed_path_handler.py -q`
Expected: 全部通过（handler 原有测试 + 新增 3 条：差分 optimal、差分两端、线性 CVC）。

- [ ] **Step 6: 提交**

```bash
git add backend/app/services/fixed_path/differential_stp.py \
        backend/app/services/fixed_path/linear_stp.py \
        backend/tests/unit/test_fixed_path_handler.py
git commit -m "feat(fixed-path): 概率阈值参与 STP 求解（两端/optimal 均生效）

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: 后端集成测试（两端固定 + optimal）

**Files:**
- Modify: `backend/tests/test_fixed_path_input_only.py`

- [ ] **Step 1: 写集成测试**

在文件末尾追加：

```python
def test_both_sides_threshold_prunes_high_weight_trails():
    """两端固定 + 阈值低于最优权重 → 阈值内无解。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20,
                      "fixedStrategy": "enumerate", "weightThreshold": 4},
    ))
    assert res["input_fixed"] is True and res["output_fixed"] is True
    assert res["solutions"] == []
    assert res["solve_status"] == "unsat"


def test_both_sides_threshold_keeps_trails_within_bound():
    """两端固定 + 阈值 5（该路径最优权重）→ 至少返回最优轨迹，且全部 ≤ 5。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20,
                      "fixedStrategy": "enumerate", "weightThreshold": 5},
    ))
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights, "阈值 5 下应至少返回最优轨迹"
    assert max(weights) <= 5, f"超出阈值的路径: {weights}"


def test_optimal_threshold_below_min_weight_is_unsat():
    """optimal + 阈值 4（最优权重为 5）→ unsat。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x0211", "0x0a04"],
        solverConfig={"engine": "stp", "timeout": 300,
                      "fixedStrategy": "optimal", "weightThreshold": 4},
    ))
    assert res["solve_status"] == "unsat"
    assert res["solutions"] == []


def test_optimal_threshold_at_min_weight_returns_best():
    """optimal + 阈值 7（该输入最小权重）→ 返回那条轨迹。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x0211", "0x0a04"],
        solverConfig={"engine": "stp", "timeout": 300,
                      "fixedStrategy": "optimal", "weightThreshold": 7},
    ))
    assert res["solve_status"] == "sat"
    assert res["trail_count"] == 1
    assert int(res["solutions"][0]["total_weight"], 16) == 7
```

- [ ] **Step 2: 运行集成测试**

Run: `cd backend && python -m pytest tests/test_fixed_path_input_only.py -q -k "threshold"`
Expected: 全部通过（已有阈值测试 + 新增 4 条）。若 STP 环境不可用，记录失败输出，不要跳过。

- [ ] **Step 3: 提交**

```bash
git add backend/tests/test_fixed_path_input_only.py
git commit -m "test(fixed-path): 两端固定与 optimal 的概率阈值集成测试

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: 前端状态与 API 清理

**Files:**
- Modify: `frontend/src/stores/useAnalysisStore.ts`
- Modify: `frontend/src/api/analyze/diff.ts`
- Test: `frontend/src/api/analyze/diff.test.ts`

- [ ] **Step 1: 写失败测试**

把 `frontend/src/api/analyze/diff.test.ts` 的「携带搜索参数」用例改成：

```ts
  it('携带搜索深度，不再发送已删除的最大活跃 S-box / 字符串阈值', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x1',
      outputDiff: '0x0',
      searchDepth: 8,
    })
    expect(extras.searchDepth).toBe(8)
    expect('maxActiveSBoxes' in extras).toBe(false)
    expect('threshold' in extras).toBe(false)
  })
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/api/analyze/diff.test.ts`
Expected: FAIL — `extras` 仍包含 `maxActiveSBoxes` / `threshold`。

- [ ] **Step 3: 清理 store**

`frontend/src/stores/useAnalysisStore.ts` 的 `fixedParams` 删除 `searchDepth`、`maxActiveSBoxes`、`threshold`，保留：

```ts
        fixedParams: {
            analysisType: 'diff',
            inputDiff: '0x0001',
            outputDiff: '0x1000',
            // 固定哪端：'input' 只固定输入 | 'output' 只固定输出 | 'both' 两端都固定
            fixedSide: 'both' as 'input' | 'output' | 'both',
            // 搜索策略：'enumerate' 枚举轨迹 | 'optimal' 只求最小权重
            fixedStrategy: 'enumerate' as 'enumerate' | 'optimal',
            // 概率阈值：只搜索/返回 weight ≤ 该值的路径。0 = 不限
            weightThreshold: 0,
            sparsityConstraint: 'all',
            ignoreConflicts: false
        },
```

- [ ] **Step 4: 清理 API 类型与 extras**

`frontend/src/api/analyze/diff.ts`：

```ts
export interface FixedPathParams {
  domain?: 'differential' | 'linear'
  inputMode: 'state' | 'branch'
  inputDiff?: string | string[]
  outputDiff?: string | string[]
  searchDepth?: number
  /** 搜索策略：'enumerate' 枚举轨迹 | 'optimal' 只求最小权重 */
  fixedStrategy?: 'enumerate' | 'optimal'
  /** 概率阈值：只搜索/返回 weight ≤ 该值的路径。0 = 不限 */
  weightThreshold?: number
}
```

`buildFixedPathExtras` 改成：

```ts
export function buildFixedPathExtras(fp: FixedPathParams): Record<string, any> {
  const extras: Record<string, any> = {
    domain: fp.domain || 'differential',
    inputMode: fp.inputMode,
    searchDepth: fp.searchDepth,
  }
  if (hasSideValue(fp.inputDiff)) extras.inputDiff = fp.inputDiff
  if (hasSideValue(fp.outputDiff)) extras.outputDiff = fp.outputDiff
  return extras
}
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/api/analyze/diff.test.ts`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/stores/useAnalysisStore.ts frontend/src/api/analyze/diff.ts frontend/src/api/analyze/diff.test.ts
git commit -m "refactor(fixed-path): 移除最大活跃 S-box 与无效阈值字段

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: 固定路径面板：深度联动 + 单一概率阈值

**Files:**
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.vue`
- Test: `frontend/src/views/analysis-modes/FixedModePanel.test.ts`

- [ ] **Step 1: 写失败测试**

在 `FixedModePanel.test.ts` 中：

1. 删除旧的 `describe('FixedModePanel 权重阈值', ...)`，替换为：

```ts
describe('FixedModePanel 概率阈值', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  function mountPanel() {
    return mount(FixedModePanel, { global: { plugins: [ElementPlus] } })
  }

  it('提供「概率阈值 2^-N」数字输入，0 = 不限，并说明生效范围', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()

    expect(wrapper.text()).toContain('概率阈值')
    expect(wrapper.text()).toContain('2^-N')
    expect(wrapper.text()).toContain('0 = 不限')
    expect(wrapper.text()).toContain('只保留 weight ≤ N')
    expect(store.fixedParams.weightThreshold).toBe(0)
  })

  it('不再渲染「最大活跃 S-box 数」', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    expect(wrapper.text()).not.toContain('最大活跃 S-box')
  })

  it('buildFixedPath 携带 weightThreshold，并随提交传给服务', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.weightThreshold = 12

    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.weightThreshold).toBe(12)

    await (wrapper.vm as any).submitAnalysis()
    await flushPromises()
    expect(startDiffSpy).toHaveBeenCalledTimes(1)
    const sent = startDiffSpy.mock.calls[0]?.[1] as Record<string, any>
    expect(sent.weightThreshold).toBe(12)
  })
})
```

2. 在文件顶部导入 `ElMessageBox`：

```ts
import ElementPlus, { ElMessageBox } from 'element-plus'
```

3. 在文件末尾追加：

```ts
describe('FixedModePanel 搜索深度与密码轮数联动', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  function mountPanel() {
    return mount(FixedModePanel, { global: { plugins: [ElementPlus] } })
  }

  it('默认显示密码轮数，payload 的 searchDepth 同值', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ roundNum: 7 })
    const wrapper = mountPanel()
    await flushPromises()

    expect((wrapper.vm as any).searchDepth).toBe(7)
    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.searchDepth).toBe(7)
    expect('maxActiveSBoxes' in payload).toBe(false)
    expect('threshold' in payload).toBe(false)
  })

  it('确认弹窗后同步修改密码设置轮数', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ roundNum: 5 })
    const wrapper = mountPanel()
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as any)
    await (wrapper.vm as any).onDepthChange(9)

    expect(projectStore.config.roundNum).toBe(9)
    expect((wrapper.vm as any).searchDepth).toBe(9)
    confirmSpy.mockRestore()
  })

  it('取消弹窗后回退到密码设置轮数', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ roundNum: 5 })
    const wrapper = mountPanel()
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValue(new Error('cancel'))
    await (wrapper.vm as any).onDepthChange(9)

    expect(projectStore.config.roundNum).toBe(5)
    expect((wrapper.vm as any).searchDepth).toBe(5)
    confirmSpy.mockRestore()
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/views/analysis-modes/FixedModePanel.test.ts`
Expected: FAIL — 找不到「概率阈值 2^-N」、`onDepthChange` 不存在、仍渲染最大活跃 S-box。

- [ ] **Step 3: 改模板**

把「搜索参数」卡片 `<ConfigCard title="搜索参数" ...>` 内的两个控件替换为：

```html
          <div class="param-grid">
            <ParamCard label="搜索深度" unit="轮" hint="与密码设置轮数一致；修改会弹窗同步">
              <el-input-number
                v-model="searchDepth"
                :min="1" :max="64" :step="1"
                class="full-width"
                @change="onDepthChange"
              />
            </ParamCard>
            <ParamCard label="概率阈值" unit="2^-N" hint="2^-N；0 = 不限；只保留 weight ≤ N 的轨迹">
              <el-input-number
                v-model="store.fixedParams.weightThreshold"
                :min="0" :max="64" :step="1"
                class="full-width"
              />
            </ParamCard>
          </div>
```

删除原来的 `.threshold-row` 整块。`strategy-row` 里删除「权重阈值」`ParamCard`，只保留搜索策略列，并把样式改为单列：

```scss
.strategy-row {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);
  display: grid;
  grid-template-columns: 1fr;
  gap: $spacing-lg;
  align-items: start;
}
```

同时删除不再使用的 `.threshold-row` 样式块。

- [ ] **Step 4: 改脚本**

1. 导入：

```ts
import { ElMessage, ElMessageBox } from 'element-plus'
```

2. 在 `branchNum` 附近加入：

```ts
/** 搜索深度 = 密码设置轮数（单一事实源）；修改时弹窗同步。 */
const searchDepth = ref(projectStore.config.roundNum)
watch(() => projectStore.config.roundNum, (v) => {
  searchDepth.value = v
})

async function onDepthChange(value: number | null | undefined) {
  const cur = projectStore.config.roundNum
  const next = Number(value)
  if (!Number.isFinite(next) || next < 1 || next > 64) {
    searchDepth.value = cur
    return
  }
  if (next === cur) return
  try {
    await ElMessageBox.confirm(
      `搜索深度必须与密码设置轮数一致。是否将密码轮数从 ${cur} 改为 ${next}？`,
      '同步修改密码轮数',
      { type: 'warning', confirmButtonText: '同步修改', cancelButtonText: '取消' },
    )
    projectStore.updateConfig({ roundNum: next })
    searchDepth.value = next
    ElMessage.success(`密码轮数已更新为 ${next}`)
  } catch {
    searchDepth.value = cur
  }
}
```

3. `summaryItems` 与显示函数：

```ts
const summaryItems = computed(() => [
  { label: store.fixedParams.analysisType === 'linear' ? '输入掩码' : '输入差分', value: currentInputDisplay() },
  { label: store.fixedParams.analysisType === 'linear' ? '输出掩码' : '输出差分', value: currentOutputDisplay() },
  { label: '搜索策略', value: store.fixedParams.fixedStrategy === 'optimal' ? '只求最优' : '枚举所有轨迹' },
  { label: '概率阈值', value: weightThresholdDisplay() },
  { label: '轮数', value: `${projectStore.config.roundNum} 轮` }
])

function weightThresholdDisplay(): string {
  const t = store.fixedParams.weightThreshold
  return t > 0 ? `2^-${t}` : '不限'
}
```

4. `buildFixedPath()` 的两个分支都把：

```ts
      searchDepth: store.fixedParams.searchDepth,
      maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
      threshold: store.fixedParams.threshold,
```

替换为：

```ts
      searchDepth: projectStore.config.roundNum,
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/views/analysis-modes/FixedModePanel.test.ts src/api/analyze/diff.test.ts`
Expected: PASS。

- [ ] **Step 6: 类型检查**

Run: `cd frontend && npm run type-check 2>&1 | grep -E "FixedModePanel|diff\.ts" || true`
Expected: 无输出（这两个文件没有类型错误）。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/views/analysis-modes/FixedModePanel.vue \
        frontend/src/views/analysis-modes/FixedModePanel.test.ts
git commit -m "feat(fixed-path): 搜索深度绑定密码轮数，概率阈值单一入口

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: 结果页显示阈值剪枝提示

**Files:**
- Modify: `frontend/src/components/results/TrailSummary.vue`
- Modify: `frontend/src/components/differential/ResultsPanel.vue`
- Modify: `frontend/src/components/linear/LinearResultPanel.vue`
- Test: `frontend/src/components/results/TrailSummary.test.ts`

- [ ] **Step 1: 写失败测试**

在 `TrailSummary.test.ts` 末尾追加：

```ts
  it('概率阈值 > 0 时说明聚合只是阈值内轨迹之和', () => {
    const w = mount(TrailSummary, {
      props: {
        trails: buildTrails([sol(5, 'a'), sol(6, 'b')]),
        weightThreshold: 32,
      },
      global: { plugins: [ElementPlus] },
    })
    expect(w.text()).toContain('已按概率阈值 2^-32 剪枝')
  })
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/components/results/TrailSummary.test.ts`
Expected: FAIL — 没有该提示。

- [ ] **Step 3: 给 TrailSummary 加 prop 与提示**

`defineProps` 中加入：

```ts
    /** 概率阈值 2^-N；>0 时聚合值只是阈值内轨迹之和 */
    weightThreshold?: number
```

默认值追加 `weightThreshold: 0`。

聚合说明改成：

```html
    <div class="aggregate-note">
      <strong>聚合</strong> = 当前返回的 {{ trails.length }} 条 trail 的概率之和
      <template v-if="truncated || !weightsOrdered">
        —— <em>有截断/阈值，故它只是本结果集的部分和，不是完整的 Pr[ΔX→ΔY]</em>
      </template>
      <template v-else-if="weightThreshold > 0">
        —— <em>已按概率阈值 2^-{{ weightThreshold }} 剪枝，聚合值只是阈值内轨迹之和</em>
      </template>
    </div>
```

- [ ] **Step 4: 两个结果面板传入阈值**

`frontend/src/components/differential/ResultsPanel.vue` 的 `<TrailSummary ...>` 增加：

```html
            :weight-threshold="data.data?.weight_threshold"
```

`frontend/src/components/linear/LinearResultPanel.vue` 同样增加这一行。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/components/results/TrailSummary.test.ts src/components/differential/ResultsPanel.test.ts src/components/linear/LinearResultPanel.test.ts`
Expected: PASS。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/results/TrailSummary.vue \
        frontend/src/components/results/TrailSummary.test.ts \
        frontend/src/components/differential/ResultsPanel.vue \
        frontend/src/components/linear/LinearResultPanel.vue
git commit -m "feat(fixed-path): 结果页标注概率阈值剪枝

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: 全量验证与变更日志

**Files:**
- Modify: `CHANGELOG.md`

- [ ] **Step 1: 跑前端全量测试**

Run: `cd frontend && npx vitest run`
Expected: 全部通过；仅允许已存在的 `useRoundFunctionGraph.test.ts` @antv/x6 未处理异常。

- [ ] **Step 2: 跑前端类型检查**

Run: `cd frontend && npm run type-check`
Expected: 与改动前相同，不新增错误。

- [ ] **Step 3: 跑后端相关测试**

Run: `cd backend && python -m pytest tests/unit/test_weight_limit.py tests/unit/test_fixed_path_handler.py tests/test_fixed_path_input_only.py tests/test_fixed_path_sides.py -q`
Expected: 全部通过；若 STP 集成测试因环境失败，保留完整输出并在交付说明中列出。

- [ ] **Step 4: 更新 CHANGELOG**

在 `## 2026-10-26` 下新增：

```markdown
### 变更：固定路径搜索的概率阈值与轮数联动

- 概率阈值 `2^-N` 真正生效：后端在 CVC 中注入 `total_weight ≤ N`，枚举只搜/只返回
  阈值内轨迹；optimal 模式超过阈值返回无解。删除重复且无效的「权重阈值」控件。
- 删除从未被后端读取的「最大活跃 S-box 数」。
- 搜索深度改为直接绑定密码设置轮数；修改时弹窗确认，确认后同步更新密码轮数。
- 结果页在设置阈值时提示「聚合值只是阈值内轨迹之和」。
```

- [ ] **Step 5: 提交**

```bash
git add CHANGELOG.md
git commit -m "docs(changelog): 固定路径概率阈值与轮数联动

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 自检

- 规格覆盖：
  - 概率阈值剪枝+过滤 → Task 1–3（后端）、Task 5（前端）、Task 6（结果提示）
  - 删除最大活跃 S-box → Task 4（store/API）、Task 5（UI/测试）
  - 搜索深度 = 密码轮数 + 弹窗同步 → Task 5
  - 0 = 不限、optimal 超阈值 unsat → Task 2–3
- 无占位符：每个代码步骤都给出实际内容。
- 类型一致：`weightThreshold` 全程为数字指数 N；`searchDepth` 仅作 payload 回显；
  `apply_weight_threshold(cvc, weight_threshold)` 名称在 Task 1/2 一致。
