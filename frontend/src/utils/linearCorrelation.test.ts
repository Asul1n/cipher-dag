import { describe, it, expect } from 'vitest'
import { inferWordWidth, modaddCorr, trailSignedCorrelation } from './linearCorrelation'

describe('线性 trail 带符号相关度', () => {
  it('模加三元组的已知符号值', () => {
    expect(modaddCorr(0, 0, 0)).toBeCloseTo(1)
    expect(modaddCorr(0x1000, 0x1000, 0x1800)).toBeCloseTo(-0.5)
    expect(modaddCorr(0x0001, 0x0001, 0x0001)).toBeCloseTo(1)
    expect(modaddCorr(0x0000, 0x0000, 0x0001)).toBeCloseTo(0)
  })

  it('一条 trail = 所有模加三元组相关度之积', () => {
    const sol = {
      coeff_in1_node_A_r1: '0x1000',
      coeff_in2_node_A_r1: '0x1000',
      coeff_out_node_A_r1: '0x1800', // -0.5
      coeff_in1_node_A_r2: '0x0001',
      coeff_in2_node_A_r2: '0x0001',
      coeff_out_node_A_r2: '0x0001', // +1.0
    }
    expect(trailSignedCorrelation(sol)).toBeCloseTo(-0.5)
  })

  it('没有完整 coeff 三元组时返回 null（调用方回退到 2^-w）', () => {
    expect(trailSignedCorrelation({ input1_r1: '0x1' })).toBeNull()
    expect(trailSignedCorrelation({
      coeff_in1_node_A_r1: '0x1000',
      coeff_in2_node_A_r1: '0x1000',
    })).toBeNull()
  })

  it('带符号聚合会相消，而不是幅值相加', () => {
    const neg = { coeff_in1_node_A_r1: '0x1000', coeff_in2_node_A_r1: '0x1000', coeff_out_node_A_r1: '0x1800' } // -0.5
    const pos = { coeff_in1_node_A_r1: '0x0001', coeff_in2_node_A_r1: '0x0001', coeff_out_node_A_r1: '0x0001' } // +1
    const signed = trailSignedCorrelation(neg)! + trailSignedCorrelation(pos)!
    expect(signed).toBeCloseTo(0.5)
    expect(Math.abs(trailSignedCorrelation(neg)!)).toBeLessThan(1)
  })

  it('字宽从边界掩码推断，32-bit 高位不被截断', () => {
    // 边界 '0x00000000' 是 8 个 hex 位 → 32 bit；高位掩码 0x80000000 参与计算
    const sol = {
      input1_r1: '0x00000000',
      output1_r1: '0x80000000',
      coeff_in1_node_A_r1: '0x00000000',
      coeff_in2_node_A_r1: '0x00000000',
      coeff_out_node_A_r1: '0x80000000',
    }
    expect(inferWordWidth(sol)).toBe(32)
    expect(trailSignedCorrelation(sol)).toBeCloseTo(0)   // 32 bit：z_31 平衡
    expect(trailSignedCorrelation(sol, 16)).toBeCloseTo(1) // 旧写死 16 会截断成 c=0
    expect(inferWordWidth({ input1_r1: '0x2800' })).toBe(16)
    expect(inferWordWidth({})).toBe(16)
  })
})
