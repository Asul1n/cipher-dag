import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'

// happy-dom 无 canvas，echarts 必须 mock
const setOption = vi.fn()
vi.mock('echarts', () => ({
  init: () => ({ setOption, resize: vi.fn(), dispose: vi.fn() }),
}))

import TrailSummary from './TrailSummary.vue'
import { buildTrails } from '@/utils/trailModel'

function sol(w: number, seed: string) {
  const s: Record<string, string> = { total_weight: `0x000${w}` }
  for (const b of [1, 2]) {
    s[`input${b}_r1`] = `0hex${seed}${b}`
    for (const r of [1, 2]) s[`output${b}_r${r}`] = `0hex${seed}${b}${r}`
  }
  for (const r of [1, 2]) s[`w_val_node_X_r${r}`] = `0x000${Math.floor(w / 2)}`
  return s
}

function mountSummary(mode: 'diff' | 'linear' = 'diff') {
  const trails = buildTrails([sol(5, 'a'), sol(6, 'b'), sol(9, 'c')])
  return mount(TrailSummary, {
    props: { trails, mode, executionTime: 0.19, engine: 'stp' },
    global: { plugins: [ElementPlus] },
  })
}

beforeEach(() => setOption.mockClear())

describe('TrailSummary', () => {
  it('差分模式：路径总数 / 最优权重 / 最大概率 2^-w_min', () => {
    const text = mountSummary('diff').text()
    expect(text).toContain('路径总数')
    expect(text).toContain('最优单条权重')
    expect(text).toContain('最大概率')
    expect(text).toContain('2^-5')
  })

  it('线性模式：第三张卡显示总相关而非最大概率', () => {
    const text = mountSummary('linear').text()
    expect(text).toContain('总相关')
    expect(text).not.toContain('最大概率')
    expect(text).toContain('2^-5')
  })

  it('路径总数取 trails 长度', () => {
    const w = mountSummary()
    const cards = w.findAll('.stat-value')
    expect(cards[0]!.text()).toBe('3')
    expect(cards[1]!.text()).toBe('5')
  })

  it('渲染直方图并调用 setOption', () => {
    mountSummary()
    expect(setOption).toHaveBeenCalled()
  })

  it('标题标注样本量（基于已返回的 N 条）', () => {
    expect(mountSummary().text()).toContain('基于已返回的 3 条')
  })

  it('截断时给出"仅为样本"的提醒；未截断时没有', () => {
    expect(mountSummary().find('.sample-warning').exists()).toBe(false)
    const truncated = mount(TrailSummary, {
      props: {
        trails: buildTrails([sol(5, 'a'), sol(6, 'b'), sol(9, 'c')]),
        truncated: true,
      },
      global: { plugins: [ElementPlus] },
    })
    expect(truncated.find('.sample-warning').exists()).toBe(true)
    expect(truncated.text()).toContain('已返回路径的样本')
  })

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
})
