<template>
  <el-card class="analysis-card" shadow="never">
    <template #header>
      <div class="header-content">
        <el-icon class="header-icon"><Cpu /></el-icon>
        <span class="header-title">代数特性分析报告 (ANF)</span>
      </div>
    </template>

    <div v-if="data" class="result-body">
      <div class="section-title">代数正规形式 (Algebraic Normal Form)</div>
      <div class="formula-display">
        <div v-katex="renderFormula" class="katex-math"></div>
      </div>

      <el-row :gutter="12" class="stats-row">
        <el-col :span="8">
          <div class="stat-item">
            <div class="stat-label">代数次数</div>
            <div class="stat-value">{{ data.degree }}</div>
          </div>
        </el-col>
        <el-col :span="8">
          <div class="stat-item">
            <div class="stat-label">理论偏差</div>
            <div class="stat-value">{{ data.bias.toFixed(4) }}</div>
          </div>
        </el-col>
        <el-col :span="8">
          <div class="stat-item">
            <div class="stat-label">绝对值</div>
            <div class="stat-value">{{ data.abs_bias.toFixed(4) }}</div>
          </div>
        </el-col>
      </el-row>

      <div class="evaluation-section">
        <div class="eval-header">
          <span>线性度评估 (Linearity)</span>
          <el-tag :type="linearityTag.type" size="small" effect="dark">
            {{ linearityTag.text }}
          </el-tag>
        </div>
        <el-progress 
          :percentage="Math.min(data.abs_bias * 200, 100)" 
          :stroke-width="12"
          :color="customColors"
          :show-text="false"
        />
        <div class="eval-footer">
          注：当 |ε| 越接近 0.5，函数越接近线性/仿射函数。
        </div>
      </div>
    </div>

    <el-empty v-else description="等待数据输入..." :image-size="60" />
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { formatAnfToLatex } from '@/utils/formatAnf'
import { Cpu, Histogram, QuestionFilled } from '@element-plus/icons-vue'

const props = defineProps<{
  data: {
    anf: string;
    bias: number;
    abs_bias: number;
    degree: number;
  } | null
}>()

// 渲染 LaTeX：加上 $$ 包裹使其居中显示
const renderFormula = computed(() => {
  if (!props.data?.anf) return 'f = 0'
  return `f = ${formatAnfToLatex(props.data.anf)}`
})

// 线性度逻辑评估
const linearityTag = computed(() => {
  const absBias = props.data?.abs_bias || 0
  if (absBias >= 0.4) return { type: 'danger', text: '高度线性' }
  if (absBias >= 0.1) return { type: 'warning', text: '部分线性' }
  return { type: 'success', text: '高度非线性' }
})

const customColors = [
  { color: '#67c23a', percentage: 20 },
  { color: '#e6a23c', percentage: 60 },
  { color: '#f56c6c', percentage: 100 }
]
</script>

<style scoped>
.analysis-card {
  border: 1px solid #ebeef5;
  border-radius: 4px;
}
.header-content {
  display: flex;
  align-items: center;
  font-weight: 600;
  color: #303133;
}
.header-icon { margin-right: 8px; color: #409eff; }

.section-title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 1px;
}

.formula-display {
  background-color: #fcfcfc;
  border: 1px solid #f0f0f0;
  border-radius: 4px;
  padding: 20px;
  margin-bottom: 20px;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 80px;
}

.katex-math {
  font-size: 1.25rem;
  color: #2c3e50;
}

.stats-row { margin-bottom: 20px; }

.stat-item {
  text-align: center;
  padding: 10px;
  background: #f9f9f9;
  border-radius: 4px;
}
.stat-label { font-size: 12px; color: #606266; margin-bottom: 4px; }
.stat-value { font-size: 18px; font-weight: bold; color: #303133; font-family: 'Courier New', Courier, monospace; }

.evaluation-section {
  padding-top: 10px;
}
.eval-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  margin-bottom: 8px;
}
.eval-footer {
  margin-top: 8px;
  font-size: 11px;
  color: #c0c4cc;
}
</style>