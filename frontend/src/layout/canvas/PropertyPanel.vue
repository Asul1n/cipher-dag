<template>
  <div class="property-panel-container">
    <div v-if="selectedNode && formData" class="node-properties">
      <div class="panel-header" style="margin: -16px -16px 20px -16px;">
        <div class="header-left">
          <span class="node-type-tag">{{ selectedNode.type }}</span>
          <span class="node-id">#{{ selectedNode.id.split('-').pop() }}</span>
        </div>
      </div>

      <el-form label-position="top" size="small" class="custom-form">
        <el-form-item label="Element Identity" v-if="formData.props">
          <el-input v-model="nameModel" />
        </el-form-item>

        <el-form-item label="Bus Bitwidth" v-if="formData.props">
          <el-input-number v-model="formData.bitwidth" :min="1" :max="256" class="full-width" />
        </el-form-item>

        <el-form-item label="Hexadecimal Value" v-if="selectedNode.type === 'constant'">
          <el-input v-model="formData.value" placeholder="0x00" />
        </el-form-item>

        <template v-if="selectedNode.type === 'rotate'">
          <el-form-item label="Shift Direction">
            <el-select v-model="formData.direction" class="full-width">
              <el-option label="Left (<<<)" value="left" />
              <el-option label="Right (>>>)" value="right" />
            </el-select>
          </el-form-item>
          <el-form-item label="Offset Bits">
            <el-input-number v-model="formData.offset" :min="0" class="full-width" />
          </el-form-item>
        </template>

        <el-form-item label="I/O Configuration" v-if="selectedNode.type === 'plain-var' && formData.props">
          <el-radio-group v-model="formData.mode" class="full-width">
            <el-radio-button value="input">INPUT (SOURCE)</el-radio-button>
            <el-radio-button value="output">OUTPUT (SINK)</el-radio-button>
          </el-radio-group>
          <div style="font-size: 10px; color: #f85149; margin-top: 4px; text-transform: uppercase;">
            * Warning: Changing mode will detach existing connections.
          </div>
        </el-form-item>

        <!-- S-box 节点属性编辑器 -->
        <template v-if="selectedNode.type === 'sbox'">
          <SBoxPropertyEditor
            :node-data="formData"
            @update="handleSBoxUpdate"
          />
        </template>
      </el-form>
    </div>

    <div v-else class="library-manager">
      <div class="panel-header">
        <span class="title">轮函数库</span>
      </div>

      <RoundScheduleEditor />

      <div class="global-actions">
        <div class="action-grid">
          <el-button type="primary" class="industrial-btn" @click="handleSaveToLibrary">
            <el-icon><Upload /></el-icon> 保存当前画布
          </el-button>
          <el-button class="industrial-btn" @click="handleNewCanvasAndReset">
            <el-icon><Delete /></el-icon> Clear
          </el-button>
        </div>
      </div>

      <el-input
        v-model="libraryStore.searchQuery"
        placeholder="搜索名称/标签"
        clearable
        size="small"
        class="library-search"
      />

      <div class="tag-filter-row">
        <el-tag
          v-for="tag in libraryStore.allTags"
          :key="tag"
          size="small"
          :effect="libraryStore.activeTag === tag ? 'dark' : 'plain'"
          class="tag-filter"
          @click="toggleTagFilter(tag)"
        >{{ tag }}</el-tag>
      </div>

      <div class="list-section">
        <div class="section-label">Stored Entries</div>
        <div v-if="libraryStore.filteredEntries.length > 0" class="library-list">
          <div v-for="entry in libraryStore.filteredEntries" :key="entry.id" class="library-card">
            <div class="card-top">
              <span class="card-name">{{ entry.name }}</span>
              <span class="source-badge" :class="entry.source">{{ sourceLabel(entry.source) }}</span>
            </div>
            <div class="card-meta">{{ entry.branchNum }}路 × {{ entry.bitwidth }}bit</div>
            <div class="card-tags">
              <el-tag v-for="tag in entry.tags" :key="tag" size="small" effect="plain">{{ tag }}</el-tag>
            </div>
            <div class="card-actions">
              <el-button size="small" type="primary" @click="handleLoadEntry(entry)">加载</el-button>
              <el-button size="small" @click="openEditDialog(entry)">编辑</el-button>
              <el-button size="small" type="danger" @click="handleDeleteEntry(entry)">删除</el-button>
            </div>
          </div>
        </div>
        <div v-else class="empty-tip">库为空，或没有匹配的条目。</div>
      </div>

      <RoundFunctionSaveDialog
        v-model:visible="dialogVisible"
        :mode="dialogMode"
        :initial="dialogInitial"
        @confirm="handleDialogConfirm"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, watch, ref, nextTick, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useNodeStore } from '@/stores/useNodeStore'
