import { describe, it, expect } from 'vitest'
import { buildTrails, expandThreshold, isExpanded, diffCells } from './trailModel'

/** 真实数据：Speck-32 4 轮 all_sat 前两条 */
function speckSolution(b1: string[], b2: string[], weights: number[]) {
  const s: Record<string, string> = { total_weight: '0x0005' }
  ;[b1, b2].forEach((seq, i) => {
    const b = i + 1
    s[`input${b}_r1`] = `0hex${seq[0]}`
    for (let r = 1; r < seq.length; r++) s[`output${b}_r${r}`] = `0hex${seq[r]}`
  })
  weights.forEach((w, i) => {
    const r = i + 1
    s[`${'w_val'}_node_X_r${r}`] = `0x000${w}`
  })
  return s
}

const SOL1 = speckSolution(
  ['2800', '0040', '8000', '8100', '8000'],
  ['0010', '0000', '8000', '8102', '840A'],
  [2, 0, 1, 2],
)
const SOL2 = speckSolution(
  ['2800', '0040', '8000', '8100', '8200'],
  ['0010', '0000', '8000', '8102', '860A'],
  [2, 0, 1, 3],
)

describe('buildTrails', () => {
  it('拼接状态序列：初始 + 每轮输出', () => {
    const [t] = buildTrails([SOL1])
    expect(t.index).toBe(1)
    expect(t.branchValues[0]).toEqual(['0hex2800', '0hex0040', '0hex8000', '0hex8100', '0hex8000'])
    expect(t.branchValues[1]).toEqual(['0hex0010', '0hex0000', '0hex8000', '0hex8102', '0hex840A'])
  })

  it('按权重变量求和得到每轮权重', () => {
    const [t] = buildTrails([SOL1])
    expect(t.perRoundWeight).toEqual([2, 0, 1, 2])
    expect(t.weight).toBe(5)
  })

  it('线性命名（weight_ 前缀、一轮多个）同样求和', () => {
    const s: Record<string, string> = {
      total_weight: '0x0007',
      input1_r1: '0hex0008',
      output1_r1: '0hex1CB5',
      input2_r1: '0hex0008',
      output2_r1: '0hex4E29',
      weight_coeff_a_r1: '0x0003',
      weight_coeff_b_r1: '0x0004',
    }
    const [t] = buildTrails([s])
    expect(t.perRoundWeight).toEqual([7])
  })

  it('从 solution 推断分支数与轮数，无需外部传入', () => {
    const [t] = buildTrails([SOL1])
    expect(t.branchValues.length).toBe(2)
    expect(t.branchValues[0].length - 1).toBe(4)
  })

  it('空 solutions 返回空数组', () => {
    expect(buildTrails([])).toEqual([])
  })
})

describe('expandThreshold / isExpanded', () => {
  it('阈值 = 最小权重 + 1', () => {
    const trails = buildTrails([SOL1, SOL2])
    expect(expandThreshold(trails)).toBe(6)
  })
  it('等于阈值算展开', () => {
    const trails = buildTrails([SOL1, SOL2])
    const th = expandThreshold(trails)
    expect(isExpanded(trails[0], th)).toBe(true) // w=5
    expect(isExpanded(trails[1], th)).toBe(true) // w=6 == th
  })
  it('空 trails 阈值 0，且不崩', () => {
    expect(expandThreshold([])).toBe(0)
  })
})

describe('diffCells', () => {
  it('标出两条 trail 之间值不同的单元格（stateIdx, branchIdx）', () => {
    const [a, b] = buildTrails([SOL1, SOL2])
    // 前 4 个状态列完全相同；最后一列两条分支都不同
    expect(diffCells(a, b)).toEqual([[4, 0], [4, 1]])
  })
  it('完全相同时返回空数组', () => {
    const [a] = buildTrails([SOL1])
    expect(diffCells(a, a)).toEqual([])
  })
})
