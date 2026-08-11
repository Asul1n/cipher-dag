<template>
  <el-dialog
    v-model="visible"
    :title="`${sboxName} S-box 矩阵 (${bitwidth}-bit)`"
    width="90%"
    top="5vh"
    @close="$emit('update:modelValue', false)"
  >
    <div class="matrix-container">
      <!-- 4-bit S-box (4x4) -->
      <div v-if="bitwidth === 4" class="sbox-matrix small">
        <div class="matrix-label">
          <span></span>
          <span v-for="j in 4" :key="j" class="col-label">{{ (j-1).toString(16).toUpperCase() }}</span>
        </div>
        <div v-for="i in 4" :key="i" class="matrix-row">
          <span class="row-label">{{ (i-1).toString(16).toUpperCase() }}</span>
          <div v-for="j in 4" :key="j" class="cell">
            <span class="cell-value">{{ getCellValue(i-1, j-1) }}</span>
          </div>
        </div>
      </div>

      <!-- 8-bit S-box (16x16) -->
      <div v-else class="sbox-matrix large">
        <div class="matrix-label">
          <span class="corner"></span>
          <span v-for="j in 16" :key="j" class="col-label">{{ (j-1).toString(16).toUpperCase() }}</span>
        </div>
        <div v-for="i in 16" :key="i" class="matrix-row">
          <span class="row-label">{{ (i-1).toString(16).toUpperCase() }}</span>
          <div
            v-for="j in 16"
            :key="j"
            class="cell"
            :style="{ backgroundColor: getCellColor(i-1, j-1) }"
            :title="getCellTooltip(i-1, j-1)"
          >
            <span class="cell-value">{{ getCellValue(i-1, j-1) }}</span>
          </div>
        </div>
      </div>

      <div class="info-section">
        <el-tag>总长度: {{ table.length }} 个值</el-tag>
        <el-tag type="info">位宽: {{ bitwidth }}-bit</el-tag>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  modelValue: boolean
  table: number[]
  bitwidth: number
  sboxName: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const tableSize = computed(() => Math.pow(2, props.bitwidth))

function getCellValue(row: number, col: number): string {
  const sqrt = Math.sqrt(tableSize.value)
  const index = row * sqrt + col
  const value = props.table[index]
  return value !== undefined ? value.toString(16).toUpperCase().padStart(props.bitwidth / 4 || 2, '0') : '00'
}

function getCellColor(row: number, col: number): string {
  const index = row * 16 + col
  const value = props.table[index]
  const diff = Math.abs(value - index)
  const intensity = Math.min(diff / 255, 1)
  const r = Math.floor(intensity * 255)
  const b = Math.floor((1 - intensity) * 255)
  return `rgba(${r}, 100, ${b}, 0.3)`
}

function getCellTooltip(row: number, col: number): string {
  const index = row * 16 + col
  const value = props.table[index]
  return `输入: 0x${index.toString(16).toUpperCase()} → 输出: 0x${value.toString(16).toUpperCase()}`
}
</script>

<style scoped lang="scss">
.matrix-container {
  padding: 20px;
}

.sbox-matrix {
  display: flex;
  flex-direction: column;
  gap: 2px;
  background: #f5f7fa;
  padding: 15px;
  border-radius: 8px;

  &.small .cell {
    width: 60px;
    height: 60px;
    font-size: 18px;
  }

  &.large .cell {
    width: 40px;
    height: 40px;
    font-size: 12px;
  }

  .matrix-label {
    display: flex;
    align-items: center;
    margin-bottom: 5px;

    .corner { width: 40px; }
    .col-label {
      flex: 1;
      text-align: center;
      font-weight: 600;
      color: #409eff;
      font-size: 13px;
    }
  }

  .matrix-row {
    display: flex;
    align-items: center;
    gap: 2px;

    .row-label {
      width: 40px;
      font-weight: 600;
      color: #409eff;
      font-size: 13px;
      text-align: center;
    }
  }

  .cell {
    display: flex;
    align-items: center;
    justify-content: center;
    background: white;
    border: 1px solid #dcdfe6;
    border-radius: 4px;

    .cell-value {
      font-family: 'Courier New', monospace;
      font-weight: 600;
      color: #303133;
    }
  }
}

.info-section {
  margin-top: 20px;
  display: flex;
  gap: 10px;
}
</style>
