<template>
  <div class="analysis-panel">
    <h3 class="panel-title">⚙️ 条件约束挖掘分析</h3>
    
    <el-tabs v-model="activeTab" type="card">
      <el-tab-pane label="基于轮次约束" name="round">
        <div class="tab-content">
          <el-form label-width="120px">
            <el-form-item label="目标轮次">
              <el-input-number v-model="store.constraintParams.targetRound" :min="1" />
            </el-form-item>

            <el-form-item label="输入差分">
              <el-input v-model="store.constraintParams.inputPattern" />
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="store.submitTask('constraint')">开始遍历</el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'

const store = useAnalysisStore()
const activeTab = ref('round')
</script>