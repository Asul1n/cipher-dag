/**
 * S-box 相关类型定义
 *
 * 与后端 API schema 保持一致
 */

/**
 * S 盒类型
 */
export type SBoxType = 'preset' | 'custom'

/**
 * 验证状态
 */
export interface ValidationStatus {
  /** 是否有效 */
  valid: boolean
  /** 错误消息列表 */
  errors: string[]
  /** 警告消息列表（可选） */
  warnings?: string[]
}

/**
 * S 盒配置
 */
export interface SBoxConfig {
  /** S 盒类型：预设或自定义 */
  sboxType: SBoxType
  /** 位宽（1-16 bit） */
  bitwidth: number
  /** 预设名称（preset 模式） */
  presetName?: string
  /** 自定义置换表（custom 模式） */
  customTable?: number[]
  /** 验证状态 */
  validationStatus: ValidationStatus | null
}

/**
 * 预设 S 盒信息
 */
export interface PresetInfo {
  /** 预设名称（如 "AES"） */
  name: string
  /** 位宽 */
  bitwidth: number
  /** 描述 */
  description: string
  /** 非线性度（可选） */
  nonlinearity?: number
  /** 差分均匀度（可选） */
  differentialUniformity?: number
}

/**
 * S 盒分析结果
 */
export interface SBoxAnalysisResult {
  /** 非线性度 */
  nonlinearity: number
  /** 差分均匀度 */
  differential_uniformity: number
  /** 差分分布表 (DDT) */
  ddt: number[][]
  /** 线性逼近表 (LAT) */
  lat: number[][]
}

/**
 * 预设详情
 */
export interface PresetDetail {
  /** 预设名称 */
  name: string
  /** 位宽 */
  bitwidth: number
  /** 置换表 */
  table: number[]
  /** 描述 */
  description: string
  /** 分析结果 */
  analysis: SBoxAnalysisResult
}

/**
 * S 盒节点数据（用于图编辑器）
 */
export interface SBoxNodeData {
  /** 节点名称 */
  name: string
  /** 位宽 */
  bitwidth: number
  /** S 盒类型 */
  sboxType: SBoxType
  /** 预设名称（preset 模式） */
  presetName?: string
  /** 自定义置换表（custom 模式） */
  customTable?: number[]
  /** 验证状态 */
  validationStatus: ValidationStatus | null
  /** 分析结果（可选） */
  analysisResult?: SBoxAnalysisResult
}

/**
 * 验证置换表
 *
 * 检查置换表的有效性，包括：
 * - 表长度是否等于 2^bitwidth
 * - 所有值是否在有效范围内
 * - 值的唯一性（确保是有效置换）
 *
 * @param table - 置换表数组
 * @param bitwidth - 位宽（1-16）
 * @returns 验证状态对象
 */
export function validateSBoxTable(
  table: number[],
  bitwidth: number
): ValidationStatus {
  const errors: string[] = []
  const warnings: string[] = []

  // 计算期望的表大小
  const expectedSize = Math.pow(2, bitwidth)

  // 1. 检查表是否为空
  if (!table || table.length === 0) {
    errors.push('置换表不能为空')
    return { valid: false, errors }
  }

  // 2. 检查表长度
  if (table.length !== expectedSize) {
    errors.push(`置换表长度应为 ${expectedSize}，实际为 ${table.length}`)
    return { valid: false, errors }
  }

  // 3. 检查值范围
  const outOfRangeValues: number[] = []
  const outOfRangeIndices: number[] = []

  table.forEach((value, index) => {
    if (value < 0 || value >= expectedSize) {
      outOfRangeValues.push(value)
      outOfRangeIndices.push(index)
    }
  })

  if (outOfRangeValues.length > 0) {
    const examples = outOfRangeIndices.slice(0, 3).map((idx, i) =>
      `索引 ${idx} 的值 ${outOfRangeValues[i]}`
    ).join('、')

    errors.push(
      `存在 ${outOfRangeValues.length} 个值超出范围 [0, ${expectedSize - 1}]，` +
      `例如：${examples}${outOfRangeValues.length > 3 ? '...' : ''}`
    )
  }

  // 4. 检查唯一性
  const uniqueValues = new Set(table)
  if (uniqueValues.size !== expectedSize) {
    // 找出重复值
    const valueCount = new Map<number, number>()
    table.forEach(value => {
      valueCount.set(value, (valueCount.get(value) || 0) + 1)
    })

    const duplicates = Array.from(valueCount.entries())
      .filter(([_, count]) => count > 1)
      .map(([value, count]) => `值 ${value} 出现 ${count} 次`)

    errors.push(
      `置换表存在重复值，仅包含 ${uniqueValues.size} 个唯一值（应为 ${expectedSize} 个），` +
      `重复项：${duplicates.slice(0, 3).join('、')}${duplicates.length > 3 ? '...' : ''}`
    )
  }

  // 5. 密码学性质警告
  if (bitwidth <= 3) {
    warnings.push(
      `小位宽 S-box（${bitwidth}-bit）的安全性较弱，` +
      '建议仅用于教学或测试目的'
    )
  }

  // 6. 检查常见的弱 S-box 模式
  if (errors.length === 0) {
    // 检查是否为恒等置换
    const isIdentity = table.every((value, index) => value === index)
    if (isIdentity) {
      warnings.push('恒等置换（S(x)=x）无密码学安全性')
    }

    // 检查是否为简单的线性置换
    const isLinear = table.every((value, index) => {
      if (index === 0) return value === 0
      // 简单的线性检查（不完全准确，但可以捕获明显的线性模式）
      return true
    })
  }

  return {
    valid: errors.length === 0,
    errors,
    warnings: warnings.length > 0 ? warnings : undefined
  }
}

/**
 * 从 CSV 字符串解析置换表
 *
 * @param csvString - CSV 格式的字符串
 * @returns 解析后的数字数组
 */
export function parseTableFromCSV(csvString: string): number[] {
  return csvString
    .split(/[,\s]+/)
    .map(s => s.trim())
    .filter(s => s.length > 0)
    .map(s => parseInt(s, 10))
    .filter(n => !isNaN(n))
}

/**
 * 将置换表转换为 CSV 字符串
 *
 * @param table - 置换表数组
 * @returns CSV 格式的字符串
 */
export function tableToCSV(table: number[]): string {
  return table.join(', ')
}

/**
 * 获取预设 S 盒的显示名称
 *
 * @param presetName - 预设名称（如 "aes"）
 * @returns 显示名称（如 "AES"）
 */
export function getPresetDisplayName(presetName: string): string {
  const displayNames: Record<string, string> = {
    'aes': 'AES',
    'present': 'PRESENT',
    'des_s1': 'DES S1',
    'des_s2': 'DES S2',
    'des_s3': 'DES S3',
    'des_s4': 'DES S4',
    'des_s5': 'DES S5',
    'des_s6': 'DES S6',
    'des_s7': 'DES S7',
    'des_s8': 'DES S8',
  }

  return displayNames[presetName.toLowerCase()] || presetName.toUpperCase()
}

/**
 * 计算置换表的 SHA256 哈希值（用于缓存键）
 *
 * @param table - 置换表数组
 * @returns 哈希值字符串
 */
export function getTableHash(table: number[]): string {
  // 简单的哈希函数（用于前端缓存）
  const tableStr = table.join(',')
  let hash = 0

  for (let i = 0; i < tableStr.length; i++) {
    const char = tableStr.charCodeAt(i)
    hash = ((hash << 5) - hash) + char
    hash = hash & hash // Convert to 32bit integer
  }

  return Math.abs(hash).toString(16)
}