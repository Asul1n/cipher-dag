<template>
  <div class="academic-page-provider">
    <div class="bg-grid"></div>
    
    <div class="academic-container">
      <header class="terminal-header">
        <div class="header-main">
          <div class="status-indicator"></div>
          <h2 class="title">ALGORITHM_INFRASTRUCTURE_CONFIG</h2>
        </div>
        <div class="header-side">
          <span class="version-tag">SYSTEM_V1.2.0</span>
          <span class="mode-tag">{{ local.algorithmName || 'UNNAMED_MODEL' }}</span>
        </div>
      </header>

      <el-form
        ref="formRef"
        :model="local"
        :rules="rules"
        label-position="top"
        class="styled-form"
      >
        <div class="form-layout">
          <div class="form-main-col">
            <section class="form-section">
              <h3 class="section-divider"><span>CORE_IDENTIFICATION</span></h3>
              <el-form-item label="ALGORITHM_NAME" prop="algorithmName">
                <el-input
                  v-model="local.algorithmName"
                  placeholder="e.g. AES, LEA, Speck..."
                  @input="syncToStore"
                />
                <p class="input-hint">算法唯一标识符，将用于后续所有分析报告。</p>
              </el-form-item>
            </section>

            <section class="form-section">
              <h3 class="section-divider"><span>GEOMETRIC_PARAMETERS</span></h3>
              <div class="grid-3-col">
                <el-form-item label="BLOCK_SIZE" prop="blockSize">
                  <el-input-number v-model="local.blockSize" :min="1" controls-position="right" @change="syncToStore" />
                </el-form-item>
                <el-form-item label="BRANCHES" prop="branchNum">
                  <el-input-number v-model="local.branchNum" :min="1" controls-position="right" @change="syncToStore" />
                </el-form-item>
                <el-form-item label="ROUNDS" prop="roundNum">
                  <el-input-number v-model="local.roundNum" :min="0" controls-position="right" @change="syncToStore" />
                </el-form-item>
              </div>
            </section>

            <section class="form-section">
              <h3 class="section-divider"><span>DOCUMENTATION</span></h3>
              <el-form-item label="EXPLANATORY_NOTE">
                <el-input
                  v-model="local.note"
                  type="textarea"
                  :rows="4"
                  placeholder="记录该配置的特殊性或实验目的..."
                  @input="syncToStore"
                />
              </el-form-item>
            </section>
          </div>

          <div class="form-side-col">
            <div class="action-box">
              <h3 class="box-title">CONTROL_PANEL</h3>
              <el-button class="full-btn primary" @click="handleSave" :loading="saving">SAVE_CHANGES</el-button>
              <el-button class="full-btn secondary" @click="onReset">RESET_DEFAULTS</el-button>
              <el-button class="full-btn link" link @click="fillExample">LOAD_TEMPLATE</el-button>
            </div>

            <div class="preview-box">
              <h3 class="box-title">DATA_STREAM_PREVIEW</h3>
              <div class="code-view">
                <pre>{{ prettyParams }}</pre>
              </div>
            </div>
          </div>
        </div>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useBasicParamsForm } from '@/composables/useBasicParamsForm'
import { useNodeStore } from '@/stores/useNodeStore'
import { ElMessage } from 'element-plus'

// 核心：解构所有变量，确保模板可见
const { formRef, local, rules, syncToStore, onReset, fillExample, store } = useBasicParamsForm()
const saving = ref(false)
const nodeStore = useNodeStore()

// 引用 projectStore 里的 config 字段进行实时预览
const prettyParams = computed(() => JSON.stringify(store.config, null, 2))

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true

    syncToStore() // 同步至 Pinia
    
    // 计算新的分支位宽
    const newBitwidth = Math.floor(local.blockSize / local.branchNum)
    
    // 级联更新所有现有节点
    if (!isNaN(newBitwidth) && newBitwidth > 0) {
      nodeStore.updateAllNodesBitwidth(newBitwidth)
      
      // 4. (关键) 如果你使用了 X6，需要通知 X6 实例同步 data
      // 如果你的 useX6Graph.ts 已经监听了 nodeStore 的变化则不需要
      // 否则需要手动遍历 graph.getNodes().forEach(n => n.setData(...))
    }

    ElMessage.success('CONFIGURATION_APPLIED & NODES_UPDATED')
  } catch (error) {
    console.error('Validate error:', error)
  } finally {
    saving.value = false
  }
}
</script>

<style lang="scss" scoped>
@use "@/styles/basic_paramsform.scss" as *;
</style>