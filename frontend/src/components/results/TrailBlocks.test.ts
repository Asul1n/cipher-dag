import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import TrailBlocks from './TrailBlocks.vue'
import { buildTrails } from '@/utils/trailModel'

/** 真实数据：Speck-32 4 轮最优路径（w=5） */
const SOL: Record<string, string> = {
  total_weight: '0x0005',
  input1_r1: '0hex2800', output1_r1: '0hex0040',
  output1_r2: '0hex8000', output1_r3: '0hex8100', output1_r4: '0hex8000',
  input2_r1: '0hex0010', output2_r1: '0hex0000',
  output2_r2: '0hex8000', output2_r3: '0hex8102', output2_r4: '0hex840A',
  w_val_node_X_r1: '0x0002', w_val_node_X_r2: '0x0000',
  w_val_node_X_r3: '0x0001', w_val_node_X_r4: '0x0002',
}

function mountBlocks(props: Record<string, unknown> = {}) {
  const [trail] = buildTrails([SOL])
  return mount(TrailBlocks, { props: { trail: trail!, ...props } })
}

describe('TrailBlocks', () => {
  it('状态列数 = 轮数 + 1（初始 + R1..R4）', () => {
    expect(mountBlocks().findAll('.state-col')).toHaveLength(5)
  })

  it('每列渲染全部分支的值', () => {
    const w = mountBlocks()
    const first = w.findAll('.state-col')[0]!
    expect(first.findAll('.state-block').map(n => n.text())).toEqual(['0x2800', '0x0010'])
  })

  it('全 0 的块标记 is-zero', () => {
    // 只有 B2 的 R1 = 0000 是全 0
    expect(mountBlocks().findAll('.state-block.is-zero')).toHaveLength(1)
  })

  it('每轮权重显示在对应列上，且 0 权重的列带 is-zero', () => {
    const w = mountBlocks()
    expect(w.findAll('.col-weight').map(n => n.text())).toEqual(['w=2', 'w=0', 'w=1', 'w=2'])
    expect(w.findAll('.col-weight.is-zero')).toHaveLength(1)
  })

  it('highlight 命中的单元格带 is-diff 类', () => {
    const w = mountBlocks({ highlight: [[4, 0], [4, 1]] })
    expect(w.findAll('.state-block.is-diff')).toHaveLength(2)
  })

  it('初始列不带权重行', () => {
    const firstCol = mountBlocks().findAll('.state-col')[0]!
    expect(firstCol.find('.col-weight').exists()).toBe(false)
  })

  it('columnFilter 只渲染指定的状态列', () => {
    const w = mountBlocks({ columnFilter: [0, 4] })
    expect(w.findAll('.state-col')).toHaveLength(2)
    expect(w.findAll('.col-label').map(n => n.text())).toEqual(['初始', 'R4'])
  })
})
