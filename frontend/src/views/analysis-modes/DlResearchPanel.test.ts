// frontend/src/views/analysis-modes/DlResearchPanel.test.ts
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises, enableAutoUnmount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// 清理面板内轮询定时器，避免测试结束后 poll 再触发（unhandled rejection）
enableAutoUnmount(afterEach)

vi.mock('@/components/analysis/ConfigPageLayout.vue', () => ({
  default: { template: '<div><slot name="content" /><slot name="summary" /></div>' },
}))
vi.mock('@/components/analysis/ConfigCard.vue', () => ({
  default: { props: ['title', 'cardId', 'index'], template: '<div><slot /></div>' },
}))
vi.mock('@/components/analysis/ParamCard.vue', () => ({
  default: { props: ['label', 'hint'], template: '<div><span>{{ label }}</span><slot /></div>' },
}))
vi.mock('@/components/results/DlResearchResult.vue', () => ({
  default: { template: '<div data-testid="dl-research-result" />' },
}))

const {
  startCorrelateSpy, startThreeCutSpy, startDeltaDistSpy, startLinCorrSpy,
  getBaselinesSpy, getRuntimeSpy, getJobSpy,
  listInterruptedJobsSpy, resumeJobSpy, discardJobSpy,
} = vi.hoisted(() => ({
  startCorrelateSpy: vi.fn(),
  startThreeCutSpy: vi.fn(),
  startDeltaDistSpy: vi.fn(),
  startLinCorrSpy: vi.fn(),
  getBaselinesSpy: vi.fn(),
  getRuntimeSpy: vi.fn(),
  getJobSpy: vi.fn(),
  listInterruptedJobsSpy: vi.fn(),
  resumeJobSpy: vi.fn(),
  discardJobSpy: vi.fn(),
}))

vi.mock('@/api/analyze/dlResearch', async (importOriginal) => {
  const orig = await importOriginal<typeof import('@/api/analyze/dlResearch')>()
  return {
    ...orig,
    startCorrelate: startCorrelateSpy,
    startThreeCut: startThreeCutSpy,
    startDeltaDist: startDeltaDistSpy,
    startLinCorr: startLinCorrSpy,
    getBaselines: getBaselinesSpy,
    getRuntime: getRuntimeSpy,
    getJob: getJobSpy,
    listInterruptedJobs: listInterruptedJobsSpy,
    resumeJob: resumeJobSpy,
    discardJob: discardJobSpy,
  }
})

import DlResearchPanel from './DlResearchPanel.vue'

beforeEach(() => {
  localStorage.clear()
})

/** 构造 ImportTrailsDialog 的 confirm 载荷（candidates 逐条携带来源端；rounds = 来源轮数） */
function importPayload(
  values: string[],
  weightOf: Record<string, number>,
  meta: { x: string; y: string } | null,
  rounds: number,
) {
  return {
    values,
    candidates: values.map(v => ({ packed: v, weight: weightOf[v] ?? 0, src: meta })),
    meta,
    rounds,
  }
}

/* happy-dom 下 el-table 主体不渲染（缺 ResizeObserver）——JSON 行 stub（组件测试先例）。 */
const elTableStub = {
  props: ['data'],
  template: '<div class="tbl-stub"><div v-for="row in data" :key="JSON.stringify(row)" class="row-stub">{{ JSON.stringify(row) }}</div></div>',
}

function mountPanel() {
  return mount(DlResearchPanel, {
    global: { stubs: { 'el-table': elTableStub } },
  })
}

