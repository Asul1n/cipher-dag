// frontend/src/components/results/DlResearchResult.test.ts
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import DlResearchResult from './DlResearchResult.vue'
import type {
  CorrelateResult,
  MaskScanResult,
  ThreeCutResult,
} from '@/api/analyze/dlResearch'

/* happy-dom 缺 ResizeObserver，el-table 主体不渲染——stub 成逐行 JSON
   （仓库先例：FixedModePanel.test 对重组件做同款隔离）。负相关着色在浏览器验收核实。 */
const elTableStub = {
  props: ['data'],
  template: '<div class="tbl-stub"><div v-for="row in data" :key="JSON.stringify(row)" class="row-stub">{{ JSON.stringify(row) }}</div></div>',
}

const correlate: CorrelateResult = {
  type: 'result', mode: 'keyed', mean: -0.0329, power2: '2^-4.8916',
  std: 0.00237, se: 0.000237, min: -0.0401, max: -0.0268, n: 100,
  elapsed_sec: 512.2,
}

const threeCut: ThreeCutResult = {
  type: 'result', c_total_keyless: 8.7954e-6, power2: '2^-16.795',
  params: { dx: '0211', dy: '0a04', lam: '60207020', r1: 3, rm: 6, r2: 2, mode: 'keyless' },
  rows: [
    { delta: '80008000', mu: '00020000', p: 0.015625, b: -0.000211, q: 0.5, c: -8.27e-7 },
  ],
  warnings: ['所有 p(δ)=0：给定 δ 在第 r₁ 轮边界计数为 0——δ 可能来自其他切点（导入切点与当前 r₁ 不一致）'],
  elapsed_sec: 220.5,
}

const maskScan: MaskScanResult = {
  type: 'result',
  singles: [{ mask: '00080000', c: 0.02, power2: '2^-5.64' }],
  pairs: [{ mask: '00080008', c: 0.00996, power2: '2^-6.649' }],
  extras: [],
  elapsed_sec: 380.1,
}

function mountWith(props: { result: CorrelateResult | ThreeCutResult | MaskScanResult; kind: 'correlate' | 'three-cut' | 'mask-scan' }) {
  return mount(DlResearchResult, {
    props,
    global: {
      plugins: [ElementPlus],
      stubs: { 'el-table': elTableStub },
    },
  })
}

describe('DlResearchResult', () => {
  it('correlate：显示均值/σ/CI 与 2^· 形式', () => {
    const w = mountWith({ result: correlate, kind: 'correlate' })
    expect(w.text()).toContain('2^-4.8916')
    expect(w.text()).toContain('100')
    expect(w.text()).toContain('keyed')
  })

  it('three-cut：行数据（δ/μ/p/b/q/c）与整段真值都渲染', () => {
    const w = mountWith({ result: threeCut, kind: 'three-cut' })
    expect(w.text()).toContain('2^-16.795')
    const rows = w.findAll('.row-stub')
    expect(rows).toHaveLength(1)
    expect(rows[0]!.text()).toContain('80008000')
    expect(rows[0]!.text()).toContain('00020000')
    expect(rows[0]!.text()).toContain('-0.000211')
  })

  it('three-cut：配置回显（Δ_in/λ_out/切分）与失配警告渲染', () => {
    const w = mountWith({ result: threeCut, kind: 'three-cut' })
    expect(w.text()).toContain('0211/0a04')
    expect(w.text()).toContain('7020/6020')
    expect(w.text()).toContain('3+6+2')
    expect(w.text()).toContain('所有 p(δ)=0')
  })

  it('three-cut：行按 |c| 降序排列（最优组合在前）', () => {
    const mixed: ThreeCutResult = {
      ...threeCut, warnings: undefined,
      rows: [
        { delta: '00000001', mu: '00000001', p: 0.5, b: 0.25, q: 0.5, c: 0.03125 },
        { delta: '80008000', mu: '00020000', p: 0.015625, b: -0.000211, q: 0.5, c: -8.27e-7 },
      ],
    }
    const w = mountWith({ result: mixed, kind: 'three-cut' })
    const rows = w.findAll('.row-stub')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('00000001')
    expect(rows[1]!.text()).toContain('80008000')
  })

  it('mask-scan：两比特/单比特掩码行与 |C| 渲染', () => {
    const w = mountWith({ result: maskScan, kind: 'mask-scan' })
    const rows = w.findAll('.row-stub')
    expect(rows).toHaveLength(2) // pairs 1 + singles 1（extras 空）
    expect(rows[0]!.text()).toContain('00080008')
    expect(rows[0]!.text()).toContain('2^-6.649')
    expect(rows[1]!.text()).toContain('00080000')
  })
})
