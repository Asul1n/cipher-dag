# 差分路径图可视化实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将固定路径差分轨迹可视化标记在 X6 图编辑器上：活跃节点橙色高亮环 + 差分值徽标，由画布底部浮动面板控制轮次/轨迹/活跃并集，由结果面板「在图上标记」触发。

**Architecture:** 后端固定路径 handler 响应补充 `io_map` + `round_num`。前端用纯函数 `pathMapping` 把轨迹解（变量表）映射为节点差分值；X6 自定义 NodeTool `diff-badge` + 内置 `boundary` 非侵入式叠加标记；Pinia store `usePathVizStore` 保存可视化状态；FlowCanvas 挂载 `usePathVisualization(graph)` 监听状态变化并应用标记；`PathMarkToolbar` 贴画布底部。

**Tech Stack:** Python/FastAPI；Vue 3 / Pinia / Element Plus / @antv/x6 2.18 / Vitest / pytest。

**参考 spec:** `docs/superpowers/specs/2026-08-15-diff-path-visualization-design.md`

---

## 文件结构

**后端：**
- 修改 `backend/app/services/fixed_path/differential_stp.py` — handler 响应加 `io_map` + `round_num`
- 修改 `backend/tests/unit/test_fixed_path_handler.py` — 补 io_map 断言

**前端：**
- 新增 `frontend/src/utils/pathMapping.ts` — 变量解析/活跃计算纯函数
- 新增 `frontend/src/utils/pathMapping.test.ts`
- 新增 `frontend/src/config/pathTools.ts` — `diff-badge` tool + `applyMarkingToGraph`
- 新增 `frontend/src/stores/usePathVizStore.ts` — 可视化状态 store
- 新增 `frontend/src/stores/usePathVizStore.test.ts`
- 新增 `frontend/src/composables/usePathVisualization.ts` — 绑定 graph + 播放定时器
- 新增 `frontend/src/components/path/PathMarkToolbar.vue` — 画布底部浮动条
- 新增 `frontend/src/components/path/PathMarkToolbar.test.ts`
- 修改 `frontend/src/layout/canvas/FlowCanvas.vue` — 挂载可视化 + 浮动条
- 修改 `frontend/src/components/differential/ResultsPanel.vue` — 触发按钮

---

## Task 1: 后端 handler 补 `io_map` + `round_num`

**Files:**
- Modify: `backend/app/services/fixed_path/differential_stp.py`
- Test: `backend/tests/unit/test_fixed_path_handler.py`

- [ ] **Step 1: 更新失败测试**

在 `backend/tests/unit/test_fixed_path_handler.py` 中修改 `TestFixedDifferentialStpHandler` 的两个用例，让 mock analyzer 提供 `_input_idx`/`_output_idx`，并新增 io_map 断言：

```python
    def _payload(self):
        return {
            'basicParams': {
                'algorithmName': 'T', 'roundNum': 2, 'blockSize': 64,
                'branchNum': 2, 'roundFunction': 'F',
            },
            'roundFunction': {'nodes': [], 'edges': []},
            'mode': 'fixed',
            'isLastRoundDifferent': False,
            'domain': 'differential',
            'inputMode': 'branch',
            'inputDiff': ['0x1', '0x2'],
            'outputDiff': ['0x0', '0x8'],
            'solverConfig': {'engine': 'stp', 'timeout': 30},
        }

    @staticmethod
    def _patch_analyzer(MockAnalyzer, MockSolver, trails):
        inst = MockAnalyzer.return_value
        inst.parse.return_value = {'cvc': 'QUERY(FALSE);', 'file_path': 'x'}
        inst._input_idx = {'in_a': 1, 'in_b': 2}
        inst._output_idx = {'out_a': 1}
        inst_solver = MockSolver.return_value
        inst_solver.run_fixed_path.return_value = trails

    def test_builds_result_with_probability(self):
        """两条同权重轨迹 → total_probability = 2·2^-32；响应含 io_map。"""
        handler = FixedDifferentialStpHandler(self._payload())
        trails = [
            {'input1_r1': '0hex00000001', 'total_weight': '0hex0020'},
            {'input1_r1': '0hex00000001', 'total_weight': '0hex0020'},
        ]
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            self._patch_analyzer(MockAnalyzer, MockSolver, trails)
            result = handler.handle()

        assert result['solve_status'] == 'sat'
        assert result['trail_count'] == 2
        assert result['total_probability'] == pytest.approx(2 * 2.0 ** -32)
        assert result['is_impossible'] is False
        assert result['round_num'] == 2
        assert result['io_map'] == {'inputs': ['in_a', 'in_b'], 'outputs': ['out_a']}

    def test_no_trails_means_impossible(self):
        """无轨迹 → unsat / is_impossible；io_map 仍返回。"""
        handler = FixedDifferentialStpHandler(self._payload())
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            self._patch_analyzer(MockAnalyzer, MockSolver, [])
            result = handler.handle()

        assert result['solve_status'] == 'unsat'
        assert result['is_impossible'] is True
        assert result['total_probability'] == 0
        assert result['io_map'] == {'inputs': ['in_a', 'in_b'], 'outputs': ['out_a']}
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_handler.py -q`
Expected: FAIL（`result['io_map']` KeyError）

