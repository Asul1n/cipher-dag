<template>
  <el-dialog
    :model-value="visible"
    :title="context.source === 'none' ? '未入库轮函数' : '轮函数详情'"
    width="520px"
    :close-on-click-modal="false"
    append-to-body
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <template v-if="entry">
      <div class="rf-row"><span class="label">名称</span><span class="value">{{ entry.name }}</span></div>
      <div class="rf-row"><span class="label">参数</span><span class="value">{{ entry.branchNum }}路 × {{ entry.bitwidth }}bit</span></div>
      <div class="rf-row"><span class="label">来源</span><span class="value">{{ sourceLabel(entry.source) }}</span></div>
      <div v-if="entry.tags.length" class="rf-row">
        <span class="label">标签</span>
        <div class="tags">
          <el-tag v-for="tag in entry.tags" :key="tag" size="small" effect="plain">{{ tag }}</el-tag>
        </div>
      </div>
      <div class="rf-row"><span class="label">图结构</span><span class="value">{{ structureSummary }}</span></div>
      <div v-if="context.modified" class="modified-note">当前画布与该条目结构不一致</div>
    </template>

    <template v-else>
      <div class="rf-row"><span class="label">名称</span><span class="value">{{ context.name }}</span></div>
      <div class="rf-row"><span class="label">参数</span><span class="value">{{ context.branchNum }}路 × {{ context.bitwidth }}bit</span></div>
      <div class="rf-row"><span class="label">来源</span><span class="value">未入库</span></div>
      <div class="unregistered-note">该结果对应的轮函数尚未存入轮函数库，可一键保存。</div>
    </template>

    <template #footer>
      <el-button size="small" @click="emit('update:visible', false)">关闭</el-button>
      <template v-if="entry">
        <el-button size="small" @click="openEdit">编辑</el-button>
        <el-button type="primary" size="small" @click="handleLoad">加载到画布</el-button>
      </template>
      <el-button v-else type="primary" size="small" @click="openSave">保存到轮函数库</el-button>
    </template>

    <RoundFunctionSaveDialog
      v-model:visible="saveDialogVisible"
      :mode="saveDialogMode"
      :initial="saveDialogInitial"
      @confirm="handleSaveConfirm"
    />
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { RoundFunctionResultContext, RoundFunctionEntry } from '@/types/roundfunc'
import { useRoundFunctionStore } from '@/stores/useRoundFunctionStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { inferBranchNum, inferBitwidth, prepareSaveForm } from '@/utils/roundfuncGraph'
import { useProjectStore } from '@/stores/useProjectStore'
import RoundFunctionSaveDialog from './RoundFunctionSaveDialog.vue'

const props = defineProps<{
  visible: boolean
  context: RoundFunctionResultContext
}>()

const emit = defineEmits<{
  'update:visible': [v: boolean]
}>()

const libraryStore = useRoundFunctionStore()
const projectStore = useProjectStore()
const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

const entry = computed<RoundFunctionEntry | null>(() => {
  if (!props.context.entryId) return null
  return libraryStore.entries.find((e) => e.id === props.context.entryId) ?? null
})

const structureSummary = computed(() => {
  const g = entry.value?.graph
  if (!g) return '-'
  const counts = new Map<string, number>()
  g.nodes.forEach((node) => {
    counts.set(node.type, (counts.get(node.type) ?? 0) + 1)
  })
  const parts = Array.from(counts.entries()).map(([type, count]) => `${type}×${count}`)
  return `${g.nodes.length} 节点 · ${g.edges.length} 边 · ${parts.join(' · ')}`
})

function sourceLabel(source: string): string {
  return { preset: '预设', custom: '自定义', migrated: '迁移', none: '未入库' }[source] ?? source
}

// 编辑/保存复用 RoundFunctionSaveDialog
const saveDialogVisible = ref(false)
const saveDialogMode = ref<'save' | 'edit'>('save')
const saveDialogInitial = ref({ name: '', branchNum: 1, bitwidth: 8, tags: [] as string[] })

function openEdit() {
  if (!entry.value) return
  saveDialogMode.value = 'edit'
  saveDialogInitial.value = {
    name: entry.value.name,
    branchNum: entry.value.branchNum,
    bitwidth: entry.value.bitwidth,
    tags: [...entry.value.tags],
  }
  saveDialogVisible.value = true
}

function openSave() {
  const canonical = exportCurrentToRoundFunction()
  saveDialogMode.value = 'save'
  saveDialogInitial.value = prepareSaveForm(canonical, projectStore.exportConfig.algorithmName || '未命名')
  saveDialogVisible.value = true
}

async function handleSaveConfirm(form: { name: string; branchNum: number; bitwidth: number; tags: string[] }) {
  if (saveDialogMode.value === 'save') {
    const canonical = exportCurrentToRoundFunction()
    const created = await libraryStore.saveNew({
      name: form.name,
      branchNum: form.branchNum,
      bitwidth: form.bitwidth,
      tags: form.tags,
      source: 'custom',
      graph: canonical,
    })
    libraryStore.setActiveEntry(created)
    ElMessage.success('已保存到轮函数库')
  } else if (entry.value) {
    await libraryStore.updateEntry(entry.value.id, {
      name: form.name, branchNum: form.branchNum, bitwidth: form.bitwidth, tags: form.tags,
    })
    ElMessage.success('已更新')
  }
  saveDialogVisible.value = false
}

function handleLoad() {
  if (!entry.value) return
  ElMessageBox.confirm(`加载 "${entry.value.name}" 将替换当前画布，确定？`, '加载轮函数', {
    type: 'warning'
  }).then(() => {
    renderRoundFunctionToGraph(entry.value!.graph)
    libraryStore.setActiveEntry(entry.value)
    projectStore.updateConfig({ algorithmName: entry.value!.name })
    emit('update:visible', false)
    ElMessage.success(`已加载 "${entry.value!.name}"`)
  }).catch(() => {})
}
</script>

<style scoped>
.rf-row { display: flex; gap: 12px; padding: 6px 0; font-size: 13px; }
.rf-row .label { color: #64748b; width: 64px; flex-shrink: 0; }
.rf-row .tags { display: flex; flex-wrap: wrap; gap: 4px; }
.modified-note, .unregistered-note { margin-top: 12px; padding: 8px 10px; border-radius: 4px; font-size: 12px; }
.modified-note { background: #fef3c7; color: #92400e; }
.unregistered-note { background: #f1f5f9; color: #64748b; }
</style>
