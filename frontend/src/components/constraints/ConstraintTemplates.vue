<!-- frontend/src/components/constraints/ConstraintTemplates.vue -->

<template>
  <el-dialog
    v-model="visible"
    title="约束模板库"
    width="600px"
  >
    <div class="templates">
      <div v-if="store.templates.size > 0" class="template-list">
        <el-card
          v-for="[id, template] in store.templates"
          :key="id"
          class="template-card"
          shadow="hover"
        >
          <div class="template-header">
            <span class="template-name">{{ template.name }}</span>
            <el-tag size="small">{{ template.constraints.length }} 条约束</el-tag>
          </div>

          <div v-if="template.description" class="template-desc">
            {{ template.description }}
          </div>

          <div v-if="template.algorithm" class="template-algorithm">
            <el-tag type="info" size="small">{{ template.algorithm }}</el-tag>
          </div>

          <div class="template-actions">
            <el-button size="small" type="primary" @click="onApply(id)">
              应用
            </el-button>
            <el-button size="small" @click="onExportTemplate(id)">
              导出
            </el-button>
            <el-button size="small" type="danger" @click="onDelete(id)">
              删除
            </el-button>
          </div>
        </el-card>
      </div>

      <el-empty v-else description="暂无模板" />

      <div class="create-template">
        <el-divider />
        <el-button type="primary" @click="onCreateTemplate">
          保存当前约束为新模板
        </el-button>
        <el-button @click="onImportTemplate">
          导入模板文件
        </el-button>
      </div>
    </div>

    <el-dialog
      v-model="showCreateDialog"
      title="创建新模板"
      width="400px"
      append-to-body
    >
      <el-form :model="newTemplate" label-width="80px">
        <el-form-item label="模板名称" required>
          <el-input v-model="newTemplate.name" placeholder="输入模板名称" />
        </el-form-item>

        <el-form-item label="描述">
          <el-input
            v-model="newTemplate.description"
            type="textarea"
            :rows="3"
            placeholder="模板描述（可选）"
          />
        </el-form-item>

        <el-form-item label="关联算法">
          <el-input v-model="newTemplate.algorithm" placeholder="算法名称（可选）" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="onSaveTemplate">保存</el-button>
      </template>
    </el-dialog>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useConstraintStore } from '@/stores/useConstraintStore'

interface Props {
  visible?: boolean
}

interface Emits {
  (e: 'apply', templateId: string): void
  (e: 'close'): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const store = useConstraintStore()

const visible = computed({
  get: () => props.visible ?? false,
  set: () => emit('close')
})

const showCreateDialog = ref(false)
const newTemplate = ref({
  name: '',
  description: '',
  algorithm: ''
})

// 事件处理
function onApply(templateId: string) {
  emit('apply', templateId)
}

function onExportTemplate(templateId: string) {
  const template = store.templates.get(templateId)
  if (!template) return

  const json = JSON.stringify(template, null, 2)
  const blob = new Blob([json], { type: 'application/json' })
  const url = URL.createObjectURL(blob)

  const a = document.createElement('a')
  a.href = url
  a.download = `template_${template.name}_${new Date().toISOString().slice(0, 10)}.json`
  a.click()

  URL.revokeObjectURL(url)
  ElMessage.success('模板已导出')
}

function onDelete(templateId: string) {
  ElMessageBox.confirm(
    '确定要删除此模板吗？',
    '确认删除',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(() => {
    store.deleteTemplate(templateId)
    ElMessage.success('模板已删除')
  }).catch(() => {
    // 用户取消
  })
}

function onCreateTemplate() {
  if (store.constraintCount === 0) {
    ElMessage.warning('当前没有约束，无法创建模板')
    return
  }

  newTemplate.value = {
    name: '',
    description: '',
    algorithm: ''
  }
  showCreateDialog.value = true
}

function onSaveTemplate() {
  if (!newTemplate.value.name) {
    ElMessage.warning('请输入模板名称')
    return
  }

  store.saveAsTemplate(
    newTemplate.value.name,
    newTemplate.value.description || undefined
  )

  showCreateDialog.value = false
  ElMessage.success('模板已创建')
}

function onImportTemplate() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.json'

  input.onchange = (e) => {
    const file = (e.target as HTMLInputElement).files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const template = JSON.parse(e.target?.result as string)
        if (template.name && Array.isArray(template.constraints)) {
          // 生成新 ID
          const id = `imported-${Date.now()}`
          store.templates.set(id, {
            ...template,
            id,
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString()
          })
          ElMessage.success('模板已导入')
        } else {
          ElMessage.error('无效的模板文件格式')
        }
      } catch (error) {
        ElMessage.error('文件解析失败')
      }
    }
    reader.readAsText(file)
  }

  input.click()
}
</script>

<style scoped>
.templates {
  padding: 10px;
}

.template-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.template-card {
  cursor: pointer;
}

.template-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.template-name {
  font-size: 16px;
  font-weight: bold;
}

.template-desc {
  color: #606266;
  margin-bottom: 10px;
}

.template-algorithm {
  margin-bottom: 15px;
}

.template-actions {
  display: flex;
  gap: 8px;
}

.create-template {
  margin-top: 20px;
  text-align: center;
}
</style>