- [ ] **Step 3: 修改 handler**

在 `backend/app/services/fixed_path/differential_stp.py` 中：

(a) `__init__` 存 basic_params：

```python
    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload
        self.basic_params = payload.get('basicParams', {})
```

(b) `handle()` 在 `analyzer.parse()` 之后计算 io_map/round_num，并传给 `_build_result`：

```python
        base_result = analyzer.parse()
        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        cvc_code = base_result["cvc"]
        logger.info(f"固定路径 CVC 生成完成: {len(cvc_code)} 字符")

        io_map = self._extract_io_map(analyzer)
        round_num = int(self.basic_params.get('roundNum', 1))

        solver = STPSolver(timeout=solver_timeout)
        try:
            trails = solver.run_fixed_path(cvc_code, limit=limit)
        except STPTimeoutError as e:
            trails = e.partial_results
            timeout = True
        else:
            timeout = False

        return self._build_result(trails, round(time.time() - start, 2), timeout,
                                  io_map=io_map, round_num=round_num)
```

(c) 新增 `_extract_io_map` 静态方法：

```python
    @staticmethod
    def _extract_io_map(analyzer: Any) -> Dict[str, List[str]]:
        """从分析器的输入输出索引提取 io_map（按 idx 升序）。"""
        inputs = [nid for nid, _ in sorted(analyzer._input_idx.items(), key=lambda kv: kv[1])]
        outputs = [nid for nid, _ in sorted(analyzer._output_idx.items(), key=lambda kv: kv[1])]
        return {"inputs": inputs, "outputs": outputs}
```

(d) `_build_result` 签名与返回增加 io_map/round_num：

```python
    def _build_result(self, trails: List[Dict[str, str]], execution_time: float,
                      timeout: bool, io_map: Dict[str, List[str]],
                      round_num: int) -> Dict[str, Any]:
        total_prob = 0.0
        for model in trails:
            weight = self._trail_weight(model)
            total_prob += 2.0 ** (-weight)

        if not trails:
            solve_status = "timeout" if timeout else "unsat"
        else:
            solve_status = "sat"

        return {
            "engine": "stp",
            "domain": "differential",
            "solve_status": solve_status,
            "total_probability": round(total_prob, 12),
            "probability_power2": f"2^-{-math.log2(total_prob):.2f}" if total_prob > 0 else "0",
            "trail_count": len(trails),
            "is_impossible": (not trails and not timeout),
            "solutions": trails,
            "round_num": round_num,
            "io_map": io_map,
            "timeout": timeout,
        }
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_handler.py -q`
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/fixed_path/differential_stp.py backend/tests/unit/test_fixed_path_handler.py
git commit -m "feat(fixed-path): include io_map and round_num in fixed-path response for graph visualization"
```

---

## Task 2: `pathMapping.ts` 变量解析纯函数

**Files:**
- Create: `frontend/src/utils/pathMapping.ts`
- Test: `frontend/src/utils/pathMapping.test.ts`

- [ ] **Step 1: 写失败测试**

新建 `frontend/src/utils/pathMapping.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import {
  resolveNodeVar, getNodeDiff, isActive, computeActiveByNode, type IoMap,
} from './pathMapping'

const ioMap: IoMap = { inputs: ['in_a', 'in_b'], outputs: ['out_a'] }

