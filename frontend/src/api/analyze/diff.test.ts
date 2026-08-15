import { describe, it, expect } from 'vitest'
import { buildFixedPathExtras } from './diff'

describe('buildFixedPathExtras', () => {
  it('branch 模式输出数组', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'branch',
      inputDiff: ['0x1', '0x2'],
      outputDiff: ['0x0', '0x8'],
    })
    expect(extras).toMatchObject({
      domain: 'differential',
      inputMode: 'branch',
      inputDiff: ['0x1', '0x2'],
      outputDiff: ['0x0', '0x8'],
    })
  })

  it('state 模式输出字符串', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x00000001',
      outputDiff: '0x80000000',
    })
    expect(extras.inputDiff).toBe('0x00000001')
    expect(extras.outputDiff).toBe('0x80000000')
  })

  it('携带搜索参数', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x1',
      outputDiff: '0x0',
      searchDepth: 8,
      maxActiveSBoxes: 10,
      threshold: '2^-32',
    })
    expect(extras.searchDepth).toBe(8)
    expect(extras.threshold).toBe('2^-32')
  })
})