import { useX6Graph } from '@/hooks/useX6Graph'
import { useSnapshotActions } from '@/composables/useSnapshotActions'
import { useRoundFunctionStore } from '@/stores/useRoundFunctionStore'
import { useProjectStore } from '@/stores/useProjectStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { runSnapshotMigration, prepareSaveForm } from '@/utils/roundfuncGraph'
import RoundFunctionSaveDialog from '@/components/roundfunc/RoundFunctionSaveDialog.vue'
import RoundScheduleEditor from '@/components/analysis/RoundScheduleEditor.vue'
import { Camera, Plus, Edit, Delete, Upload } from '@element-plus/icons-vue'
import SBoxPropertyEditor from '@/components/sbox/SBoxPropertyEditor.vue'
import type { SBoxConfig } from '@/types/sbox'

const nodeStore = useNodeStore()

const { graph } = useX6Graph()

const {
  handleTakeSnapshot,
  handleDeleteSnapshot,
  handleRestore,
  handleRename,
  handleNewCanvas,
  snapshotStore
} = useSnapshotActions(graph)

const libraryStore = useRoundFunctionStore()
const projectStore = useProjectStore()
const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

// 保存/编辑弹窗状态
const dialogVisible = ref(false)
const dialogMode = ref<'save' | 'edit'>('save')
const dialogInitial = ref<{ name: string; branchNum: number; bitwidth: number; tags: string[] }>({ name: '', branchNum: 1, bitwidth: 8, tags: [] })
const editingEntryId = ref<string | null>(null)
const pendingSaveGraph = ref<any>(null)

onMounted(() => {
  libraryStore.fetchAll()
  runSnapshotMigration((entries) => libraryStore.migrate(entries))
    .then((count) => {
      if (count > 0) {
        ElMessage.success(`已迁移 ${count} 条旧快照`)
        libraryStore.fetchAll()
      }
    })
    .catch((e) => console.warn('旧快照迁移失败', e))
})

/** 保存当前画布到库 */
async function handleSaveToLibrary() {
  const canonical = exportCurrentToRoundFunction()
  if (canonical.nodes.length === 0) {
    ElMessage.warning('画布为空，无法保存')
    return
  }
  dialogMode.value = 'save'
  editingEntryId.value = null
  dialogInitial.value = prepareSaveForm(canonical, `轮函数_${new Date().toLocaleTimeString()}`)
  dialogVisible.value = true
  // 记住画布，确认时再导出一次以拿到最新图
  pendingSaveGraph.value = canonical
}

async function handleDialogConfirm(form: { name: string; branchNum: number; bitwidth: number; tags: string[] }) {
  if (dialogMode.value === 'save') {
    const created = await libraryStore.saveNew({
      name: form.name,
      branchNum: form.branchNum,
      bitwidth: form.bitwidth,
      tags: form.tags,
      source: 'custom',
      graph: pendingSaveGraph.value,
    })
    libraryStore.setActiveEntry(created)
    ElMessage.success('已保存到轮函数库')
  } else if (editingEntryId.value) {
    await libraryStore.updateEntry(editingEntryId.value, {
      name: form.name, branchNum: form.branchNum, bitwidth: form.bitwidth, tags: form.tags,
    })
    ElMessage.success('已更新')
  }
  dialogVisible.value = false
}

/** 清空画布并清除 activeEntry */
async function handleNewCanvasAndReset() {
  await handleNewCanvas()          // 现有确认清空逻辑
  libraryStore.setActiveEntry(null)
}