describe('DlResearchPanel', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startCorrelateSpy.mockReset().mockResolvedValue('job-1')
    startThreeCutSpy.mockReset().mockResolvedValue('job-2')
    getBaselinesSpy.mockReset().mockResolvedValue({
      cipher: 'Speck-32', note: '', entries: [
        { rounds: 8, kind: 'literature', source: 'LJC', config: { dx: '0040', dy: '0000', mx: '7020', my: '6020' }, value_power2: -5.4865, note: '文献最强 8 轮' },
      ],
    })
    getRuntimeSpy.mockReset().mockResolvedValue({ cpu_count: 8, default_jobs: 4, max_jobs: 8 })
    listInterruptedJobsSpy.mockReset().mockResolvedValue([])
    resumeJobSpy.mockReset().mockResolvedValue('job-resumed')
    discardJobSpy.mockReset().mockResolvedValue(undefined)
    getJobSpy.mockReset().mockResolvedValue({
      status: 'done', progress: 1,
      result: { type: 'result', mode: 'keyless', corr: 0.25, elapsed_sec: 1.2 },
      error: null,
    })
  })

  it('四步步骤条渲染，默认第 3 步（组合计算）', async () => {
    const w = mountPanel()
    await flushPromises()
    const steps = w.findAll('.step-btn')
    expect(steps.map((s) => s.text())).toEqual(['① 差分候选', '② 线性候选', '③ 组合计算', '④ 评测对比'])
    expect((w.vm as any).activeStep).toBe(3)
  })

  it('直算模式：POST correlate，参数含 includeTheory 与 mode', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.form.dx = '2800'
    vm.form.dy = '0010'
    vm.form.mx = '5820'
    vm.form.my = '4020'
    vm.form.rounds = 8
    vm.form.mode = 'keyed'
    await vm.submitCorrelate()
    await flushPromises()
    expect(startCorrelateSpy).toHaveBeenCalledWith(expect.objectContaining({
      inputDiff: { x: '2800', y: '0010' },
      mask: { x: '5820', y: '4020' },
      rounds: 8, mode: 'keyed', includeTheory: true,
      jobs: 4,
    }))
  })

  it('运行设置：并发 worker 随请求下发并写入 localStorage', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    expect(vm.runtimeJobs).toBe(4) // 来自 /runtime 的 default_jobs
    vm.runtimeJobs = 2
    await vm.$nextTick()
    expect(localStorage.getItem('dlr_jobs')).toBe('2')

    await vm.submitCorrelate()
    await flushPromises()
    expect(startCorrelateSpy).toHaveBeenCalledWith(expect.objectContaining({ jobs: 2 }))
  })

  it('未完成作业：继续调用 resume 并进入轮询', async () => {
    resumeJobSpy.mockResolvedValue('job-int')
    listInterruptedJobsSpy.mockResolvedValue([{
      job_id: 'job-int', subcommand: 'correlate', status: 'interrupted', progress: 0.25,
      stage: 'scan', params_summary: 'keyless 直算 4 轮 · Δ 0211/0a04 → λ 0008/0008',
      jobs: 4, rounds: 4, checkpoint_exists: true,
    }])
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    expect(vm.interruptedJobs).toHaveLength(1)
    expect(w.text()).toContain('后端重启后遗留的作业')

    await vm.resumeInterrupted(vm.interruptedJobs[0])
    await flushPromises()
    expect(resumeJobSpy).toHaveBeenCalledWith('job-int', 4)
    expect(vm.interruptedJobs).toHaveLength(0)
    expect(vm.resultKind).toBe('correlate')
    expect(vm.result).toBeTruthy()
  })

  it('未完成作业：三切作业续跑进入 three-cut 轮询', async () => {
    resumeJobSpy.mockResolvedValue('job-tc')
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: { type: 'result', rows: [], totals: [], elapsed_sec: 1 },
      error: null,
    })
    listInterruptedJobsSpy.mockResolvedValue([{
      job_id: 'job-tc', subcommand: 'three-cut', status: 'interrupted', progress: 0.4,
      stage: 'b', params_summary: '三切 1+1+1 · keyless',
      jobs: 4, rounds: 3, checkpoint_exists: true,
    }])
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.resumeInterrupted(vm.interruptedJobs[0])
    await flushPromises()
    expect(resumeJobSpy).toHaveBeenCalledWith('job-tc', 4)
    expect(vm.resultKind).toBe('three-cut')
    expect(vm.result).toBeTruthy()
  })

  it('未完成作业：delta-dist 续跑回填候选表', async () => {
    resumeJobSpy.mockResolvedValue('job-dd')
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: { rows: [{ delta: '80008000', count: 10, prob: 0.5, dx: '0211', dy: '0a04' }] },
      error: null,
    })
    listInterruptedJobsSpy.mockResolvedValue([{
      job_id: 'job-dd', subcommand: 'delta-dist', status: 'interrupted', progress: 0.5,
      stage: 'count', params_summary: '精确计数 1 个 δ',
      jobs: 4, rounds: 1, checkpoint_exists: true,
    }])
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.resumeInterrupted(vm.interruptedJobs[0])
    await flushPromises()
    expect(vm.deltaRows[0].delta).toBe('80008000')
    expect(vm.deltaRows[0].src).toEqual({ x: '0211', y: '0a04' })
  })

  it('未完成作业：丢弃调用 delete 并移除行', async () => {
    listInterruptedJobsSpy.mockResolvedValue([{
      job_id: 'job-int', subcommand: 'correlate', status: 'interrupted', progress: 0.5,
      stage: 'scan', params_summary: 'keyless 直算 4 轮',
      jobs: 4, rounds: 4, checkpoint_exists: true,
    }])
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.discardInterrupted(vm.interruptedJobs[0])
    await flushPromises()
    expect(discardJobSpy).toHaveBeenCalledWith('job-int')
    expect(vm.interruptedJobs).toHaveLength(0)
  })

  it('三切模式：候选项逐条携带来源端传给 three-cut（显式允许现场枚举时回退表单基准）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.allowLayerEnum = true
    vm.selectedDeltas = ['81028100']
    vm.selectedMus = ['00020000']
    vm.form.lamX = '7020'
    vm.form.lamY = '6020'
    vm.form.r1 = 4; vm.form.rm = 5; vm.form.r2 = 2
    await vm.submitThreeCut()
    await flushPromises()
    expect(startThreeCutSpy).toHaveBeenCalledWith(expect.objectContaining({
      r1: 4, rm: 5, r2: 2,
      mode: 'keyless',
      maxTotalPairs: 0,
      deltaItems: [{ dx: '0211', dy: '0a04', delta: '81028100' }],
      muItems: [{ lam: '60207020', mu: '00020000' }],
      jobs: 4,
    }))
  })

  it('三切模式：真值 C 对数设置透传给引擎（0 表示全部）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.allowLayerEnum = true
    vm.selectedDeltas = ['81028100']
    vm.selectedMus = ['00020000']
    vm.form.r1 = 4; vm.form.rm = 5; vm.form.r2 = 2
    vm.maxTotalPairs = 12
    await vm.submitThreeCut()
    await flushPromises()
    expect(startThreeCutSpy).toHaveBeenCalledWith(expect.objectContaining({
      maxTotalPairs: 12,
    }))
  })

  it('三切默认拒绝缺少 p/q 的手填候选（不做现场精确枚举）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.selectedDeltas = ['81028100']
    vm.selectedMus = ['00020000']
    vm.form.r1 = 4; vm.form.rm = 5; vm.form.r2 = 2
    await vm.submitThreeCut()
    expect(startThreeCutSpy).not.toHaveBeenCalled()
    expect(vm.jobError).toContain('缺少 p/q')
  })

  it('三切提交：导入聚类后的 p/q 原样传给引擎', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyDiffImport({
      values: ['80008000'],
      candidates: [{ packed: '80008000', weight: 4.678, p: 0.0390625, count: 2,
        src: { x: '2800', y: '0010' } }],
      meta: { x: '2800', y: '0010' }, rounds: 4,
    })
    await vm.applyLinImport({
      values: ['00020000'],
      candidates: [{ packed: '00020000', weight: 1, q: 0.5, qAbs: 1.5, count: 2, signed: true,
        src: { x: '0004', y: '0004' } }],
      meta: { x: '0004', y: '0004' }, rounds: 2,
    })
    vm.form.rm = 3
    await vm.submitThreeCut()
    await flushPromises()
    expect(startThreeCutSpy).toHaveBeenCalledWith(expect.objectContaining({
      deltaItems: [{ dx: '2800', dy: '0010', delta: '80008000', p: 0.0390625, pSource: 'stp' }],
      muItems: [{ lam: '00040004', mu: '00020000', q: 0.5, qSource: 'stp' }],
    }))
  })

  it('作业进行中显示阶段标签 / 明细 / ETA', async () => {
    getJobSpy.mockResolvedValue({
      status: 'running', progress: 0.5, stage: 'b', note: '密钥 12',
      result: null, error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.submitCorrelate()
    await flushPromises()
    expect(w.text()).toContain('中段相关度')
    expect(w.text()).toContain('密钥 12')
    expect(w.text()).toContain('预计还需')
  })

  it('导入差分结果：δ 候选带权重、r₁ 对齐来源轮数', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyDiffImport(importPayload(
      ['80008000', '81028100'],
      { '80008000': 5, '81028100': 7 },
      { x: '2800', y: '0010' },
      4,   // 来源结果 4 轮 → r₁ = 4（无切点概念）
    ))
    expect(vm.selectedDeltas).toEqual(['80008000', '81028100'])
    expect(vm.form.dx).toBe('2800')
    expect(vm.form.dy).toBe('0010')
    expect(vm.form.r1).toBe(4)
    // 导入切到导入模式，记住来源轮数/权重范围，阈值记忆 = 最小 trail 权重
    expect(vm.deltaSource).toBe('import')
    expect(vm.deltaImportMeta).toEqual({ rounds: 4, count: 2, weightMin: 5, weightMax: 7 })
    expect(vm.deltaThreshold).toBe(5)
    // 手填列表被导入覆盖清空 → parsedDeltas 走导入值
    expect(vm.parsedDeltas).toHaveLength(2)
  })

  it('导入线性结果：μ 候选与 λ_out/r₂ 对齐', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, { x: '7020', y: '6020' }, 2))
    expect(vm.selectedMus).toEqual(['00020000'])
    expect(vm.form.lamX).toBe('7020')
    expect(vm.form.lamY).toBe('6020')
    expect(vm.form.r2).toBe(2)
  })

  it('导入后③组合预览含 δ×μ 明细与权重溯源', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyDiffImport(importPayload(
      ['80008000', '81028100'],
      { '80008000': 5, '81028100': 7 },
      null, 4,
    ))
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, null, 4))
    vm.computeMode = 'three-cut'
    await vm.$nextTick()
    // 预览 = 2 δ × 1 μ，权重溯源保留；导入 meta 为 null → 来源端显示 —
    expect(vm.comboPreview).toEqual([
      {
        delta: '80008000', mu: '00020000', deltaWeight: 5, muWeight: 3,
        p: 0.03125, pSource: 'stp', q: 0.125, qSource: 'stp',
        deltaSrc: null, muSrc: null,
      },
      {
        delta: '81028100', mu: '00020000', deltaWeight: 7, muWeight: 3,
        p: 0.0078125, pSource: 'stp', q: 0.125, qSource: 'stp',
        deltaSrc: null, muSrc: null,
      },
    ])
    // 计数行是普通 div（不依赖 el-table 渲染），DOM 可断言
    expect(w.text()).toContain('= 2 组合')
    // r₁/r₂ 对齐来源轮数
    expect(vm.form.r1).toBe(4)
    expect(vm.form.r2).toBe(4)
  })

  it('组合预览按 (Δ_in, λ_out) 来源对聚合排列，span 两级合并', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    // 两个不同 Δ_in 的导入 + 一个统一 λ_out 导入
    await vm.applyDiffImport(importPayload(['80008000'], { '80008000': 5 }, { x: '2800', y: '0010' }, 4))
    await vm.applyDiffImport(importPayload(['81028100'], { '81028100': 6 }, { x: '0211', y: '0a04' }, 4))
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, { x: '7020', y: '6020' }, 2))
    // 两次导入的 δ 都勾上（单次导入会覆盖勾选为最新一批）；再手填一个 μ
    vm.selectedDeltas = ['80008000', '81028100']
    vm.selectedMus = ['00020000', '00020001']
    vm.computeMode = 'three-cut'
    await vm.$nextTick()

    const rows = vm.comboPreview
    const srcOf = (s: any) => (s ? `${s.x}/${s.y}` : '—')
    // 2 δ（异源）× 2 μ（同源）= 4 行；按 (Δ_in, λ_out) 聚合排列
    expect(rows.map((r: any) => srcOf(r.deltaSrc))).toEqual(['2800/0010', '2800/0010', '0211/0a04', '0211/0a04'])
    // 两级 span：行 0 的 Δ_in 跨 2（同 Δ_in 两行），其 λ_out 对跨 2；
    // 行 2-3 同属 (0211/0a04, 7020/6020) 对 → 行 2 的 Δ_in/λ_out 各跨 2，行 3 归零
    expect(vm.comboSpanMethod({ rowIndex: 0, columnIndex: 0 })).toEqual({ rowspan: 2, colspan: 1 })
    expect(vm.comboSpanMethod({ rowIndex: 0, columnIndex: 1 })).toEqual({ rowspan: 2, colspan: 1 })
    expect(vm.comboSpanMethod({ rowIndex: 2, columnIndex: 0 })).toEqual({ rowspan: 2, colspan: 1 })
    expect(vm.comboSpanMethod({ rowIndex: 2, columnIndex: 1 })).toEqual({ rowspan: 2, colspan: 1 })
    expect(vm.comboSpanMethod({ rowIndex: 3, columnIndex: 0 })).toEqual({ rowspan: 0, colspan: 0 })
    expect(vm.comboSpanMethod({ rowIndex: 3, columnIndex: 1 })).toEqual({ rowspan: 0, colspan: 0 })
    // 非来源列不合并
    expect(vm.comboSpanMethod({ rowIndex: 0, columnIndex: 2 })).toEqual({ rowspan: 1, colspan: 1 })
  })

  it('导入切点与当前切分不一致时给出内联警示（一致时不提示）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.computeMode = 'three-cut'
    await vm.applyDiffImport(importPayload(['80008000'], { '80008000': 5 }, null, 2))
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, null, 2))
    // 导入自动对齐 → 无警示
    expect(vm.cutWarnings).toHaveLength(0)
    // 手改 r₁/r₂ 偏离来源切点 → 两条警示，且 DOM 可见
    vm.form.r1 = 4
    vm.form.r2 = 3
    await vm.$nextTick()
    expect(vm.cutWarnings).toHaveLength(2)
    expect(w.text()).toContain('当前 r₁=4')
    expect(w.text()).toContain('当前 r₂=3')
    // 改回一致 → 警示消失
    vm.form.r1 = 2
    vm.form.r2 = 2
    await vm.$nextTick()
    expect(vm.cutWarnings).toHaveLength(0)
  })

  it('评测对比步骤展示文献基线表', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.activeStep = 4
    await vm.$nextTick()
    await flushPromises()
    expect(w.text()).toContain('LJC')
    expect(w.text()).toContain('-5.4865')
  })

  it('三切提交：导入 trail 权重作为 p/q（STP），不要求现场计数', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyDiffImport(importPayload(['80008000'], { '80008000': 5 }, { x: '2800', y: '0010' }, 4))
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, { x: '0004', y: '0004' }, 2))
    vm.form.rm = 3
    await vm.submitThreeCut()
    await flushPromises()
    expect(startThreeCutSpy).toHaveBeenCalledWith(expect.objectContaining({
      r1: 4, rm: 3, r2: 2,
      deltaItems: [{ dx: '2800', dy: '0010', delta: '80008000', p: 0.03125, pSource: 'stp' }],
      muItems: [{ lam: '00040004', mu: '00020000', q: 0.125, qSource: 'stp' }],
    }))
  })

  it('三切提交：①②精确枚举值优先于 trail 权重', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.deltaRows = [{ delta: '80008000', count: 100, prob: 0.5, src: { x: '2800', y: '0010' } }]
    vm.linRows = [{ mu: '00020000', q: -0.25, src: { x: '0004', y: '0004' } }]
    vm.selectedDeltas = ['80008000']
    vm.selectedMus = ['00020000']
    vm.form.r1 = 4; vm.form.rm = 3; vm.form.r2 = 2
    await vm.submitThreeCut()
    await flushPromises()
    expect(startThreeCutSpy).toHaveBeenCalledWith(expect.objectContaining({
      deltaItems: [{ dx: '2800', dy: '0010', delta: '80008000', p: 0.5, pSource: 'exact' }],
      muItems: [{ lam: '00040004', mu: '00020000', q: -0.25, qSource: 'exact' }],
    }))
  })

})

