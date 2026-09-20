import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import TrailCompare from './TrailCompare.vue'
import { buildTrails } from '@/utils/trailModel'

/** 真实数据：w=5 与 w=6 两条，前 4 个状态列相同、仅最后一列不同 */
function sol(w: number, tail1: string, tail2: string) {
  return {
    total_weight: `0x000${w}`,
    input1_r1: '0hex2800', output1_r1: '0hex0040',
    output1_r2: '0hex8000', output1_r3: '0hex8100', output1_r4: `0hex${tail1}`,
    input2_r1: '0hex0010', output2_r1: '0hex0000',
    output2_r2: '0hex8000', output2_r3: '0hex8102', output2_r4: `0hex${tail2}`,
    w_val_node_X_r1: '0x0002', w_val_node_X_r2: '0x0000',
    w_val_node_X_r3: '0x0001', w_val_node_X_r4: '0x0002',
  }
}

const TRAILS = buildTrails([sol(5, '8000', '840A'), sol(6, '8200', '860A')])

function mountCompare(props: Record<string, unknown> = {}) {
  return mount(TrailCompare, {
    props: { trails: TRAILS, ...props },
    global: { plugins: [ElementPlus] },
  })
}

describe('TrailCompare', () => {
  it('A 形态：两条 trail 各一行状态块链', () => {
    expect(mountCompare().findAll('.trail-blocks')).toHaveLength(2)
  })

  it('A 形态：只高亮差异单元格（末列两条分支）', () => {
    expect(mountCompare().findAll('.state-block.is-diff')).toHaveLength(4) // 2 条 trail × 2 格
  })

  it('B 形态：只渲染差异列，并给出相同段占位', () => {
    const w = mountCompare({ folded: true })
    // 只有最后一列被渲染
    expect(w.findAll('.state-col')).toHaveLength(2) // 2 条 trail 各 1 列
    expect(w.text()).toContain('相同')
  })

  it('切换开关触发 folded 变化', async () => {
    const w = mountCompare()
    await w.find('.fold-toggle input').setValue(true)
    expect(w.emitted('update:folded')?.[0]).toEqual([true])
  })
})