function toggleTagFilter(tag: string) {
  libraryStore.activeTag = libraryStore.activeTag === tag ? '' : tag
}

function sourceLabel(source: string): string {
  return { preset: '预设', custom: '自定义', migrated: '迁移' }[source] ?? source
}

function handleLoadEntry(entry: any) {
  ElMessageBox.confirm(`加载 "${entry.name}" 将替换当前画布，确定？`, '加载轮函数', {
    type: 'warning'
  }).then(() => {
    renderRoundFunctionToGraph(entry.graph)
    libraryStore.setActiveEntry(entry)
    // 同步声明的算法名，让结果/历史里的"算法"列显示正确的轮函数名
    projectStore.updateConfig({ algorithmName: entry.name })
    ElMessage.success(`已加载 "${entry.name}"`)
  }).catch(() => {})
}

function openEditDialog(entry: any) {
  dialogMode.value = 'edit'
  editingEntryId.value = entry.id
  dialogInitial.value = {
    name: entry.name, branchNum: entry.branchNum, bitwidth: entry.bitwidth, tags: [...entry.tags],
  }
  dialogVisible.value = true
}

function handleDeleteEntry(entry: any) {
  ElMessageBox.confirm(`确定要删除 "${entry.name}" 吗？此操作不可恢复。`, '删除确认', {
    type: 'warning'
  }).then(async () => {
    await libraryStore.removeEntry(entry.id)
    ElMessage.success('已删除')
  }).catch(() => {})
}

// 选中的原始节点（来自 Pinia）
const selectedNode = computed(() => nodeStore.selectedNode)

// --- 1. 定义“中间人”局部状态 ---
const formData = ref<any>({})
let isInitializing = false    // 标记位：防止在数据初始化时触发不必要的同步

/**
 * 组件名称模型：保证组件不重名。
 * 输入重名时拦截并提示，不写入 formData，保持原名称。
 */
const nameModel = computed({
  get: () => formData.value?.name ?? '',
  set: (val: string) => {
    if (!formData.value) return
    const current = formData.value.name ?? ''
    const trimmed = val.trim()
    if (trimmed === current) return
    if (nodeStore.isNameTaken(trimmed, selectedNode.value?.id)) {
      ElMessage.warning(`名称 "${trimmed}" 已被其他组件占用，请更换`)
      return
    }
    formData.value.name = trimmed
  }
})

/**
 * 动态更新端口逻辑
 */
const updatePlainVarPorts = (node: any, mode: 'input' | 'output') => {
  // 工业软件严谨性：切换模式时，先断开不合法的连线，再移除端口
  if (mode === 'input') {
    // INPUT 模式：作为源头，只需要输出端口 (out)
    if (!node.hasPort('out')) {
      node.addPort({ id: 'out', group: 'out' })
    }
    if (node.hasPort('in')) {
      // 移除输入端口前，X6 会自动移除连接在该端口上的线
      node.removePort('in')
    }
  } else {
    // OUTPUT 模式：作为终点，只需要输入端口 (in)
    if (!node.hasPort('in')) {
      node.addPort({ id: 'in', group: 'in' })
    }
    if (node.hasPort('out')) {
      node.removePort('out')
    }
  }
}

// --- 2. 监听选中节点切换 ---
// --- 2. 监听选中节点切换 ---
watch(
  () => selectedNode.value?.id,
  (newId) => {
    if (selectedNode.value) {
      isInitializing = true
      
      // 深度拷贝数据
      const rawData = JSON.parse(JSON.stringify(selectedNode.value.data))
      
      // 【关键修复】：如果原始数据里没有 props，手动补齐它
      // 这样模板里的 v-model="formData.props.name" 就不会报错了
      if (!rawData.props) {
        rawData.props = {
          name: rawData.name || '',      // 兼容旧的平铺格式
          mode: rawData.mode || 'input',
          bitwidth: rawData.bitwidth || 8
        }
      }
      
      formData.value = rawData
      
      nextTick(() => { isInitializing = false })
    }
  },
  { immediate: true }
)

