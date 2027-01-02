// frontend/src/utils/constraintParser.test.ts

import { describe, it, expect } from 'vitest'
import {
  parseConstraintValue,
  validateConstraintValue,
  bitsToString
} from './constraintParser'

describe('constraintParser', () => {
  describe('parseConstraintValue - hexadecimal', () => {
    it('should parse simple hex value', () => {
      const bits = parseConstraintValue('0x80', 'hex', 8)

      expect(bits.length).toBe(8)
      expect(bits[7]!.value).toBe(1)  // 最高位
      expect(bits[0]!.value).toBe(0)  // 最低位
    })

    it('should parse hex value with wildcard', () => {
      const bits = parseConstraintValue('0x8?', 'hex', 8)

      expect(bits.length).toBe(8)
      expect(bits[7]!.value).toBe(1)
      expect(bits[4]!.value).toBe(0)
      expect(bits[3]!.value).toBe('free')  // 低 4 位为通配符
      expect(bits[0]!.value).toBe('free')
    })

    it('should pad to width if value is shorter', () => {
      const bits = parseConstraintValue('0x8', 'hex', 16)

      expect(bits.length).toBe(16)
      expect(bits[4]!.value).toBe(0)  // 高位补零
      expect(bits[3]!.value).toBe(1)  // 原值
    })

    it('should truncate if value is longer', () => {
      const bits = parseConstraintValue('0xFFFF', 'hex', 8)

      expect(bits.length).toBe(8)
    })
  })

  describe('parseConstraintValue - binary', () => {
    it('should parse simple binary value', () => {
      const bits = parseConstraintValue('0b10000000', 'bin', 8)

      expect(bits.length).toBe(8)
      expect(bits[7]!.value).toBe(1)
      expect(bits[6]!.value).toBe(0)
    })

    it('should parse binary value with wildcard', () => {
      const bits = parseConstraintValue('0b10?0', 'bin', 4)

      expect(bits.length).toBe(4)
      expect(bits[3]!.value).toBe(1)
      expect(bits[2]!.value).toBe(0)
      expect(bits[1]!.value).toBe('free')
      expect(bits[0]!.value).toBe(0)
    })
  })

  describe('parseConstraintValue - decimal', () => {
    it('should parse simple decimal value', () => {
      const bits = parseConstraintValue('128', 'dec', 8)

      expect(bits.length).toBe(8)
      expect(bits[7]!.value).toBe(1)
      expect(bits[0]!.value).toBe(0)
    })

    it('should throw error for negative decimal', () => {
      expect(() => parseConstraintValue('-1', 'dec', 8)).toThrow('Negative values')
    })

    it('should throw error for decimal exceeding width', () => {
      expect(() => parseConstraintValue('256', 'dec', 8)).toThrow('exceeds')
    })

    it('should throw error for decimal with wildcard', () => {
      expect(() => parseConstraintValue('12?', 'dec', 8)).toThrow('Invalid')
    })
  })

  describe('validateConstraintValue', () => {
    it('should validate correct hex format', () => {
      const result = validateConstraintValue('0x80', 'hex', 8)
      expect(result.valid).toBe(true)
    })

    it('should validate hex with wildcard', () => {
      const result = validateConstraintValue('0x8?', 'hex', 8)
      expect(result.valid).toBe(true)
    })

    it('should reject invalid hex format', () => {
      const result = validateConstraintValue('80', 'hex', 8)
      expect(result.valid).toBe(false)
      expect(result.error).toContain('0x')
    })

    it('should validate correct binary format', () => {
      const result = validateConstraintValue('0b1000', 'bin', 4)
      expect(result.valid).toBe(true)
    })

    it('should reject decimal with wildcard', () => {
      const result = validateConstraintValue('12?', 'dec', 8)
      expect(result.valid).toBe(false)
      expect(result.error).toContain('纯数字')
    })

    it('should reject empty value', () => {
      const result = validateConstraintValue('', 'hex', 8)
      expect(result.valid).toBe(false)
      expect(result.error).toContain('不能为空')
    })
  })

  describe('bitsToString', () => {
    it('should convert bits back to hex', () => {
      const bits = parseConstraintValue('0x80', 'hex', 8)
      const str = bitsToString(bits, 'hex')
      expect(str).toBe('0x80')
    })

    it('should convert bits with wildcard back to hex', () => {
      const bits = parseConstraintValue('0x8?', 'hex', 8)
      const str = bitsToString(bits, 'hex')
      expect(str).toBe('0x8?')
    })

    it('should convert bits back to decimal', () => {
      const bits = parseConstraintValue('128', 'dec', 8)
      const str = bitsToString(bits, 'dec')
      expect(str).toBe('128')
    })
  })
})