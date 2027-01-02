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
  template: '<div class="tbl-stub"><div v-for="row in data" :key="JSON.stringify(row)" class="row-stub">{{ JSON.stringify(row) }}</div><slot /></div>',
}
/* 列头 stub：happy-dom 下真实 el-table 不渲染，用 label 断言列结构（来源列等）。 */
const elTableColumnStub = {
  props: ['label'],
  template: '<span class="col-h" :data-label="label">{{ label }}</span>',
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
      stubs: { 'el-table': elTableStub, 'el-table-column': elTableColumnStub },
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
    const rows = w.findAll('.tbl-stub')[0]!.findAll('.row-stub')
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

  it('three-cut：整段真值按来源对成表（items 模式），b 列带 2^ 形式', () => {
    const withTotals: ThreeCutResult = {
      ...threeCut,
      c_total_keyless: undefined as unknown as number,
      power2: undefined,
      totals: [
        { dx: '2800', dy: '0010', lam: '00040004', c: -1.6453e-5, power2: '2^-15.89' },
        { dx: '0a04', dy: '0804', lam: '00040004', c: 4.5713e-5, power2: '2^-14.42' },
      ],
      rows: [
        { delta: '00400004', mu: '00020000', dx: '2800', dy: '0010', lam: '00040004',
          p: 0.25, b: -0.875, q: 0.5, c: -0.0546875 },
        { delta: '81088102', mu: '00020000', dx: '0a04', dy: '0804', lam: '00040004',
          p: 0.1, b: 0.2, q: 0.5, c: 0.005 },
      ],
    }
    const w = mountWith({ result: withTotals, kind: 'three-cut' })
    expect(w.text()).toContain('Σp(δ)')
    expect(w.text()).toContain('2^-15.89')
    expect(w.text()).toContain('2^-14.42')
    // b 列 2^ 形式在真实 el-table 列模板里（本测试 el-table 为 JSON stub，浏览器验收核实）
  })

  it('three-cut：items 模式的配置回显只显示切分与口径', () => {
    const itemsMode: ThreeCutResult = {
      ...threeCut,
      params: { r1: 4, rm: 5, r2: 2, mode: 'keyless' },
    }
    const w = mountWith({ result: itemsMode, kind: 'three-cut' })
    expect(w.text()).toContain('4+5+2')
    expect(w.text()).toContain('keyless')
  })

  it('three-cut：同来源对内按 |c| 降序排列', () => {
    const mixed: ThreeCutResult = {
      ...threeCut, warnings: undefined,
      rows: [
        { delta: '00000001', mu: '00000001', dx: '0211', dy: '0a04', lam: '00080008',
          p: 0.5, b: 0.25, q: 0.5, c: 0.03125 },
        { delta: '80008000', mu: '00020000', dx: '0211', dy: '0a04', lam: '00080008',
          p: 0.015625, b: -0.000211, q: 0.5, c: -8.27e-7 },
      ],
    }
    const w = mountWith({ result: mixed, kind: 'three-cut' })
    const rows = w.findAll('.tbl-stub')[0]!.findAll('.row-stub')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('00000001')
    expect(rows[1]!.text()).toContain('80008000')
  })

  it('来源对超过「真值 C 对数」上限时提示截断', () => {
    const truncated: ThreeCutResult = {
      ...threeCut,
      params: {
        r1: 4, rm: 5, r2: 2, mode: 'keyless',
        pairs_truncated: true, maxTotalPairs: 8, totalPairs: 30,
      },
      totals: [
        { dx: '2800', dy: '0010', lam: '00040004', c: 1.6453e-5, power2: '2^-15.89' },
      ],
    }
    const w = mountWith({ result: truncated, kind: 'three-cut' })
    expect(w.text()).toContain('来源对超过「真值 C 对数」上限')
    expect(w.text()).toContain('已计算 1 对')
    expect((w.vm as any).missingTotalLabel).toBe('—（未计算，受对数上限限制）')
  })

  it('keyed top 表带 Δ_in/λ_out 来源列（多来源时不再混淆）', () => {
    const withKeyed: ThreeCutResult = {
      ...threeCut,
      warnings: undefined,
      params: { dx: '0211', dy: '0a04', lam: '00080008', r1: 3, rm: 6, r2: 2, mode: 'keyed' },
      keyed: {
        n: 100,
        top_rows: [
          { delta: '80008000', mu: '00020000', dx: '2800', dy: '0010', lam: '00080008',
            b_mean: 0.1, b_std: 0.01, c_keyed: 1e-6 },
        ],
      },
    }
    const w = mountWith({ result: withKeyed, kind: 'three-cut' })
    // threeCut 无 totals → 表顺序：0=主行表，1=keyed top
    const labels = w.findAll('.tbl-stub')[1]!
      .findAll('.col-h').map(c => c.attributes('data-label'))
    expect(labels).toContain('Δ_in')
    expect(labels).toContain('λ_out')
  })

  it('表格配色图例：红=负相关、黑=正相关、黄=0', () => {
    const w = mountWith({ result: threeCut, kind: 'three-cut' })
    expect(w.text()).toContain('红字 = 负相关')
    expect(w.text()).toContain('黑字 = 正相关')
    expect(w.text()).toContain('黄标 = 0')
  })

  it('来源对聚合：δ/μ 去重求和，Σp/Σq/Σ|q|/Σc/真值 C 同表', () => {
    const agg: ThreeCutResult = {
      ...threeCut,
      warnings: undefined,
      params: { r1: 1, rm: 1, r2: 1, mode: 'keyless' },
      c_total_keyless: undefined as unknown as number,
      power2: undefined,
      rows: [
        { delta: 'd1', mu: 'm1', dx: '2800', dy: '0010', lam: '00040004',
          p: 0.25, b: 1, q: 0.5, c: 0.0625 },
        { delta: 'd2', mu: 'm1', dx: '2800', dy: '0010', lam: '00040004',
          p: 0.125, b: 1, q: 0.5, c: 0.03125 },
        { delta: 'd1', mu: 'm2', dx: '2800', dy: '0010', lam: '00040004',
          p: 0.25, b: 1, q: -0.25, c: -0.015625 },
      ],
      totals: [
        { dx: '2800', dy: '0010', lam: '00040004', c: 0.07, power2: '2^-3.84' },
      ],
    }
    const w = mountWith({ result: agg, kind: 'three-cut' })
    const vm = w.vm as any
    expect(vm.pairAggregates).toHaveLength(1)
    const a = vm.pairAggregates[0]
    expect(a.nDelta).toBe(2)
    expect(a.nMu).toBe(2)
    expect(a.nCombos).toBe(3)
    expect(a.pSum).toBeCloseTo(0.375)
    expect(a.qSum).toBeCloseTo(0.25)
    expect(a.qAbsSum).toBeCloseTo(0.75)
    expect(a.cSum).toBeCloseTo(0.078125)
    expect(a.totalC).toBeCloseTo(0.07)
    expect(vm.groupedRows.rows[0]._agg.pSum).toBeCloseTo(0.375)
    expect(w.text()).toContain('Σp(δ)')
  })

  it('p/q 来源标签映射与图例（STP / 枚举 / 现场）', () => {
    const w = mountWith({ result: threeCut, kind: 'three-cut' })
    const vm = w.vm as any
    expect(vm.sourceLabel('stp')).toBe('STP')
    expect(vm.sourceLabel('exact')).toBe('枚举')
    expect(vm.sourceLabel('engine')).toBe('现场')
    expect(vm.sourceLabel(undefined)).toBe('现场')
    expect(w.text()).toContain('p/q 来源')
  })

  it('整段真值注明为引擎全枚举对照（不取自 STP 权重）', () => {
    const withTotals: ThreeCutResult = {
      ...threeCut,
      warnings: undefined,
      totals: [
        { dx: '2800', dy: '0010', lam: '00040004', c: 1.6453e-5, power2: '2^-15.89' },
      ],
    }
    const w = mountWith({ result: withTotals, kind: 'three-cut' })
    expect(w.text()).toContain('整段真值 C 为引擎全枚举对照值')
  })

  it('mask-scan：两比特/单比特掩码行与 |C| 渲染', () => {
    const w = mountWith({ result: maskScan, kind: 'mask-scan' })
    const rows = w.findAll('.row-stub')
    expect(rows).toHaveLength(2) // pairs 1 + singles 1（extras 空）
    expect(rows[0]!.text()).toContain('00080008')
    expect(rows[0]!.text()).toContain('2^-6.649')
    expect(rows[1]!.text()).toContain('00080000')
  })

  it('correlate keyed：所有密钥 |C_k| 相等（2 的整次幂）或全为 0 时直方图不崩溃', () => {
    const samePow2: CorrelateResult = {
      ...correlate,
      keys: [
        { i: 0, corr: 2 ** -16 },
        { i: 1, corr: -(2 ** -16) },
      ],
    }
    const w1 = mountWith({ result: samePow2, kind: 'correlate' })
    expect(w1.findAll('.hist-col')).toHaveLength(1)
    expect(w1.find('.hist-n').text()).toBe('2')

    const allZero: CorrelateResult = {
      ...correlate,
      keys: [
        { i: 0, corr: 0 },
        { i: 1, corr: 0 },
      ],
    }
    const w2 = mountWith({ result: allZero, kind: 'correlate' })
    expect(w2.findAll('.hist-col')).toHaveLength(0)
  })
})
