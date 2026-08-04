<!-- frontend/src/components/constraints/ConstraintList.vue -->

<template>
  <div class="constraint-list">
    <div class="header">
      <span class="title">约束列表</span>
      <span class="count">共 {{ total }} 条, {{ enabled }} 条启用</span>
    </div>

    <el-table :data="constraints" style="width: 100%" @selection-change="onSelectionChange">
      <el-table-column type="selection" width="55" />

      <el-table-column label="启用" width="70">
        <template #default="{ row }">
          <el-switch
            :model-value="row.enabled"
            @change="onToggleEnabled(row.id)"
          />
        </template>
      </el-table-column>

      <el-table-column prop="targetType" label="目标类型" width="100">
        <template #default="{ row }">
          <el-tag :type="getTargetTypeTag(row.targetType)">
            {{ getTargetTypeLabel(row.targetType) }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column prop="targetName" label="目标节点" width="150">
        <template #default="{ row }">
          <span>{{ row.targetName || row.targetId }}</span>
        </template>
      </el-table-column>

      <el-table-column prop="round" label="轮次" width="70">
        <template #default="{ row }">
          <span>R{{ row.round }}</span>
        </template>
      </el-table-column>

      <el-table-column prop="value" label="约束值" width="150">
        <template #default="{ row }">
          <div class="value-cell">
            <span class="value">{{ row.value }}</span>
            <el-tag size="small" :type="getFormatTag(row.format)">
              {{ getFormatLabel(row.format) }}
            </el-tag>
          </div>
        </template>
      </el-table-column>

      <el-table-column prop="description" label="描述">
        <template #default="{ row }">
          <span class="description">{{ row.description || '-' }}</span>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="onEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="onDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="selectedCount > 0" class="batch-actions">
      <el-button type="danger" @click="onBatchDelete">
        批量删除 ({{ selectedCount }})
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import type { Constraint } from '@/types/constraint'
import { useConstraintStore } from '@/stores/useConstraintStore'

interface Emits {
  (e: 'edit', constraint: Constraint): void
}

const emit = defineEmits<Emits>()
const store = useConstraintStore()

const selectedConstraints = ref<Constraint[]>([])

// 计算属性
const constraints = computed(() => {
  return Array.from(store.constraints.values())
})

const total = computed(() => store.constraintCount)
const enabled = computed(() => store.enabledCount)
const selectedCount = computed(() => selectedConstraints.value.length)

// 方法
function getTargetTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    input: '输入',
    output: '输出',
    intermediate: '中间'
  }
  return labels[type] || type
}

function getTargetTypeTag(type: string): string {
  const tags: Record<string, string> = {
    input: 'success',
    output: 'warning',
    intermediate: 'info'
  }
  return tags[type] || ''
}

function getFormatLabel(format: string): string {
  const labels: Record<string, string> = {
    hex: 'HEX',
    bin: 'BIN',
    dec: 'DEC'
  }
  return labels[format] || format
}

function getFormatTag(format: string): string {
  const tags: Record<string, string> = {
    hex: 'primary',
    bin: 'success',
    dec: 'info'
  }
  return tags[format] || ''
}

// 事件处理
function onSelectionChange(selection: Constraint[]) {
  selectedConstraints.value = selection
}

function onToggleEnabled(id: string) {
  store.toggleConstraint(id)
}

function onEdit(constraint: Constraint) {
  emit('edit', constraint)
}

function onDelete(id: string) {
  ElMessageBox.confirm(
    '确定要删除此约束吗？',
    '确认删除',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(() => {
    store.deleteConstraint(id)
    ElMessage.success('约束已删除')
  }).catch(() => {
    // 用户取消
  })
}

function onBatchDelete() {
  ElMessageBox.confirm(
    `确定要删除选中的 ${selectedCount.value} 条约束吗？`,
    '确认批量删除',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }
  ).then(() => {
    selectedConstraints.value.forEach(c => {
      store.deleteConstraint(c.id)
    })
    selectedConstraints.value = []
    ElMessage.success('批量删除成功')
  }).catch(() => {
    // 用户取消
  })
}
</script>

<style scoped>
.constraint-list {
  padding: 20px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
}

.title {
  font-size: 16px;
  font-weight: bold;
}

.count {
  color: #909399;
  font-size: 14px;
}

.value-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.value {
  font-family: monospace;
  font-size: 14px;
}

.description {
  color: #606266;
}

.batch-actions {
  margin-top: 15px;
  padding: 10px;
  background: #f5f7fa;
  border-radius: 4px;
}
</style>