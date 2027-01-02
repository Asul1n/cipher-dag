// frontend/src/utils/constraintParser.ts

import type { ConstraintValueFormat, BitConstraint } from '@/types/constraint'

/**
 * 解析约束值，支持通配符
 */
export function parseConstraintValue(
  value: string,
  format: ConstraintValueFormat,
  width: number
): BitConstraint[] {
  switch (format) {
    case 'hex':
      return parseHexValue(value, width)
    case 'bin':
      return parseBinaryValue(value, width)
    case 'dec':
      return parseDecimalValue(value, width)
    default:
      throw new Error(`Unsupported format: ${format}`)
  }
}

/**
 * 解析十六进制值（支持通配符 ?）
 */
function parseHexValue(value: string, width: number): BitConstraint[] {
  // 移除 0x 前缀
  const hexStr = value.startsWith('0x') ? value.slice(2) : value

  // 展开每个十六进制位为 4 个比特
  const bits: BitConstraint[] = []
  for (const hexDigit of hexStr) {
    if (hexDigit === '?') {
      // 通配符：4 个自由比特
      for (let i = 0; i < 4; i++) {
        bits.push({ position: bits.length, value: 'free' })
      }
    } else {
      // 固定值：展开为 4 个比特
      const val = parseInt(hexDigit, 16)
      if (isNaN(val)) {
        throw new Error(`Invalid hex digit: ${hexDigit}`)
      }
      for (let i = 3; i >= 0; i--) {
        bits.push({ position: bits.length, value: ((val >> i) & 1) as 0 | 1 })
      }
    }
  }

  // 反转顺序（用户输入从高到低，我们存储从低到高）
  const reversed = bits.reverse()
  reversed.forEach((bit, index) => {
    bit.position = index
  })

  // 截断或填充到目标宽度
  return adjustToWidth(reversed, width)
}

/**
 * 解析二进制值（支持通配符 ?）
 */
function parseBinaryValue(value: string, width: number): BitConstraint[] {
  // 移除 0b 前缀
  const binStr = value.startsWith('0b') ? value.slice(2) : value

  const bits: BitConstraint[] = []
  for (const binDigit of binStr) {
    if (binDigit === '?') {
      bits.push({ position: bits.length, value: 'free' })
    } else if (binDigit === '0' || binDigit === '1') {
      bits.push({ position: bits.length, value: parseInt(binDigit, 10) as 0 | 1 })
    } else {
      throw new Error(`Invalid binary digit: ${binDigit}`)
    }
  }

  // 反转顺序（用户输入从高到低，我们存储从低到高）
  const reversed = bits.reverse()
  reversed.forEach((bit, index) => {
    bit.position = index
  })

  return adjustToWidth(reversed, width)
}

/**
 * 解析十进制值（不支持通配符）
 */
function parseDecimalValue(value: string, width: number): BitConstraint[] {
  // 检查是否只包含数字（不含负号、通配符等）
  if (!/^\d+$/.test(value)) {
    if (value.startsWith('-')) {
      throw new Error('Negative values are not supported')
    }
    throw new Error(`Invalid decimal value: ${value}`)
  }

  const num = parseInt(value, 10)
  if (isNaN(num)) {
    throw new Error(`Invalid decimal value: ${value}`)
  }

  if (num < 0) {
    throw new Error('Negative values are not supported')
  }

  if (num >= Math.pow(2, width)) {
    throw new Error(`Value ${num} exceeds ${width} bits`)
  }

  // 展开为比特数组
  const bits: BitConstraint[] = []
  for (let i = 0; i < width; i++) {
    bits.push({ position: i, value: ((num >> i) & 1) as 0 | 1 })
  }

  return bits
}

/**
 * 调整比特数组到目标宽度
 */
function adjustToWidth(bits: BitConstraint[], width: number): BitConstraint[] {
  if (bits.length === width) {
    return bits
  }

  if (bits.length > width) {
    // 截断高位（保留低位）
    return bits.slice(0, width)
  }

  // 高位补零
  const padded = [...bits]
  for (let i = bits.length; i < width; i++) {
    padded.push({ position: i, value: 0 })
  }

  return padded
}

/**
 * 验证约束值格式
 */
export function validateConstraintValue(
  value: string,
  format: ConstraintValueFormat,
  width: number
): { valid: boolean; error?: string } {
  try {
    // 检查空值
    if (!value || value.trim() === '') {
      return { valid: false, error: '约束值不能为空' }
    }

    // 检查格式匹配
    if (format === 'hex' && !value.match(/^0x[0-9a-fA-F?]+$/)) {
      return { valid: false, error: '十六进制格式应为 0x 开头，后跟 0-9, a-f, A-F 或 ?' }
    }

    if (format === 'bin' && !value.match(/^0b[01?]+$/)) {
      return { valid: false, error: '二进制格式应为 0b 开头，后跟 0, 1 或 ?' }
    }

    if (format === 'dec' && !value.match(/^\d+$/)) {
      return { valid: false, error: '十进制格式应为纯数字' }
    }

    // 检查通配符只在十六进制和二进制中
    if (format === 'dec' && value.includes('?')) {
      return { valid: false, error: '十进制格式不支持通配符' }
    }

    // 尝试解析
    parseConstraintValue(value, format, width)

    return { valid: true }
  } catch (error) {
    return {
      valid: false,
      error: error instanceof Error ? error.message : '未知错误'
    }
  }
}

/**
 * 将比特数组转换回字符串表示
 */
export function bitsToString(bits: BitConstraint[], format: ConstraintValueFormat): string {
  if (format === 'dec') {
    // 十进制不支持通配符，只能全固定
    if (bits.some(b => b.value === 'free')) {
      throw new Error('Cannot convert bits with wildcards to decimal')
    }

    let num = 0
    for (const bit of bits) {
      if (bit.value === 1) {
        num += Math.pow(2, bit.position)
      }
    }
    return num.toString()
  }

  if (format === 'hex') {
    let result = '0x'
    for (let i = bits.length - 4; i >= 0; i -= 4) {
      const nibbleBits = bits.slice(i, i + 4)
      const hasWildcard = nibbleBits.some(b => b.value === 'free')

      if (hasWildcard) {
        result += '?'
      } else {
        let nibble = 0
        for (const bit of nibbleBits) {
          if (bit.value === 1) {
            nibble += Math.pow(2, bit.position - i)
          }
        }
        result += nibble.toString(16).toUpperCase()
      }
    }
    return result
  }

  if (format === 'bin') {
    let result = '0b'
    for (let i = bits.length - 1; i >= 0; i--) {
      const bit = bits[i]
      if (!bit || bit.value === 'free') {
        result += '?'
      } else {
        result += bit.value.toString()
      }
    }
    return result
  }

  throw new Error(`Unsupported format: ${format}`)
}