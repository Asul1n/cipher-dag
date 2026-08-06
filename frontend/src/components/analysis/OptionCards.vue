<!-- frontend/src/components/analysis/OptionCards.vue -->
<template>
  <div class="option-cards" :class="{ vertical: direction === 'vertical' }">
    <div
      v-for="option in options"
      :key="option.value"
      class="option-card"
      :class="{ active: modelValue === option.value }"
      @click="select(option.value)"
    >
      <span class="option-indicator"></span>
      <div class="option-body">
        <div class="option-title">{{ option.label }}</div>
        <div v-if="option.desc" class="option-desc">{{ option.desc }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
interface Option {
  value: string
  label: string
  desc?: string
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
  padding: $spacing-md $spacing-lg;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: border-color $transition-fast, background $transition-fast;

  &:hover {
    border-color: var(--border-strong);
  }

  &.active {
    border-color: $color-primary;
    background: $color-primary-subtle;

    .option-indicator {
      transform: scale(1);
    }

    .option-title {
      color: $color-primary;
    }
  }
}

.option-indicator {
  position: absolute;
  top: $spacing-md;
  right: $spacing-md;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: $color-primary;
  transform: scale(0);
  transition: transform $transition-base;
}

.option-title {
  font-size: $font-size-md;
  font-weight: $font-weight-semibold;
  color: $color-text-primary-dark;
  margin-bottom: 4px;
}

.option-desc {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;
}
</style>