describe('DlResearchPanel 候选表来源分组', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startCorrelateSpy.mockReset().mockResolvedValue('job-1')
    startThreeCutSpy.mockReset().mockResolvedValue('job-2')
    startDeltaDistSpy.mockReset().mockResolvedValue('job-d')
    startLinCorrSpy.mockReset().mockResolvedValue('job-l')
    getBaselinesSpy.mockReset().mockResolvedValue({ cipher: 'Speck-32', note: '', entries: [] })
    getRuntimeSpy.mockReset().mockResolvedValue({ cpu_count: 8, default_jobs: 4, max_jobs: 8 })
    listInterruptedJobsSpy.mockReset().mockResolvedValue([])
    resumeJobSpy.mockReset().mockResolvedValue('job-resumed')
    discardJobSpy.mockReset().mockResolvedValue(undefined)
    getJobSpy.mockReset().mockResolvedValue({ status: 'done', progress: 1, result: {}, error: null })
  })

  it('精确枚举行带 Δ_in 快照与枚举配置说明（改表单不影响已得结果）', async () => {
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: { rows: [{ delta: '80008000', count: 100, prob: 0.5 }] },
      error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.form.dx = '0211'
    vm.form.dy = '0a04'
    vm.form.r1 = 3
    await vm.submitDeltaDist()
    await flushPromises()
    expect(vm.deltaRows).toEqual([
      { delta: '80008000', count: 100, prob: 0.5, src: { x: '0211', y: '0a04' } },
    ])
    expect(vm.deltaEnumCaption).toBe('枚举配置：Δ_in 0211/0a04 · r₁=3 · Pr ≥ 2^-10')
    // 改表单后快照不变
    vm.form.dx = 'ffff'
    expect(vm.deltaRows[0].src.x).toBe('0211')
  })

  it('有勾选/手填 δ 时走显式精确计数（不覆盖勾选、提示语区分）', async () => {
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: {
        rows: [
          { delta: '81028100', count: 33552896, prob: 0.007812536, dx: '0211', dy: '0a04' },
          { delta: '80008000', count: 0, prob: 0, dx: '0211', dy: '0a04' },
        ],
      },
      error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.form.dx = '0211'
    vm.form.dy = '0a04'
    vm.form.r1 = 4
    vm.selectedDeltas = ['81028100', '80008000']

    await vm.submitDeltaDist()
    await flushPromises()
    // 无来源候选 → 统一按表单 Δ_in 计数
    expect(startDeltaDistSpy).toHaveBeenCalledWith(
      { x: '0211', y: '0a04' }, 4, 64, 10,
      { items: [
        { dx: '0211', dy: '0a04', delta: '81028100' },
        { dx: '0211', dy: '0a04', delta: '80008000' },
      ], jobs: 4 },
    )
    expect(vm.deltaEnumCaption).toBe('精确计数：Δ_in 0211/0a04 · r₁=4 · 指定 δ 2 个（与 STP 权重并排）')
    // 行 src 取引擎逐行回显的 dx/dy
    expect(vm.deltaRows[0].src).toEqual({ x: '0211', y: '0a04' })
    // 显式模式不覆盖勾选（幂等重算同一批）
    expect(vm.selectedDeltas).toEqual(['81028100', '80008000'])

    // Pr 显示为 2 的幂（研究口径）；0 保持 0
    expect(vm.pow2signed(0.007812536)).toBe('2^-7.00')
    expect(vm.pow2signed(0.5)).toBe('2^-1.00')
    expect(vm.pow2signed(-0.25)).toBe('-2^-2.00')
    expect(vm.pow2signed(0)).toBe('0')

    // 按钮文案随显式候选变化
    vm.deltaManual = 'aabbccdd'
    await vm.$nextTick()
    expect(vm.explicitDeltas).toEqual(['aabbccdd'])
  })

  it('导入候选逐条按其来源 Δ_in 计数（items 模式，与手填基准并列）', async () => {
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: { rows: [{ delta: '00000040', count: 0, prob: 0, dx: '2800', dy: '0010' }] },
      error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.form.dx = '0211'
    vm.form.dy = '0a04'
    vm.form.r1 = 1
    // 导入候选带自己的 Δ_in（固定输出搜索：各 trail 输入端不同）
    await vm.applyDiffImport(importPayload(
      ['00000040'],
      { '00000040': 5 },
      { x: '2800', y: '0010' },
      1,
    ))
    // 导入自动带参后，用户把表单改回自己的自定义基准（不再自动跟随）
    vm.form.dx = '0211'
    vm.form.dy = '0a04'
    // 勾选 = 导入候选；计数按其来源 Δ_in，而非表单基准
    expect(vm.explicitDeltas).toEqual(['00000040'])

    await vm.submitDeltaDist()
    await flushPromises()
    // 导入记住阈值（=最小 trail 权重 5）随请求下传
    expect(startDeltaDistSpy).toHaveBeenCalledWith(
      { x: '0211', y: '0a04' }, 1, 64, 5,
      { items: [
        { dx: '2800', dy: '0010', delta: '00000040' },  // 导入候选 → 其来源 Δ_in
      ], jobs: 4 },
    )
    expect(vm.deltaEnumCaption).toBe('精确计数：r₁=1 · 1 个 δ 各按其来源 Δ_in 计数（与 STP 权重并排）')
    // 行 src = 引擎回显的 dx/dy（2800/0010），与导入行同源合并
    expect(vm.deltaRows[0].src).toEqual({ x: '2800', y: '0010' })
  })

  it('deltaCandidates：同源同 δ 合并 prob+weight，异源追加为独立组（连续排列）', async () => {
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: {
        rows: [
          { delta: '80008000', count: 100, prob: 0.5 },
          { delta: '81028100', count: 50, prob: 0.25 },
        ],
      },
      error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.submitDeltaDist()
    await flushPromises()

    // 导入与枚举同源（Δ_in 相同）：重叠 δ 合并（prob+weight 都在），新 δ 追加
    await vm.applyDiffImport(importPayload(
      ['80008000', 'aabbccdd'],
      { '80008000': 5, 'aabbccdd': 3 },
      { x: '0211', y: '0a04' },
      4,
    ))
    expect(vm.deltaCandidates).toEqual([
      { delta: '80008000', src: { x: '0211', y: '0a04' }, prob: 0.5, weight: 5 },
      { delta: '81028100', src: { x: '0211', y: '0a04' }, prob: 0.25 },
      { delta: 'aabbccdd', src: { x: '0211', y: '0a04' }, weight: 3 },
    ])

    // 再导入异源（Δ_in 不同）：追加为独立组，不与同 δ 的枚举行混并
    await vm.applyDiffImport(importPayload(['80008000'], { '80008000': 7 }, { x: '2800', y: '0010' }, 2))
    expect(vm.deltaCandidates).toEqual([
      { delta: '80008000', src: { x: '0211', y: '0a04' }, prob: 0.5, weight: 5 },
      { delta: '81028100', src: { x: '0211', y: '0a04' }, prob: 0.25 },
      { delta: 'aabbccdd', src: { x: '0211', y: '0a04' }, weight: 3 },
      { delta: '80008000', src: { x: '2800', y: '0010' }, weight: 7 },
    ])
  })

  it('来源权重单元格：导入行 2^-w、枚举行「枚举」、两者皆无 —；首列 span 合并同源组', async () => {
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: { rows: [{ delta: '80008000', count: 100, prob: 0.5 }] },
      error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.submitDeltaDist()
    await flushPromises()
    await vm.applyDiffImport(importPayload(['aabbccdd'], { aabbccdd: 3 }, null, 4))

    expect(vm.weightCell({ prob: 0.5 })).toBe('枚举')
    expect(vm.weightCell({ weight: 3 })).toBe('2^-3')
    expect(vm.weightCell({})).toBe('—')

    // 首列 span：第一行（同源组 1 行）+ 导入组（无 src，1 行）→ 各自 rowspan 1
    const span0 = vm.deltaSpanMethod({ rowIndex: 0, columnIndex: 0 })
    const span1 = vm.deltaSpanMethod({ rowIndex: 1, columnIndex: 0 })
    expect(span0).toEqual({ rowspan: 1, colspan: 1 })
    expect(span1).toEqual({ rowspan: 1, colspan: 1 })
    // 非首列保持默认渲染（EP 对 {} 会隐藏单元格，必须显式 1×1）
    expect(vm.deltaSpanMethod({ rowIndex: 0, columnIndex: 1 })).toEqual({ rowspan: 1, colspan: 1 })
  })

  it('同源多行首列 rowspan = 组大小，组内后续行 0', async () => {
    getJobSpy.mockResolvedValue({
      status: 'done', progress: 1,
      result: {
        rows: [
          { delta: '80008000', count: 100, prob: 0.5 },
          { delta: '81028100', count: 50, prob: 0.25 },
          { delta: 'aabbccdd', count: 25, prob: 0.125 },
        ],
      },
      error: null,
    })
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.submitDeltaDist()
    await flushPromises()

    expect(vm.deltaSpanMethod({ rowIndex: 0, columnIndex: 0 })).toEqual({ rowspan: 3, colspan: 1 })
    expect(vm.deltaSpanMethod({ rowIndex: 1, columnIndex: 0 })).toEqual({ rowspan: 0, colspan: 0 })
    expect(vm.deltaSpanMethod({ rowIndex: 2, columnIndex: 0 })).toEqual({ rowspan: 0, colspan: 0 })
  })
})

