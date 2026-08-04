<template>
  <div class="analysis-sub-page">
    <div class="content-layout">
      <section class="config-col">
        <h3 class="section-title">SCENARIO_CONFIG</h3>
        <el-form label-position="top" class="academic-form">
          <el-form-item label="ANALYSIS_TYPE">
            <el-select v-model="store.fixedParams.analysisType" class="full-width">
              <el-option label="DIFFERENTIAL_ANALYSIS" value="diff" />
              <el-option label="LINEAR_ANALYSIS" value="linear" />
            </el-select>
          </el-form-item>

          <div class="grid-pair">
            <el-form-item label="INPUT_DIFF (HEX)">
              <el-input v-model="store.fixedParams.inputDiff" placeholder="0x0001" />
            </el-form-item>
            <el-form-item label="OUTPUT_DIFF (HEX)">
              <el-input v-model="store.fixedParams.outputDiff" placeholder="0x1000" />
            </el-form-item>
          </div>

          <div class="action-footer">
            <el-button class="run-btn" @click="store.submitTask('fixed')">
              EXECUTE_SEARCH_TASK
            </el-button>
            <el-button class="constraint-btn" @click="onConstraintConfig">
              <el-icon><Setting /></el-icon>
              高级约束配置
            </el-button>
          </div>
        </el-form>
      </section>

      <section class="doc-col">
        <h3 class="section-title">METHODOLOGY</h3>
        <div class="doc-content">
          <p>固定场景挖掘用于验证特定输入输出路径的传播概率。</p>
          <div class="formula-box">
            $$ Pr[\Delta IN \to \Delta OUT] = \sum_{path} \prod p_i $$
          </div>
          <ul class="doc-notes">
            <li>支持 16/32/64/128 位分组算法。</li>
            <li>计算引擎会自动识别活跃 S 盒。</li>
          </ul>
        </div>
      </section>

      <section class="preview-col">
        <h3 class="section-title">LIVE_PARAMS</h3>
        <div class="terminal-box">
          <pre>{{ JSON.stringify(store.fixedParams, null, 2) }}</pre>
        </div>
      </section>
    </div>

    <!-- 约束管理面板 -->
    <ConstraintManager />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Setting } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const activePathTab = ref('search')

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}
</script>


<style lang="scss" scoped>
.analysis-sub-page { padding: 40px; }

.content-layout {
  display: grid;
  grid-template-columns: 1fr 300px 280px;
  gap: 40px;
}

.section-title {
  font-size: 13px; font-weight: 800; margin-bottom: 25px;
  border-bottom: 1px solid #e2e8f0; padding-bottom: 10px;
  display: flex; align-items: center;
  &::before { content: "::"; color: #2563eb; margin-right: 8px; }
}

.grid-pair { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }

.doc-col {
  background: #f8fafc; padding: 20px; border: 1px dashed #cbd5e1;
  .doc-content { font-size: 12px; color: #475569; line-height: 1.6; }
  .formula-box { background: #fff; padding: 15px; margin: 15px 0; border: 1px solid #e2e8f0; text-align: center; }
  .doc-notes { padding-left: 15px; margin-top: 15px; li { margin-bottom: 8px; } }
}

.terminal-box {
  background: #0f172a; padding: 15px; border-radius: 4px;
  pre { margin: 0; color: #38bdf8; font-size: 11px; font-family: 'JetBrains Mono'; }
}

.run-btn {
  flex: 1;
  height: 45px;
  background: #1a1a1a;
  color: #fff;
  border: none;
  font-weight: 800;
  border-radius: 0;
  &:hover { background: #2563eb; }
}

.constraint-btn {
  height: 45px;
  background: #fff;
  color: #1a1a1a;
  border: 1px solid #e2e8f0;
  font-weight: 600;
  border-radius: 0;
  margin-left: 10px;
  padding: 0 20px;
  display: flex;
  align-items: center;
  gap: 6px;

  &:hover {
    background: #f8fafc;
    border-color: #2563eb;
    color: #2563eb;
  }
}

.action-footer {
  display: flex;
  gap: 0;
}
</style>