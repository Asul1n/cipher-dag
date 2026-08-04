// frontend/src/types/constraint.ts

/**
 * 约束目标类型
 */
export type ConstraintTargetType = 'input' | 'output' | 'intermediate'

/**
 * 约束值格式
 */
export type ConstraintValueFormat = 'hex' | 'bin' | 'dec'

/**
 * 单个比特约束
 */
export interface BitConstraint {
  position: number              // 比特位置（从低到高，0-indexed）
  value: 0 | 1 | 'free'        // 固定为 0/1 或自由
}

/**
 * 约束对象
 */
export interface Constraint {
  id: string                             // 约束唯一 ID (UUID)

  // 目标信息
  targetType: ConstraintTargetType       // 目标类型
  targetId: string                       // 目标节点 ID
  targetName?: string                    // 目标节点名称（用于显示）
  round: number                          // 轮次

  // 值信息
  value: string                          // 约束值（原始输入，如 "0x80", "0b10?0"）
  format: ConstraintValueFormat         // 值格式
  width: number                          // 比特宽度

  // 解析后的数据
  wildcardMask?: string                  // 通配符掩码（如 "110?"）
  bits: BitConstraint[]                  // 解析后的比特级约束

  // 元数据
  description?: string                   // 用户备注
  enabled: boolean                       // 是否启用
  createdAt: string                      // 创建时间 (ISO 8601)
  updatedAt: string                      // 更新时间 (ISO 8601)
}

/**
 * 约束模板
 */
export interface ConstraintTemplate {
  id: string
  name: string                           // 模板名称
  description?: string                   // 模板描述
  algorithm?: string                     // 关联算法（可选）
  constraints: Constraint[]              // 约束列表
  createdAt: string
  updatedAt: string
}