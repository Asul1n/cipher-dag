import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import TrailList from './TrailList.vue'

/** 造 3 条：w=5（最优）、w=6（次优）、w=9（远离最优） */
function sol(w: number, seed: string): Record<string, string> {
  const s: Record<string, string> = { total_weight: `0x000${w}` }
  for (const b of [1, 2]) {
    s[`input${b}_r1`] = `0hex${seed}${b}`
    for (const r of [1, 2]) s[`output${b}_r${r}`] = `0hex${seed}${b}${r}`
  }
  for (const r of [1, 2]) s[`w_val_node_X_r${r}`] = `0x000${Math.floor(w / 2)}`
  return s
}

const SOLUTIONS = [sol(5, 'a'), sol(6, 'b'), sol(9, 'c')]

function mountList(props: Record<string, unknown> = {}) {
  return mount(TrailList, {
    props: { solutions: SOLUTIONS, ...props },
    global: { plugins: [ElementPlus] },
  })
}

describe('TrailList', () => {
  it('展开 weight ≤ w_min+1 的路径，其余折叠', () => {
    const w = mountList()
    // w=5 与 w=6 展开 → 2 条状态块链
    expect(w.findAll('.trail-blocks')).toHaveLength(2)
  })

  it('折叠行显示序号、权重、概率与输入→输出摘要', () => {
    const w = mountList()
    const collapsed = w.findAll('.trail-row:not(.expanded)')
    expect(collapsed).toHaveLength(1)
    expect(collapsed[0]!.text()).toContain('#3')
    expect(collapsed[0]!.text()).toContain('2^-9')
  })

  it('点击折叠行可展开', async () => {
    const w = mountList()
    await w.findAll('.trail-row:not(.expanded) .trail-head')[0]!.trigger('click')
    expect(w.findAll('.trail-blocks')).toHaveLength(3)
  })

  it('勾选两条后触发 compare 事件', async () => {
    const w = mountList()
    await w.findAll('.trail-row .trail-select input')[0]!.setValue(true)
    await w.findAll('.trail-row .trail-select input')[1]!.setValue(true)
    // 对比事件由「对比选中」按钮触发（见 design spec L102 与 plan Task 9 Step 3），勾选只启用按钮
    await w.find('.trail-actions button').trigger('click')
    expect(w.emitted('compare')?.[0]?.[0]).toHaveLength(2)
  })
})