// --- 3. 监听局部 formData 变化，同步到 X6 和 Store ---
watch(
  formData,
  (newVal) => {
    if (isInitializing || !selectedNode.value || !graph.value) return

    const x6Node = graph.value.getCellById(selectedNode.value.id)
    if (x6Node) {
      // A. 同步给 X6 节点（触发 Node 组件的 UI 更新）
      // 这里不使用 silent，让 change:data 能够正常触发 node 内部的监听
      x6Node.setData({ ...newVal })

      // 如果你的 X6 节点显示文本绑定的是 label 属性
      const newName = newVal.props?.name || newVal.name
      if (newName) {
        x6Node.attr('label/text', newName)
      }

      // B. 同步给 Pinia Store (持久化)
      nodeStore.updateNodeData(selectedNode.value.id, { ...newVal })
      
      // C. 手动触发连线校验（变红/变黑）
      const edges = graph.value.getConnectedEdges(x6Node)
      edges.forEach(edge => {
        graph.value?.trigger('edge:check-bitwidth', { edge })
      })

      // 特殊逻辑：针对 plain-var 的端口切换
      if (selectedNode.value.type === 'plain-var') {
        updatePlainVarPorts(x6Node, newVal.mode)
      }
    }
  },
  { deep: true }
)

/**
 * 处理 S-box 配置更新
 *
 * @param config - S-box 配置对象
 */
function handleSBoxUpdate(config: SBoxConfig) {
  if (!selectedNode.value || !graph.value) return

  const x6Node = graph.value.getCellById(selectedNode.value.id)
  if (x6Node) {
    // 同步配置到 X6 节点
    x6Node.setData({
      ...x6Node.getData(),
      ...config
    })

    // 同步到本地 formData
    formData.value = {
      ...formData.value,
      ...config
    }

    // 同步到 Pinia Store
    nodeStore.updateNodeData(selectedNode.value.id, {
      ...config
    })
  }
}

</script>

<style lang="scss"scoped>
@use "@/styles/property_panel.scss" as *;

/* 轮函数库管理器（沿袭 snapshot-manager 的工业风：白色卡片 / 灰边 / 等宽字体） */
.library-manager {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;

  .global-actions {
    padding: 16px;
    background: #ffffff;
    border-bottom: 1px solid #e5e7eb;

    .action-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
  }

  .library-search {
    margin: 12px 16px 6px;
    width: auto;

    :deep(.el-input__wrapper) {
      border-radius: 0;
      background-color: #ffffff;
      font-family: 'JetBrains Mono';
    }
  }

  .tag-filter-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding: 0 16px 10px;

    .tag-filter {
      cursor: pointer;
    }
  }

  .list-section {
    flex: 1;
    overflow-y: auto;
    padding: 16px;
    background: #f3f4f6;

    .section-label {
      font-size: 10px;
      color: #6b7280;
      font-weight: 700;
      margin-bottom: 12px;
      display: flex;
      align-items: center;
      gap: 8px;
      text-transform: uppercase;

      &::after {
        content: "";
        flex: 1;
        height: 1px;
        background: #e5e7eb;
      }
    }
  }

  .library-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .library-card {
    background: #ffffff;
    border: 1px solid #e5e7eb;
    border-left: 4px solid #9ca3af;
    padding: 12px;

    .card-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;

      .card-name {
        font-size: 13px;
        font-weight: 700;
        color: #111827;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }

    .source-badge {
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.5px;
      padding: 1px 6px;
      flex-shrink: 0;
      text-transform: uppercase;

      &.preset { background: #2563eb; color: #ffffff; }
      &.custom { background: #059669; color: #ffffff; }
      &.migrated { background: #f59e0b; color: #ffffff; }
    }

    .card-meta {
      font-size: 11px;
      color: #6b7280;
      margin-top: 6px;
      font-family: 'JetBrains Mono', monospace;
    }

    .card-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-top: 8px;
    }

    .card-actions {
      display: flex;
      gap: 8px;
      margin-top: 10px;
      border-top: 1px solid #f3f4f6;
      padding-top: 8px;
    }
  }

  .empty-tip {
    padding: 40px 20px;
    color: #9ca3af;
    text-align: center;
    font-size: 12px;
  }
}
</style>