describe('DlResearchPanel 审查回归', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startThreeCutSpy.mockReset().mockResolvedValue('job-2')
    getBaselinesSpy.mockReset().mockResolvedValue({ cipher: 'Speck-32', note: '', entries: [] })
    getRuntimeSpy.mockReset().mockResolvedValue({ cpu_count: 8, default_jobs: 4, max_jobs: 8 })
    listInterruptedJobsSpy.mockReset().mockResolvedValue([])
    resumeJobSpy.mockReset().mockResolvedValue('job-resumed')
    discardJobSpy.mockReset().mockResolvedValue(undefined)
    getJobSpy.mockReset().mockResolvedValue({ status: 'done', progress: 1, result: {}, error: null })
  })

  it('导入来源轮数混合时仍告警（任一来源与 r₁ 不一致）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyDiffImport(importPayload(['80008000'], { '80008000': 5 }, { x: '2800', y: '0010' }, 5))
    await vm.applyDiffImport(importPayload(['81028100'], { '81028100': 6 }, { x: '0211', y: '0a04' }, 4))
    vm.selectedDeltas = ['80008000', '81028100']
    vm.computeMode = 'three-cut'
    await vm.$nextTick()
    expect(vm.cutWarnings).toHaveLength(1)
    expect(vm.cutWarnings[0]).toContain('5')
    expect(vm.cutWarnings[0]).toContain('r₁=4')
  })

  it('导入 μ 来源轮数混合时仍告警（任一来源与 r₂ 不一致）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, { x: '7020', y: '6020' }, 5))
    await vm.applyLinImport(importPayload(['00020001'], { '00020001': 4 }, { x: '0008', y: '0008' }, 4))
    vm.selectedMus = ['00020000', '00020001']
    vm.computeMode = 'three-cut'
    await vm.$nextTick()
    expect(vm.cutWarnings.some((msg: string) => msg.includes('r₂=4') && msg.includes('5'))).toBe(true)
  })

  it('δ 为空时拒绝提交三切，不拉起作业', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.deltaManual = ''
    vm.selectedDeltas = []
    vm.muManual = ''
    vm.selectedMus = ['00020000']
    vm.form.r1 = 3; vm.form.rm = 2; vm.form.r2 = 2
    await vm.submitThreeCut()
    expect(startThreeCutSpy).not.toHaveBeenCalled()
    expect(vm.jobError).toContain('δ 列表为空')
    expect(vm.running).toBe(false)
  })

  it('组合预览只渲染前 50 条（与提示一致）', async () => {
    const w = mountPanel()
    await flushPromises()
    const vm = w.vm as any
    const values = Array.from({ length: 60 }, (_, i) => (0x80000000 + i).toString(16).padStart(8, '0'))
    const weights = Object.fromEntries(values.map(v => [v, 5]))
    await vm.applyDiffImport(importPayload(values, weights, null, 4))
    await vm.applyLinImport(importPayload(['00020000'], { '00020000': 3 }, null, 4))
    vm.computeMode = 'three-cut'
    await vm.$nextTick()
    expect(vm.comboPreview).toHaveLength(60)
    const tables = w.findAll('.tbl-stub')
    // 0=δ 候选（60），1=μ 候选（1），2=③ 组合预览
    expect(tables[2]!.findAll('.row-stub')).toHaveLength(50)
    expect(w.text()).toContain('预览前 50 条，共 60 组合')
  })
})
