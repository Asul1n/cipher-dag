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

  it('携带搜索深度，不再发送已删除的最大活跃 S-box / 字符串阈值', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x1',
      outputDiff: '0x0',
      searchDepth: 8,
    })
    expect(extras.searchDepth).toBe(8)
    expect('maxActiveSBoxes' in extras).toBe(false)
    expect('threshold' in extras).toBe(false)
  })

  it('outputDiff 为 undefined 时整个省略该键（后端据此不注入输出约束）', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x00000001',
    })
    expect('outputDiff' in extras).toBe(false)
    expect(extras.inputDiff).toBe('0x00000001')
  })

  it('outputDiff 为 null 时整个省略该键', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x1',
      outputDiff: null as unknown as string,
    })
    expect('outputDiff' in extras).toBe(false)
  })

  it('outputDiff 为空数组时整个省略该键', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'branch',
      inputDiff: ['0x1'],
      outputDiff: [],
    })
    expect('outputDiff' in extras).toBe(false)
  })

  it('outputDiff 为空白字符串时整个省略该键', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x1',
      outputDiff: '   ',
    })
    expect('outputDiff' in extras).toBe(false)
  })

  it('outputDiff 存在时保留该键（含空串占位数组）', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'branch',
      inputDiff: ['0x1', '0x0'],
      outputDiff: ['0x0', '0x0'],
    })
    expect('outputDiff' in extras).toBe(true)
    expect(extras.outputDiff).toEqual(['0x0', '0x0'])
  })

  it('省略 inputDiff 时整个省略该键（只固定输出）', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      outputDiff: '0x80000000',
    })
    expect('inputDiff' in extras).toBe(false)
    expect(extras.outputDiff).toBe('0x80000000')
  })

  it('两端都给时两个键都在', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x00000001',
      outputDiff: '0x80000000',
    })
    expect(extras.inputDiff).toBe('0x00000001')
    expect(extras.outputDiff).toBe('0x80000000')
  })
})
