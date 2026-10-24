<!-- frontend/src/components/analysis/OptionCards.vue -->
<template>
  <div class="option-cards" :class="{ vertical: direction === 'vertical' }">
    <div
      v-for="option in options"
      :key="option.value"
      class="option-card"
      :class="{ active: modelValue === option.value, disabled: option.disabled }"
      @click="!option.disabled && select(option.value)"
    >
      <div class="option-header">
        <el-tag v-if="option.disabled" size="small" type="info">后续版本</el-tag>
        <span v-else class="option-indicator">
          <el-icon v-if="modelValue === option.value" class="check-icon">
            <Check />
          </el-icon>
        </span>
      </div>
      <div class="option-body">
        <div class="option-title">{{ option.label }}</div>
        <div v-if="option.desc" class="option-desc">{{ option.desc }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Check } from '@element-plus/icons-vue'

interface Option {
  value: string
  label: string
  desc?: string
  disabled?: boolean
}

interface Props {
  modelValue: string
  options: Option[]
  direction?: 'horizontal' | 'vertical'
}

const props = withDefaults(defineProps<Props>(), {
  direction: 'horizontal'
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

function select(value: string) {
  const option = props.options.find(o => o.value === value)
  if (option?.disabled) return
  emit('update:modelValue', value)
}
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

// 工业式紧凑分段选项：内联胶囊，指示点与标题同行，描述为小字注脚
.option-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;

  &.vertical {
    flex-direction: column;
  }
}

.option-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px 5px 9px;
  background: #fff;
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  cursor: pointer;
  transition:
    border-color $transition-fast,
    background-color $transition-fast,
    box-shadow $transition-fast;

  &:hover {
    border-color: rgba(13, 148, 136, 0.45);
  }

  &.active {
    border-color: $color-primary;
    background: rgba(13, 148, 136, 0.06);
    box-shadow: 0 0 0 1px rgba(13, 148, 136, 0.35) inset;

    .option-indicator {
      background: $color-primary;
      border-color: $color-primary;
    }

    .option-title {
      color: #0f3d37;
      font-weight: $font-weight-bold;
    }
  }

  &.disabled {
    cursor: not-allowed;
    opacity: 0.45;
    background: var(--bg-subtle);

    &:hover {
      border-color: var(--border-strong);
    }
  }
}

.option-header {
  display: flex;
  align-items: center;
  margin: 0;
}

.option-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: transparent;
  border: 1.5px solid var(--border-strong);
  transition: all $transition-fast;

  .check-icon {
    color: #fff;
    font-size: 10px;
    font-weight: bold;
  }
}

.option-body {
  min-height: 0;
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.option-title {
  font-size: $font-size-base;
  font-weight: $font-weight-medium;
  color: $color-text-primary-dark;
  transition: color $transition-fast;
  white-space: nowrap;
}

.option-desc {
  font-size: $font-size-xs;
  color: $color-text-muted;
  line-height: 1.4;
  transition: color $transition-fast;
  white-space: nowrap;
}
</style>