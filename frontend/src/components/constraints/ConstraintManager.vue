<!-- frontend/src/components/constraints/ConstraintManager.vue -->

<template>
  <el-drawer
    v-model="visible"
    title="约束管理器"
    direction="rtl"
    size="50%"
    :before-close="onClose"
  >
    <template #header>
      <div class="drawer-header">
        <span class="title">约束管理器</span>
        <div class="actions">
          <el-button size="small" @click="onImport">导入</el-button>
          <el-button size="small" @click="onExport">导出</el-button>
          <el-button size="small" @click="showTemplates = true">模板</el-button>
        </div>
      </div>
    </template>

    <div class="constraint-manager">
      <!-- 快速固定卡片 -->
      <div class="quick-fix-card">
        <div class="quick-fix-header">
          <span class="quick-fix-title">⚡ 快速固定输入输出差分</span>
        </div>
        <div class="quick-fix-content">
          <el-form :inline="true" size="small">
            <el-form-item label="输入差分">
              <el-input
                v-model="quickFixInput.inputDiff"
                placeholder="0x80"
                style="width: 150px"
              />
            </el-form-item>
            <el-form-item label="输出差分">
              <el-input
                v-model="quickFixInput.outputDiff"
                placeholder="0x00"
                style="width: 150px"
              />
            </el-form-item>
            <el-form-item label="轮次">
              <el-input-number
                v-model="quickFixInput.round"
                :min="1"
                :max="10"
                style="width: 80px"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="onQuickFix">
                添加
              </el-button>
            </el-form-item>
          </el-form>
        </div>
      </div>

      <div class="toolbar">
        <el-button type="primary" @click="onAddConstraint">
          <el-icon><Plus /></el-icon>
          添加约束
        </el-button>
        <el-button @click="onClearAll" :disabled="store.constraintCount === 0">
          清空全部
        </el-button>
      </div>

      <ConstraintList
        v-if="store.constraintCount > 0"
        @edit="onEditConstraint"
      />

      <el-empty
        v-else
        description="暂无约束"
        :image-size="120"
      />

      <ConstraintEditor
        v-if="showEditor"
        :mode="editorMode"
        :constraint="editingConstraint"
        @save="onSaveConstraint"
        @cancel="onCancelEdit"
      />

      <ConstraintTemplates
        v-if="showTemplates"
        @apply="onApplyTemplate"
        @close="showTemplates = false"
      />
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import type { Constraint } from '@/types/constraint'
import { parseConstraintValue } from '@/utils/constraintParser'
import ConstraintList from './ConstraintList.vue'
import ConstraintEditor from './ConstraintEditor.vue'
import ConstraintTemplates from './ConstraintTemplates.vue'

const store = useConstraintStore()
const analysisStore = useAnalysisStore()

const visible = computed({
  get: () => store.isManagerVisible,
  set: (val) => { store.isManagerVisible = val }
})

const showEditor = ref(false)
const editorMode = ref<'create' | 'edit'>('create')
const editingConstraint = ref<Constraint | undefined>()
const showTemplates = ref(false)

// 快速固定输入输出
const quickFixInput = ref({
  inputDiff: '',
  outputDiff: '',
  round: 1
})

// 快速固定输入输出
function onQuickFix() {
  if (!quickFixInput.value.inputDiff && !quickFixInput.value.outputDiff) {
    ElMessage.warning('请输入至少一个差分值')
    return
  }

  const round = quickFixInput.value.round
  let added = 0

  // 添加输入差分约束
  if (quickFixInput.value.inputDiff) {
    try {
      const bits = parseConstraintValue(quickFixInput.value.inputDiff, 'hex', 32)
      store.addConstraint({
        targetType: 'input',
        targetId: 'input-1',
        targetName: 'Input 1',
        round: round,
        value: quickFixInput.value.inputDiff,
        format: 'hex',
        width: 32,
        bits: bits,
        description: `第 ${round} 轮输入差分`,
        enabled: true
      })
      added++
    } catch (error) {
      ElMessage.error(`输入差分格式错误: ${error}`)
    }
  }

  // 添加输出差分约束
  if (quickFixInput.value.outputDiff) {
    try {
      const bits = parseConstraintValue(quickFixInput.value.outputDiff, 'hex', 32)
      store.addConstraint({
        targetType: 'output',
        targetId: 'output-1',
        targetName: 'Output 1',
        round: round,
        value: quickFixInput.value.outputDiff,
        format: 'hex',
        width: 32,
        bits: bits,
        description: `第 ${round} 轮输出差分`,
        enabled: true
      })
      added++
    } catch (error) {
      ElMessage.error(`输出差分格式错误: ${error}`)
    }
  }

  if (added > 0) {
    ElMessage.success(`已添加 ${added} 条约束`)
    quickFixInput.value = { inputDiff: '', outputDiff: '', round: 1 }
  }
}

// 事件处理
function onClose(done: () => void) {
  store.isManagerVisible = false
  done()
}

function onAddConstraint() {
  editorMode.value = 'create'
  editingConstraint.value = undefined
  showEditor.value = true
}

function onEditConstraint(constraint: Constraint) {
  editorMode.value = 'edit'
  editingConstraint.value = constraint
  showEditor.value = true
}

function onSaveConstraint(constraintData: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'>) {
  if (editorMode.value === 'create') {
    store.addConstraint(constraintData)
    ElMessage.success('约束已添加')
  } else if (editingConstraint.value) {
    store.updateConstraint(editingConstraint.value.id, constraintData)
    ElMessage.success('约束已更新')
  }

  showEditor.value = false
}

function onCancelEdit() {
  showEditor.value = false
}

function onClearAll() {
  ElMessageBox.confirm(
    '确定要清空所有约束吗？此操作不可撤销。',
    '确认清空',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(() => {
    store.clearAllConstraints()
    ElMessage.success('所有约束已清空')
  }).catch(() => {
    // 用户取消
  })
}

function onImport() {
  // 创建文件输入
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.json'

  input.onchange = (e) => {
    const file = (e.target as HTMLInputElement).files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const data = JSON.parse(e.target?.result as string)
        if (Array.isArray(data)) {
          store.importConstraints(data)
          ElMessage.success(`成功导入 ${data.length} 条约束`)
        } else {
          ElMessage.error('无效的约束文件格式')
        }
      } catch (error) {
        ElMessage.error('文件解析失败')
      }
    }
    reader.readAsText(file)
  }

  input.click()
}

function onExport() {
  const constraints = store.exportConstraints()
  const json = JSON.stringify(constraints, null, 2)
  const blob = new Blob([json], { type: 'application/json' })
  const url = URL.createObjectURL(blob)

  const a = document.createElement('a')
  a.href = url
  a.download = `constraints_${new Date().toISOString().slice(0, 10)}.json`
  a.click()

  URL.revokeObjectURL(url)
  ElMessage.success('约束已导出')
}

function onApplyTemplate(templateId: string) {
  store.applyTemplate(templateId)
  showTemplates.value = false
  ElMessage.success('模板已应用')
}
</script>

<style scoped>
.drawer-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.title {
  font-size: 18px;
  font-weight: bold;
}

.actions {
  display: flex;
  gap: 8px;
}

.constraint-manager {
  padding: 20px;
}

.quick-fix-card {
  background: #f0f9ff;
  border: 1px solid #bfdbfe;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 20px;
}

.quick-fix-header {
  margin-bottom: 12px;
}

.quick-fix-title {
  font-size: 14px;
  font-weight: 600;
  color: #1e40af;
}

.quick-fix-content {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.toolbar {
  margin-bottom: 20px;
  display: flex;
  gap: 10px;
}
</style>