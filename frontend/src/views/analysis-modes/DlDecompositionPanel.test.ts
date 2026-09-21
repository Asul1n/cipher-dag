// frontend/src/views/analysis-modes/DlDecompositionPanel.test.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'

const startMock = vi.fn()
const getMock = vi.fn()
vi.mock('@/api/analyze/dlDecomp', () => ({
  startDlDecomposition: (...a: unknown[]) => startMock(...a),
  getDlDecomposition: (...a: unknown[]) => getMock(...a),
}))

import DlDecompositionPanel from './DlDecompositionPanel.vue'

function mountPanel() {
  return mount(DlDecompositionPanel, { global: { plugins: [createPinia(), ElementPlus] } })
}

/** el-input 的值在内部 <input> 上，不是文本节点；testid 可能落在根或内层，两种都兼容 */
function inputOf(w: ReturnType<typeof mountPanel>, testid: string) {
  const root = w.find(`[data-testid="${testid}"]`)
  return root.element.tagName === 'INPUT' ? root : root.find('input')
}

const RESULT = {
  algorithm: 'Speck-32',
  input_diff: { x: '8100', y: '8102' },
  mask: { x: '0008', y: '0008' },
  rounds: 4,
  split_round: 2,
  theory: { correlation: 0.4250835451, power2: '2^-1.2342' },
  truth: { correlation: 0.7895876393, power2: '2^-0.341', samples: 4294967296 },
  gap_power2: 0.8932,
  families: {
    rows: [{ delta: { x: '8100', y: '8102' }, pr: 0.0078, c_delta: 0.79, contribution: 0.0061 }],
    tail: { cnt: 100, contribution: 0.0001 },
    candidate_source: '2^24 采样（占全空间 0.4%），top_k=200',
  },
  elapsed_sec: 162.3,
}

beforeEach(() => {
  startMock.mockReset()
  getMock.mockReset()
})

describe('DlDecompositionPanel', () => {
  it('默认填好 SPECK32 论文配置（8100/8102 → 0008/0008，4 轮）', () => {
    const w = mountPanel()
    const value = (tid: string) => (inputOf(w, tid).element as HTMLInputElement).value
    expect(value('dl-input-x')).toBe('8100')
    expect(value('dl-input-y')).toBe('8102')
    expect(value('dl-mask-x')).toBe('0008')
    expect(value('dl-mask-y')).toBe('0008')
    expect(w.text()).toContain('Speck-32')
  })

  it('点击开始会带上表单参数启动作业', async () => {
    startMock.mockResolvedValue('job-1')
    getMock.mockResolvedValue({ status: 'running', progress: 0.5, result: null, error: null })
    const w = mountPanel()
    await w.find('[data-testid="dl-start"]').trigger('click')
    expect(startMock).toHaveBeenCalledTimes(1)
    const arg = startMock.mock.calls[0]![0] as any
    expect(arg.inputDiff).toEqual({ x: '8100', y: '8102' })
    expect(arg.mask).toEqual({ x: '0008', y: '0008' })
    expect(arg.rounds).toBe(4)
  })

  it('完成后渲染理论值、真值、倍数差与 δ 族行', async () => {
    startMock.mockResolvedValue('job-2')
    getMock.mockResolvedValue({ status: 'done', progress: 1, result: RESULT, error: null })
    const w = mountPanel()
    await w.find('[data-testid="dl-start"]').trigger('click')
    await vi.waitFor(() => expect(w.text()).toContain('2^-1.2342'))
    await nextTick()   // el-table 的行晚一拍渲染
    const text = w.text()
    expect(text).toContain('2^-0.341')          // 真值
    expect(text).toContain('2^0.8932')          // 倍数差
    expect(text).toContain('0.7900')            // 或按实现格式化的 C_δ
    expect(text).toContain('长尾')
  })

  it('作业失败时显示错误信息', async () => {
    startMock.mockResolvedValue('job-3')
    getMock.mockResolvedValue({ status: 'error', progress: 0, result: null, error: '炸了' })
    const w = mountPanel()
    await w.find('[data-testid="dl-start"]').trigger('click')
    await vi.waitFor(() => expect(w.text()).toContain('炸了'))
  })

  it('输入非法十六进制时阻止启动', async () => {
    const w = mountPanel()
    await inputOf(w, 'dl-input-x').setValue('zzzz')
    await w.find('[data-testid="dl-start"]').trigger('click')
    expect(startMock).not.toHaveBeenCalled()
    expect(w.text()).toContain('1-4 位十六进制')
  })
})