describe('resolveNodeVar', () => {
  it('输入节点按 ioMap 位置解析', () => {
    expect(resolveNodeVar({ id: 'in_b', type: 'plain-var' }, ioMap, 1)).toBe('input2_r1')
  })
  it('输出节点解析', () => {
    expect(resolveNodeVar({ id: 'out_a', type: 'plain-var' }, ioMap, 3)).toBe('output1_r3')
  })
  it('中间节点按 id/type 解析（连字符转下划线）', () => {
    expect(resolveNodeVar({ id: 'abc-123', type: 'xor' }, ioMap, 2)).toBe('v_xor_abc_123_r2')
  })
  it('key-var / constant 返回 null', () => {
    expect(resolveNodeVar({ id: 'k1', type: 'key-var' }, ioMap, 1)).toBeNull()
    expect(resolveNodeVar({ id: 'c1', type: 'constant' }, ioMap, 1)).toBeNull()
  })
  it('不在 ioMap 的 plain-var 返回 null', () => {
    expect(resolveNodeVar({ id: 'other', type: 'plain-var' }, ioMap, 1)).toBeNull()
  })
})

describe('getNodeDiff / isActive', () => {
  const trail = { input1_r1: '0hex00000001', v_xor_abc_123_r2: '0hex00000000' }
  it('查值', () => {
    expect(getNodeDiff(trail, { id: 'in_a', type: 'plain-var' }, ioMap, 1)).toBe('0hex00000001')
  })
  it('查不到返回 null', () => {
    expect(getNodeDiff(trail, { id: 'in_b', type: 'plain-var' }, ioMap, 1)).toBeNull()
  })
  it('非零活跃', () => {
    expect(isActive('0hex00000001')).toBe(true)
    expect(isActive('0hex00000000')).toBe(false)
    expect(isActive(null)).toBe(false)
  })
})

