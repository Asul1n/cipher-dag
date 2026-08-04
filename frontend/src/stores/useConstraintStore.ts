// frontend/src/stores/useConstraintStore.ts

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { Constraint, ConstraintTemplate } from '@/types/constraint'

export const useConstraintStore = defineStore('constraint', () => {
  // ==================== State ====================

  // 约束列表（按 ID 索引）
  const constraints = ref<Map<string, Constraint>>(new Map())

  // 约束模板库
  const templates = ref<Map<string, ConstraintTemplate>>(new Map())

  // 当前编辑的约束 ID
  const editingConstraintId = ref<string | null>(null)

  // 约束管理面板是否可见
  const isManagerVisible = ref(false)

  // ==================== Computed ====================

  // 启用的约束列表
  const enabledConstraints = computed(() => {
    return Array.from(constraints.value.values()).filter(c => c.enabled)
  })

  // 按目标节点分组的约束
  const constraintsByTarget = computed(() => {
    const grouped = new Map<string, Constraint[]>()
    constraints.value.forEach((constraint) => {
      const key = `${constraint.targetId}_r${constraint.round}`
      if (!grouped.has(key)) {
        grouped.set(key, [])
      }
      grouped.get(key)!.push(constraint)
    })
    return grouped
  })

  // 约束总数
  const constraintCount = computed(() => constraints.value.size)

  // 启用约束数量
  const enabledCount = computed(() => enabledConstraints.value.length)

  // ==================== Actions ====================

  /**
   * 添加约束
   */
  function addConstraint(constraintData: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'>): string {
    const id = generateId()
    const now = new Date().toISOString()

    const constraint: Constraint = {
      ...constraintData,
      id,
      createdAt: now,
      updatedAt: now
    }

    constraints.value.set(id, constraint)
    saveToLocalStorage()

    return id
  }

  /**
   * 更新约束
   */
  function updateConstraint(id: string, updates: Partial<Constraint>): void {
    const constraint = constraints.value.get(id)
    if (!constraint) {
      console.warn(`Constraint not found: ${id}`)
      return
    }

    Object.assign(constraint, updates, { updatedAt: new Date().toISOString() })
    constraints.value.set(id, { ...constraint })
    saveToLocalStorage()
  }

  /**
   * 删除约束
   */
  function deleteConstraint(id: string): void {
    constraints.value.delete(id)
    saveToLocalStorage()
  }

  /**
   * 切换约束启用状态
   */
  function toggleConstraint(id: string): void {
    const constraint = constraints.value.get(id)
    if (!constraint) {
      console.warn(`Constraint not found: ${id}`)
      return
    }

    constraint.enabled = !constraint.enabled
    constraint.updatedAt = new Date().toISOString()
    constraints.value.set(id, { ...constraint })
    saveToLocalStorage()
  }

  /**
   * 清空所有约束
   */
  function clearAllConstraints(): void {
    constraints.value.clear()
    saveToLocalStorage()
  }

  /**
   * 批量导入约束
   */
  function importConstraints(importedConstraints: Constraint[]): void {
    importedConstraints.forEach(constraint => {
      constraints.value.set(constraint.id, constraint)
    })
    saveToLocalStorage()
  }

  /**
   * 导出约束
   */
  function exportConstraints(): Constraint[] {
    return Array.from(constraints.value.values())
  }

  /**
   * 保存为模板
   */
  function saveAsTemplate(name: string, description?: string): string {
    const id = generateId()
    const now = new Date().toISOString()

    const template: ConstraintTemplate = {
      id,
      name,
      description,
      constraints: Array.from(constraints.value.values()),
      createdAt: now,
      updatedAt: now
    }

    templates.value.set(id, template)
    saveTemplatesToLocalStorage()

    return id
  }

  /**
   * 应用模板
   */
  function applyTemplate(templateId: string): void {
    const template = templates.value.get(templateId)
    if (!template) {
      console.warn(`Template not found: ${templateId}`)
      return
    }

    // 清空现有约束
    constraints.value.clear()

    // 导入模板约束
    template.constraints.forEach(constraint => {
      const newId = generateId()
      constraints.value.set(newId, {
        ...constraint,
        id: newId,
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString()
      })
    })

    saveToLocalStorage()
  }

  /**
   * 删除模板
   */
  function deleteTemplate(templateId: string): void {
    templates.value.delete(templateId)
    saveTemplatesToLocalStorage()
  }

  /**
   * 获取节点的约束
   */
  function getNodeConstraint(nodeId: string, round: number): Constraint | undefined {
    const key = `${nodeId}_r${round}`
    const constraintList = constraintsByTarget.value.get(key)
    return constraintList?.[0]
  }

  // ==================== Persistence ====================

  /**
   * 保存到本地存储
   */
  function saveToLocalStorage(): void {
    try {
      const data = {
        version: 1,
        constraints: Array.from(constraints.value.entries())
      }
      localStorage.setItem('crypto_constraints', JSON.stringify(data))
    } catch (error) {
      console.error('Failed to save constraints to localStorage:', error)
    }
  }

  /**
   * 从本地存储加载
   */
  function loadFromLocalStorage(): void {
    try {
      const stored = localStorage.getItem('crypto_constraints')
      if (!stored) return

      const data = JSON.parse(stored)
      if (data.version !== 1) {
        console.warn('Unknown constraint data version:', data.version)
        return
      }

      constraints.value = new Map(data.constraints)
    } catch (error) {
      console.error('Failed to load constraints from localStorage:', error)
    }
  }

  /**
   * 保存模板到本地存储
   */
  function saveTemplatesToLocalStorage(): void {
    try {
      const data = {
        version: 1,
        templates: Array.from(templates.value.entries())
      }
      localStorage.setItem('crypto_constraint_templates', JSON.stringify(data))
    } catch (error) {
      console.error('Failed to save templates to localStorage:', error)
    }
  }

  /**
   * 从本地存储加载模板
   */
  function loadTemplatesFromLocalStorage(): void {
    try {
      const stored = localStorage.getItem('crypto_constraint_templates')
      if (!stored) return

      const data = JSON.parse(stored)
      if (data.version !== 1) {
        console.warn('Unknown template data version:', data.version)
        return
      }

      templates.value = new Map(data.templates)
    } catch (error) {
      console.error('Failed to load templates from localStorage:', error)
    }
  }

  // ==================== Helpers ====================

  function generateId(): string {
    return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
  }

  // ==================== Initialize ====================

  // 页面加载时从本地存储恢复
  loadFromLocalStorage()
  loadTemplatesFromLocalStorage()

  return {
    // State
    constraints,
    templates,
    editingConstraintId,
    isManagerVisible,

    // Computed
    enabledConstraints,
    constraintsByTarget,
    constraintCount,
    enabledCount,

    // Actions
    addConstraint,
    updateConstraint,
    deleteConstraint,
    toggleConstraint,
    clearAllConstraints,
    importConstraints,
    exportConstraints,
    saveAsTemplate,
    applyTemplate,
    deleteTemplate,
    getNodeConstraint,

    // Persistence
    loadFromLocalStorage,
    saveToLocalStorage
  }
})