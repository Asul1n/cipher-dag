<!-- frontend/src/views/analysis-modes/ConstraintModePanel.vue -->
<template>
  <ConfigPageLayout title="条件约束挖掘" subtitle="基于轮次约束定向搜索满足特定条件的差分传播。">
    <template #content>
      <ConfigCard title="约束条件" cardId="constraint-conditions" :index="1">
        <div class="constraint-form">
          <div class="constraint-field">
            <label class="field-label">目标轮次</label>
            <el-input-number
              v-model="store.constraintParams.targetRound"
              :min="1"
              class="full-width"
            />
          </div>

          <div class="constraint-field">
            <label class="field-label">输入差分</label>
            <el-input
              v-model="store.constraintParams.inputPattern"
              placeholder="例如: 0x80000000"
            />
          </div>
        </div>
      </ConfigCard>

      <ConfigCard title="说明" cardId="constraint-notes" :index="2" :defaultCollapsed="true">
        <div class="methodology-content">
          <p>
            约束挖掘模式会遍历指定轮次内的所有可能传播，找出满足输入差分条件的候选路径。
          </p>
          <ul class="doc-notes">
            <li>建议先通过自动搜索缩小输入差分范围</li>
            <li>目标轮次不宜过大，以免搜索空间爆炸</li>
            <li>结果可用于后续固定路径验证</li>
          </ul>
        </div>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="store.submitTask('constraint')">
            <el-icon><VideoPlay /></el-icon>
            <span>开始遍历</span>
          </el-button>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { VideoPlay } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'

const store = useAnalysisStore()

const summaryItems = computed(() => [
  { label: '目标轮次', value: store.constraintParams.targetRound || 0 },
  { label: '输入差分', value: store.constraintParams.inputPattern || '-' }
])
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.constraint-form {
  display: flex;
  flex-direction: column;
  gap: $spacing-lg;
}

.constraint-field {
  .field-label {
    display: block;
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    margin-bottom: $spacing-sm;
  }

  :deep(.el-input__wrapper),
  :deep(.el-input-number .el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.methodology-content {
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;

  p {
    margin-bottom: $spacing-md;
  }
}

.doc-notes {
  padding-left: $spacing-lg;
  margin: $spacing-md 0 0;

  li {
    margin-bottom: $spacing-sm;
  }
}

.primary-action {
  width: 100%;
  height: 44px;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.full-width {
  width: 100%;
}
</style>