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
import type { Constraint } from '@/types/constraint'
import ConstraintList from './ConstraintList.vue'
import ConstraintEditor from './ConstraintEditor.vue'
import ConstraintTemplates from './ConstraintTemplates.vue'

const store = useConstraintStore()

const visible = computed({
  get: () => store.isManagerVisible,
  set: (val) => { store.isManagerVisible = val }
})

const showEditor = ref(false)
const editorMode = ref<'create' | 'edit'>('create')
const editingConstraint = ref<Constraint | undefined>()
const showTemplates = ref(false)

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

.toolbar {
  margin-bottom: 20px;
  display: flex;
  gap: 10px;
}
</style>