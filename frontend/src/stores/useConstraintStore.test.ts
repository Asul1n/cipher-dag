// frontend/src/stores/useConstraintStore.test.ts

import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useConstraintStore } from './useConstraintStore'
import type { Constraint } from '@/types/constraint'

describe('useConstraintStore', () => {
  beforeEach(() => {
    // Clear localStorage before each test to prevent state pollution
    localStorage.clear()
    setActivePinia(createPinia())
  })

  describe('constraint management', () => {
    it('should add constraint', () => {
      const store = useConstraintStore()

      const id = store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        targetName: 'Input 1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      expect(id).toBeDefined()
      expect(store.constraintCount).toBe(1)
    })

    it('should update constraint', () => {
      const store = useConstraintStore()

      const id = store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      store.updateConstraint(id, { value: '0xFF' })

      const constraint = store.constraints.get(id)
      expect(constraint?.value).toBe('0xFF')
    })

    it('should delete constraint', () => {
      const store = useConstraintStore()

      const id = store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      store.deleteConstraint(id)

      expect(store.constraintCount).toBe(0)
    })

    it('should toggle constraint enabled state', () => {
      const store = useConstraintStore()

      const id = store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      store.toggleConstraint(id)

      const constraint = store.constraints.get(id)
      expect(constraint?.enabled).toBe(false)

      store.toggleConstraint(id)
      expect(constraint?.enabled).toBe(true)
    })

    it('should clear all constraints', () => {
      const store = useConstraintStore()

      store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      store.addConstraint({
        targetType: 'output',
        targetId: 'output1',
        round: 1,
        value: '0x00',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      store.clearAllConstraints()

      expect(store.constraintCount).toBe(0)
    })
  })

  describe('computed properties', () => {
    it('should compute enabled constraints', () => {
      const store = useConstraintStore()

      const id1 = store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      const id2 = store.addConstraint({
        targetType: 'output',
        targetId: 'output1',
        round: 1,
        value: '0x00',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: false
      })

      expect(store.enabledCount).toBe(1)
      expect(store.enabledConstraints[0]!.id).toBe(id1)
    })

    it('should group constraints by target', () => {
      const store = useConstraintStore()

      store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 2,
        value: '0x00',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      expect(store.constraintsByTarget.size).toBe(2)
      expect(store.constraintsByTarget.has('input1_r1')).toBe(true)
      expect(store.constraintsByTarget.has('input1_r2')).toBe(true)
    })
  })

  describe('import/export', () => {
    it('should import constraints', () => {
      const store = useConstraintStore()

      const importedConstraints: Constraint[] = [
        {
          id: 'test-1',
          targetType: 'input',
          targetId: 'input1',
          round: 1,
          value: '0x80',
          format: 'hex',
          width: 8,
          bits: [],
          enabled: true,
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString()
        }
      ]

      store.importConstraints(importedConstraints)

      expect(store.constraintCount).toBe(1)
      expect(store.constraints.has('test-1')).toBe(true)
    })

    it('should export constraints', () => {
      const store = useConstraintStore()

      store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      const exported = store.exportConstraints()

      expect(exported.length).toBe(1)
      expect(exported[0]!.value).toBe('0x80')
    })
  })

  describe('templates', () => {
    it('should save constraints as template', () => {
      const store = useConstraintStore()

      store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      const templateId = store.saveAsTemplate('Test Template', 'Test description')

      expect(templateId).toBeDefined()
      expect(store.templates.size).toBe(1)
    })

    it('should apply template', () => {
      const store = useConstraintStore()

      // 保存模板
      store.addConstraint({
        targetType: 'input',
        targetId: 'input1',
        round: 1,
        value: '0x80',
        format: 'hex',
        width: 8,
        bits: [],
        enabled: true
      })

      const templateId = store.saveAsTemplate('Test Template')

      // 清空约束
      store.clearAllConstraints()
      expect(store.constraintCount).toBe(0)

      // 应用模板
      store.applyTemplate(templateId)
      expect(store.constraintCount).toBe(1)
    })

    it('should delete template', () => {
      const store = useConstraintStore()

      const templateId = store.saveAsTemplate('Test Template')
      expect(store.templates.size).toBe(1)

      store.deleteTemplate(templateId)
      expect(store.templates.size).toBe(0)
    })
  })
})