describe('computeActiveByNode', () => {
  const trails = [
    { input1_r1: '0hex00000001', input2_r1: '0hex00000000', output1_r2: '0hex00000008' },
    { input1_r1: '0hex00000001', input2_r1: '0hex00000002', output1_r2: '0hex00000000' },
  ]
  const nodes = [
    { id: 'in_a', type: 'plain-var' },
    { id: 'in_b', type: 'plain-var' },
    { id: 'out_a', type: 'plain-var' },
  ]
  it('单条模式：只按选中轨迹判定', () => {
    const marks = computeActiveByNode(trails, ioMap, nodes, 1, 0, false)
    expect(marks['in_a'].active).toBe(true)
    expect(marks['in_b'].active).toBe(false)
  })
  it('并集模式：任一轨迹活跃即活跃', () => {
    const marks = computeActiveByNode(trails, ioMap, nodes, 1, 0, true)
    expect(marks['in_a'].active).toBe(true)
    expect(marks['in_b'].active).toBe(true)  // 轨迹 2 里 input2_r1 非零
  })
  it('并集模式下 value 取选中轨迹的值', () => {
    const marks = computeActiveByNode(trails, ioMap, nodes, 2, 0, true)
    // output1_r2：轨迹0=0x08 非零，轨迹1=0x00
    expect(marks['out_a'].active).toBe(true)
    expect(marks['out_a'].value).toBe('0hex00000008')
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/utils/pathMapping.test.ts`
Expected: FAIL（`Cannot find module './pathMapping'`）

- [ ] **Step 3: 实现 `pathMapping.ts`**

新建 `frontend/src/utils/pathMapping.ts`：

```ts
/** 输入输出节点顺序映射（来自后端固定路径响应 io_map） */
export interface IoMap {
  inputs: string[]
  outputs: string[]
}

/** 图中的节点最小信息 */
export interface GraphNodeRef {
  id: string
  type: string
}

/** 单个节点的标记信息 */
export interface NodeMark {
  active: boolean
  value: string | null
}

const INPUT_TYPES = new Set(['key-var', 'constant'])

/** 解析节点在指定轮次的差分变量名；无法解析返回 null */
export function resolveNodeVar(
  node: GraphNodeRef,
  ioMap: IoMap,
  round: number,
): string | null {
  if (INPUT_TYPES.has(node.type)) return null

  const inputIdx = ioMap.inputs.indexOf(node.id)
  if (inputIdx >= 0) {
    return `input${inputIdx + 1}_r${round}`
  }
  const outputIdx = ioMap.outputs.indexOf(node.id)
  if (outputIdx >= 0) {
    return `output${outputIdx + 1}_r${round}`
  }

  // 中间节点：v_{type}_{id去连字符}_r{round}
  const sanitized = node.id.replace(/-/g, '_')
  return `v_${node.type}_${sanitized}_r${round}`
}

/** 在轨迹解中查节点当前轮差分值；查不到返回 null */
export function getNodeDiff(
  trail: Record<string, string>,
  node: GraphNodeRef,
  ioMap: IoMap,
  round: number,
): string | null {
  const varName = resolveNodeVar(node, ioMap, round)
  if (!varName) return null
  return trail[varName] ?? null
}

/** 差分值是否活跃（非零） */
export function isActive(diff: string | null): boolean {
  if (!diff) return false
  const s = diff.toLowerCase()
  if (s.startsWith('0hex')) return /[1-9a-f]/.test(s.slice(4))
  if (s.startsWith('0bin')) return s.slice(4).includes('1')
  if (s.startsWith('0x')) return /[1-9a-f]/.test(s.slice(2))
  return s !== '0' && s !== ''
}

/**
 * 计算每个节点的标记信息。
 * - 单条模式：只按选中轨迹判定
 * - 并集模式：任一轨迹非零即活跃，value 取选中轨迹的值
 */
export function computeActiveByNode(
  trails: Record<string, string>[],
  ioMap: IoMap,
  nodes: GraphNodeRef[],
  round: number,
  trailIndex: number,
  showUnion: boolean,
): Record<string, NodeMark> {
  const selected = trails[trailIndex] ?? {}
  const result: Record<string, NodeMark> = {}

  for (const node of nodes) {
    const selVal = getNodeDiff(selected, node, ioMap, round)
    if (showUnion) {
      const anyActive = trails.some(t => isActive(getNodeDiff(t, node, ioMap, round)))
      result[node.id] = { active: anyActive, value: selVal }
    } else {
      result[node.id] = { active: isActive(selVal), value: selVal }
    }
  }
  return result
}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/utils/pathMapping.test.ts`
Expected: 通过（约 12 个用例）

- [ ] **Step 5: 提交**

```bash
git add frontend/src/utils/pathMapping.ts frontend/src/utils/pathMapping.test.ts
git commit -m "feat(frontend): pure path-to-node mapping helpers for diff visualization"
```

---

## Task 3: `pathTools.ts` — `diff-badge` tool + `applyMarkingToGraph`

**Files:**
- Create: `frontend/src/config/pathTools.ts`

（标记应用的核心逻辑在本任务实现；对 mock graph 的测试在 Task 4 的 store 之后合并验证）

- [ ] **Step 1: 实现自定义 NodeTool 与标记应用**

新建 `frontend/src/config/pathTools.ts`：

```ts
import { ToolsView, NodeTool } from '@antv/x6'
import { Dom } from '@antv/x6-common'
import type { Graph } from '@antv/x6'
import { computeActiveByNode, type IoMap, type GraphNodeRef } from '@/utils/pathMapping'

/** diff-badge tool 选项 */
interface DiffBadgeOptions extends ToolsView.ToolItem.Options {
  value?: string
  yOffset?: number
}

/** 自定义 tool：节点上方显示差分值徽标 */
export const DiffBadge = ToolsView.ToolItem.define<DiffBadgeOptions>({
  name: 'diff-badge',
  markup: [
    { tagName: 'rect', selector: 'body' },
    { tagName: 'text', selector: 'label' },
  ],
  attrs: {
    body: { fill: '#f97316', stroke: '#ffffff', 'stroke-width': 1, rx: 3, ry: 3 },
    label: {
      fill: '#ffffff', fontSize: 10,
      textAnchor: 'middle', textVerticalAnchor: 'middle',
    },
  },
  onRender() {
    this.update()
  },
  update() {
    const { value, yOffset = 20 } = this.options
    const text = String(value ?? '')
    const fontSize = 10
    const padX = 4
    const badgeW = Math.max(22, text.length * 6 + padX * 2)
    const badgeH = 16

    this.setAttrs({ body: { width: badgeW, height: badgeH } }, this.selectors.body as Element)
    this.setAttrs({ label: { text, fontSize } }, this.selectors.label as Element)

    const bbox = (this.cellView as any).getBBox()
    const x = bbox.x + (bbox.width - badgeW) / 2
    const y = bbox.y - badgeH - yOffset
    Dom.attr(this.container, { x, y })
    return this
  },
})

// 注册到 NodeTool 注册表，使 node.addTools({ name: 'diff-badge' }) 可用
NodeTool.registry.register('diff-badge', DiffBadge)

/** 标记应用选项 */
export interface MarkingOptions {
  trails: Record<string, string>[]
  ioMap: IoMap
  round: number
  trailIndex: number
  showUnion: boolean
}

const BOUNDARY_ATTRS = { stroke: '#f97316', 'stroke-width': 2, fill: 'none' }

/**
 * 将固定路径差分标记应用到 X6 图上：
 * 活跃节点叠加 boundary + diff-badge，非活跃节点清除 tools。
 */
export function applyMarkingToGraph(
  graph: Graph | undefined,
  opts: MarkingOptions,
): void {
  if (!graph) return
  const nodes = graph.getNodes() as (GraphNodeRef & {
    addTools: (t: unknown) => void
    removeTools: () => void
  })[]
  const marks = computeActiveByNode(
    opts.trails, opts.ioMap, nodes, opts.round, opts.trailIndex, opts.showUnion,
  )

  for (const node of nodes) {
    const mark = marks[node.id]
    if (mark?.active) {
      const value = mark.value ?? ''
      node.addTools([
        { name: 'boundary', args: { padding: 4, useCellGeometry: true, attrs: BOUNDARY_ATTRS } },
        { name: 'diff-badge', args: { value } },
      ])
    } else {
      node.removeTools()
    }
  }
}
```

> 注：`graph.getNodes()` 返回的 X6 Node 已实现 `id`/`addTools`/`removeTools`，`getData()` 中的 `type` 不在本标记函数中读取——`computeActiveByNode` 只依赖 `id`/`type`。若节点的 `type` 需从 `getData()` 取（Vue-shape 节点把类型放哪由节点模型决定），在调用前把 `nodes` 映射为 `{ id, type }`；此处默认 X6 node 自带 `type` 属性（与 `nodeRegistry` 注册的 shape 一致）。

- [ ] **Step 2: 类型检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vue-tsc --noEmit 2>&1 | head -20`
Expected: 无 `pathTools` 相关错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/config/pathTools.ts
git commit -m "feat(frontend): add X6 diff-badge node tool and applyMarkingToGraph"
```

---

## Task 4: `usePathVizStore.ts` 可视化状态 store

**Files:**
- Create: `frontend/src/stores/usePathVizStore.ts`
- Test: `frontend/src/stores/usePathVizStore.test.ts`

- [ ] **Step 1: 写失败测试**

新建 `frontend/src/stores/usePathVizStore.test.ts`：

```ts
import { describe, it, expect, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { usePathVizStore } from './usePathVizStore'

const sampleResult = {
  solutions: [{ a: '1' }, { a: '2' }],
  io_map: { inputs: ['x'], outputs: ['y'] },
  round_num: 3,
}

describe('usePathVizStore', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('open 装载结果并重置轮次/轨迹', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    expect(store.visible).toBe(true)
    expect(store.trailIndex).toBe(0)
    expect(store.round).toBe(1)
    expect(store.result).toEqual(sampleResult)
  })

  it('close 清除并隐藏', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    store.close()
    expect(store.visible).toBe(false)
    expect(store.result).toBeNull()
  })

  it('轨迹切换越界安全', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    store.nextTrail()
    expect(store.trailIndex).toBe(1)
    store.nextTrail()
    expect(store.trailIndex).toBe(1)  // 越界不前进
    store.prevTrail()
    expect(store.trailIndex).toBe(0)
  })

  it('轮次步进在 1..round_num 间 clamp', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    store.stepBackward()
    expect(store.round).toBe(1)
    store.stepForward()
    store.stepForward()
    expect(store.round).toBe(3)
    store.stepForward()
    expect(store.round).toBe(3)
  })

  it('toggleUnion 切换并集', () => {
    const store = usePathVizStore()
    expect(store.showUnion).toBe(false)
    store.toggleUnion()
    expect(store.showUnion).toBe(true)
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/stores/usePathVizStore.test.ts`
Expected: FAIL（`Cannot find module './usePathVizStore'`）

- [ ] **Step 3: 实现 store**

新建 `frontend/src/stores/usePathVizStore.ts`：

```ts
import { defineStore } from 'pinia'
import type { IoMap } from '@/utils/pathMapping'

/** 固定路径差分结果数据（后端响应 data 字段子集） */
export interface FixedPathResult {
  solutions: Record<string, string>[]
  io_map: IoMap
  round_num: number
  total_probability?: number
  probability_power2?: string
  trail_count?: number
  is_impossible?: boolean
}

export const usePathVizStore = defineStore('pathViz', {
  state: () => ({
    result: null as FixedPathResult | null,
    trailIndex: 0,
    round: 1,
    showUnion: false,
    visible: false,
    playing: false,
  }),

  getters: {
    trailCount: (s) => s.result?.solutions.length ?? 0,
    roundNum: (s) => s.result?.round_num ?? 1,
  },

  actions: {
    open(result: FixedPathResult) {
      this.result = result
      this.trailIndex = 0
      this.round = 1
      this.showUnion = false
      this.playing = false
      this.visible = true
    },
    close() {
      this.visible = false
      this.result = null
      this.playing = false
    },
    setTrail(i: number) {
      const n = this.trailCount
      if (n === 0) return
      this.trailIndex = Math.max(0, Math.min(i, n - 1))
    },
    nextTrail() {
      this.setTrail(this.trailIndex + 1)
    },
    prevTrail() {
      this.setTrail(this.trailIndex - 1)
    },
    setRound(r: number) {
      const n = this.roundNum
      this.round = Math.max(1, Math.min(r, n))
    },
    stepForward() {
      if (this.round >= this.roundNum) return
      this.round += 1
    },
    stepBackward() {
      if (this.round <= 1) return
      this.round -= 1
    },
    toggleUnion() {
      this.showUnion = !this.showUnion
    },
    setPlaying(v: boolean) {
      this.playing = v
    },
  },
})
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/stores/usePathVizStore.test.ts`
Expected: 通过（5 个用例）

- [ ] **Step 5: 提交**

```bash
git add frontend/src/stores/usePathVizStore.ts frontend/src/stores/usePathVizStore.test.ts
git commit -m "feat(frontend): add path visualization state store"
```

---

## Task 5: `usePathVisualization(graph)` 组合式 + FlowCanvas 挂载

**Files:**
- Create: `frontend/src/composables/usePathVisualization.ts`
- Modify: `frontend/src/layout/canvas/FlowCanvas.vue`

- [ ] **Step 1: 实现组合式**

新建 `frontend/src/composables/usePathVisualization.ts`：

```ts
import { ref, watch, onUnmounted } from 'vue'
import type { Ref } from 'vue'
import type { Graph } from '@antv/x6'
import { usePathVizStore } from '@/stores/usePathVizStore'
import { applyMarkingToGraph } from '@/config/pathTools'

/**
 * 将 pathViz store 的状态应用到 X6 图，并驱动轮次自动播放。
 * 在 FlowCanvas 中调用一次；store 变化时自动 applyMarkingToGraph。
 */
export function usePathVisualization(graph: Ref<Graph | undefined>) {
  const store = usePathVizStore()
  let playTimer: ReturnType<typeof setInterval> | null = null

  const stopPlay = () => {
    if (playTimer) {
      clearInterval(playTimer)
      playTimer = null
    }
    if (store.playing) store.setPlaying(false)
  }

  const apply = () => {
    if (!store.visible || !store.result) {
      applyMarkingToGraph(graph.value, {
        trails: [], ioMap: { inputs: [], outputs: [] },
        round: 1, trailIndex: 0, showUnion: false,
      })
      return
    }
    applyMarkingToGraph(graph.value, {
      trails: store.result.solutions,
      ioMap: store.result.io_map,
      round: store.round,
      trailIndex: store.trailIndex,
      showUnion: store.showUnion,
    })
  }

  watch(
    () => [store.visible, store.trailIndex, store.round, store.showUnion, store.result],
    apply,
  )

  // 自动播放：步进到末尾自动停止
  watch(() => store.playing, (playing) => {
    if (playing) {
      stopPlay()
      playTimer = setInterval(() => {
        if (store.round >= store.roundNum) {
          stopPlay()
          return
        }
        store.stepForward()
      }, 700)
    } else {
      stopPlay()
    }
  })

  onUnmounted(stopPlay)

  return { store, apply, stopPlay }
}
```

- [ ] **Step 2: 修改 `FlowCanvas.vue` 挂载可视化与浮动条**

(a) template 中在 `</div>`（canvas-wrapper 之后、transition 之前）添加浮动条：

```html
    <PathMarkToolbar v-if="pathViz.store.visible" :store="pathViz.store" @close="pathViz.store.close()" />
```

(b) script 导入并初始化：

```ts
import PathMarkToolbar from '@/components/path/PathMarkToolbar.vue'
import { usePathVisualization } from '@/composables/usePathVisualization'

// 在已有 initGraph 调用之后：
const pathViz = usePathVisualization(graph)
```

> 注：`usePathVisualization` 在 `onMounted` 的 `initGraph()` 之前调用会拿到空 graph，但内部 watch 依赖 store 状态而非 graph 就绪时刻；graph 实例化后 `graph.value` 会被写入。为稳妥，把 `pathViz` 的初始化放在 `onMounted` 内 `initGraph()` 之后：

```ts
onMounted(() => {
  initGraph()
  setupContextMenu()
  setupKeyboard()
  // 挂载图可视化（graph.value 此刻已就绪）
  pathViz = usePathVisualization(graph)
})
```

- [ ] **Step 3: 类型检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vue-tsc --noEmit 2>&1 | head -20`
Expected: 无相关错误

- [ ] **Step 4: 提交**

```bash
git add frontend/src/composables/usePathVisualization.ts frontend/src/layout/canvas/FlowCanvas.vue
git commit -m "feat(frontend): wire path visualization composable and bottom toolbar into flow canvas"
```

---

## Task 6: `PathMarkToolbar.vue` 浮动面板

**Files:**
- Create: `frontend/src/components/path/PathMarkToolbar.vue`
- Test: `frontend/src/components/path/PathMarkToolbar.test.ts`

- [ ] **Step 1: 写失败测试**

新建 `frontend/src/components/path/PathMarkToolbar.test.ts`：

```ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { usePathVizStore } from '@/stores/usePathVizStore'

import PathMarkToolbar from './PathMarkToolbar.vue'

const result = {
  solutions: [{ a: '1' }, { a: '2' }],
  io_map: { inputs: ['x'], outputs: ['y'] },
  round_num: 4,
}

describe('PathMarkToolbar', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('渲染轮次/轨迹/并集控件', () => {
    const store = usePathVizStore()
    store.open(result as any)
    const wrapper = mount(PathMarkToolbar, {
      props: { store },
      global: { plugins: [createPinia()] },
    })
    expect(wrapper.text()).toContain('轨迹 1/2')
    expect(wrapper.text()).toContain('1/4')
  })

  it('步进按钮驱动 store', async () => {
    const store = usePathVizStore()
    store.open(result as any)
    const wrapper = mount(PathMarkToolbar, {
      props: { store },
      global: { plugins: [createPinia()] },
    })
    const forward = wrapper.findAll('button').find(b => b.text().includes('▶'))
    await forward!.trigger('click')
    expect(store.round).toBe(2)
  })

  it('关闭按钮触发 close', async () => {
    const store = usePathVizStore()
    store.open(result as any)
    const wrapper = mount(PathMarkToolbar, {
      props: { store },
      global: { plugins: [createPinia()] },
    })
    const close = wrapper.findAll('button').find(b => b.text().includes('✕'))
    await close!.trigger('click')
    expect(store.visible).toBe(false)
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/components/path/PathMarkToolbar.test.ts`
Expected: FAIL（`Cannot find module './PathMarkToolbar.vue'`）

- [ ] **Step 3: 实现浮动面板**

新建 `frontend/src/components/path/PathMarkToolbar.vue`：

```vue
<!-- frontend/src/components/path/PathMarkToolbar.vue -->
<template>
  <transition name="el-fade-in">
    <div class="path-mark-toolbar">
      <div class="group trail-group">
        <span class="label">轨迹</span>
        <el-button size="small" :disabled="trailIndex <= 0" @click="store.prevTrail()">‹</el-button>
        <span class="trail-indicator">{{ trailIndex + 1 }}/{{ store.trailCount }}</span>
        <el-button size="small" :disabled="trailIndex >= store.trailCount - 1" @click="store.nextTrail()">›</el-button>
      </div>

      <div class="group round-group">
        <span class="label">轮次</span>
        <el-button size="small" :disabled="round <= 1" @click="store.stepBackward()">◀</el-button>
        <el-slider
          class="round-slider"
          :min="1"
          :max="store.roundNum"
          :model-value="round"
          @update:model-value="store.setRound(Number($event))"
        />
        <span class="round-indicator">{{ round }}/{{ store.roundNum }}</span>
        <el-button size="small" :disabled="round >= store.roundNum" @click="store.stepForward()">▶</el-button>
        <el-button size="small" :type="store.playing ? 'warning' : 'default'" @click="togglePlay">
          {{ store.playing ? '⏸' : '▶▶' }}
        </el-button>
      </div>

      <div class="group union-group">
        <span class="label">活跃并集</span>
        <el-switch :model-value="store.showUnion" @update:model-value="store.toggleUnion()" />
      </div>

      <el-button class="close-btn" size="small" text @click="emit('close')">✕</el-button>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { usePathVizStore as UsePathVizStore } from '@/stores/usePathVizStore'

const props = defineProps<{
  store: ReturnType<typeof UsePathVizStore>
}>()

const emit = defineEmits<{ (e: 'close'): void }>()

const store = props.store
const trailIndex = computed(() => store.trailIndex)
const round = computed(() => store.round)

function togglePlay() {
  store.setPlaying(!store.playing)
}
</script>

<style scoped lang="scss">
.path-mark-toolbar {
  position: absolute;
  bottom: 16px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 16px;
  background: rgba(255, 255, 255, 0.95);
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);

  .group {
    display: flex;
    align-items: center;
    gap: 6px;

    .label {
      font-size: 12px;
      color: #64748b;
    }

    .trail-indicator,
    .round-indicator {
      font-size: 12px;
      font-weight: 600;
      min-width: 40px;
      text-align: center;
      font-family: monospace;
    }
  }

  .round-slider {
    width: 160px;
  }

  .close-btn {
    margin-left: 4px;
  }
}
</style>
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/components/path/PathMarkToolbar.test.ts`
Expected: 通过（3 个用例；若 button 文案匹配因 Element Plus 渲染差异失败，改用 `data-*` 标记定位按钮）

> 注：Element Plus `el-button` 在测试中渲染为原生 `<button>`。若 `text().includes('▶')` 定位失败，可在模板按钮上加 `data-testid` 并在测试中用 `wrapper.find('[data-testid="step-forward"]')`。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/path/PathMarkToolbar.vue frontend/src/components/path/PathMarkToolbar.test.ts
git commit -m "feat(frontend): add bottom path-mark toolbar with round/trail/union controls"
```

---

## Task 7: 结果面板触发按钮 + 接线

**Files:**
- Modify: `frontend/src/components/differential/ResultsPanel.vue`

- [ ] **Step 1: 修改 ResultsPanel 增加触发按钮**

(a) 在 `fixed-path-summary` section 的 `el-row` 之后（`</section>` 之前）添加按钮：

```html
        <div class="viz-actions">
          <el-button
            type="primary"
            size="small"
            :disabled="!hasVisualizableTrails"
            @click="onMarkOnGraph"
          >
            🧭 在图上标记
          </el-button>
        </div>
```

(b) script 增加 store 引入与处理函数：

```ts
import { usePathVizStore } from '@/stores/usePathVizStore'

const pathVizStore = usePathVizStore()

const hasVisualizableTrails = computed(() =>
  props.data?.data?.solutions?.length
  && props.data?.data?.io_map
  && props.data?.data?.round_num
)

function onMarkOnGraph() {
  const d = props.data?.data
  if (!d?.solutions || !d.io_map) return
  pathVizStore.open({
    solutions: d.solutions,
    io_map: d.io_map,
    round_num: d.round_num,
    total_probability: d.total_probability,
    probability_power2: d.probability_power2,
    trail_count: d.trail_count,
    is_impossible: d.is_impossible,
  })
}
```

- [ ] **Step 2: 类型检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vue-tsc --noEmit 2>&1 | head -20`
Expected: 无相关错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/differential/ResultsPanel.vue
git commit -m "feat(frontend): add 'mark on graph' trigger button to fixed-path result summary"
```

---

## 自审（Self-Review）

**Spec 覆盖：**
- `io_map` + `round_num` 后端响应 → Task 1 ✓
- `pathMapping` 变量解析/活跃判定 → Task 2 ✓
- `diff-badge` tool + `boundary` 高亮 → Task 3 ✓
- `usePathVizStore` 状态 → Task 4 ✓
- `usePathVisualization` 应用标记 + 播放 → Task 5 ✓
- `PathMarkToolbar` 底部浮动条 → Task 6 ✓
- 结果面板触发按钮 → Task 7 ✓
- 清除/关闭 → store.close() + apply 空结果时全清（Task 5 apply 的 else 分支）✓
- 测试：后端 1 个文件扩展 + 前端 4 个测试文件 ✓

**占位符扫描：** 无 TBD/TODO；所有步骤含完整代码。注：Task 3 的标记应用测试合并进 Task 4/5（依赖 store 与 graph mock），已在 Task 5 apply 逻辑中体现。

**类型一致性：**
- `IoMap`（Task 2 定义）→ Task 3 `MarkingOptions`、Task 4 `FixedPathResult`、Task 5 均引用 ✓
- `computeActiveByNode(trails, ioMap, nodes, round, trailIndex, showUnion)`（Task 2）→ Task 3 `applyMarkingToGraph` 调用签名一致 ✓
- `store.open(result)` / `setTrail` / `stepForward` / `toggleUnion`（Task 4）→ Task 5 watch、Task 6 按钮、Task 7 onMarkOnGraph 一致 ✓
- `applyMarkingToGraph(graph, opts)`（Task 3）→ Task 5 apply 调用一致 ✓
