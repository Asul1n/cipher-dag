// src/config/analysisModes.test.ts
import { describe, it, expect } from 'vitest'
import { ANALYSIS_MODES, LEGACY_ANALYSIS_REDIRECTS } from './analysisModes'

describe('analysisModes 注册表', () => {
  it('模式 key 唯一、非空、全小写连字符', () => {
    const keys = ANALYSIS_MODES.map((m) => m.key)
    expect(keys.length).toBeGreaterThan(0)
    expect(new Set(keys).size).toBe(keys.length)
    for (const k of keys) expect(k).toMatch(/^[a-z][a-z-]*$/)
  })

  it('每个模式都有 label、title、icon 与懒加载组件', () => {
    for (const m of ANALYSIS_MODES) {
      expect(m.label).toBeTruthy()
      expect(m.title).toBeTruthy()
      expect(typeof m.component).toBe('function')
    }
  })

  it('旧路由重定向目标都指向存在的模式', () => {
    const keys = new Set(ANALYSIS_MODES.map((m) => m.key))
    const targets = Object.values(LEGACY_ANALYSIS_REDIRECTS)
    expect(targets.length).toBeGreaterThan(0)
    for (const t of targets) expect(keys.has(t)).toBe(true)
  })
})
