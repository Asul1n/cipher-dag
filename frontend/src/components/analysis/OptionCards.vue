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

.option-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: $spacing-md;

  &.vertical {
    grid-template-columns: 1fr;
  }
}

.option-card {
  position: relative;
  padding: $spacing-lg;
  background: var(--bg-card);
  border: 2px solid var(--border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: all $transition-base;
  box-shadow: $shadow-sm;

  &:hover {
    border-color: var(--border-strong);
    transform: translateY(-2px);
    box-shadow: $shadow-md;
  }

  &.active {
    border-color: $color-primary;
    border-width: 2px;
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.08), rgba(16, 185, 129, 0.03));
    box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.15), $shadow-md;

    .option-header {
      opacity: 1;
    }

    .option-indicator {
      background: $color-primary;
      border-color: $color-primary;
    }

    .option-title {
      color: $color-primary;
      font-weight: $font-weight-bold;
    }

    .option-desc {
      color: #059669; // darker shade of primary color
    }
  }

  &.disabled {
    cursor: not-allowed;
    opacity: 0.45;

    &:hover {
      border-color: var(--border);
      transform: none;
      box-shadow: $shadow-sm;
    }
  }
}

.option-header {
  display: flex;
  justify-content: flex-end;
  margin-bottom: $spacing-sm;
  opacity: 0;
  transition: opacity $transition-base;
}

.option-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: transparent;
  border: 2px solid var(--border);
  transition: all $transition-base;

  .check-icon {
    color: white;
    font-size: 14px;
    font-weight: bold;
  }
}

.option-body {
  min-height: 40px;
}

.option-title {
  font-size: $font-size-md;
  font-weight: $font-weight-semibold;
  color: $color-text-primary-dark;
  margin-bottom: $spacing-xs;
  transition: color $transition-fast;
}

.option-desc {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;
  transition: color $transition-fast;
}
</style>