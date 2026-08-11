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
          <el-input v-model="formData.name" />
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

    <div v-else class="snapshot-manager">
      <div class="panel-header">
        <span class="title">Workspace Mappings</span>
      </div>

      <div class="global-actions">
        <div class="action-grid">
          <el-button type="primary" class="industrial-btn" @click="handleTakeSnapshot">
            <el-icon><Camera /></el-icon> Capture
          </el-button>
          <el-button class="industrial-btn" @click="handleNewCanvas">
            <el-icon><Delete /></el-icon> Clear
          </el-button>
        </div>
      </div>

      <div class="list-section">
        <div class="section-label">Stored Records</div>
        
        <div v-if="snapshotStore.getSnapshotList().length > 0">
          <div 
            v-for="item in snapshotStore.getSnapshotList()" 
            :key="item.id" 
            class="snapshot-item"
            @click="handleRestore(item.name)"
          >
            <div class="info">
              <span class="name">{{ item.name }}</span>
              <span class="time">{{ item.timestamp }}</span>
            </div>
            
            <div class="actions">
              <el-button link @click.stop="handleRename(item.name)"><el-icon><Edit /></el-icon></el-button>
              <el-button link type="danger" @click.stop="handleDeleteSnapshot(item.name)"><el-icon><Delete /></el-icon></el-button>
            </div>
          </div>
        </div>

        <div v-else class="empty-tip">
          No records in current workspace.
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, watch, ref, nextTick } from 'vue'
import { useNodeStore } from '@/stores/useNodeStore'
import { useX6Graph } from '@/hooks/useX6Graph'
import { useSnapshotActions } from '@/composables/useSnapshotActions'
import { Camera, Plus, Edit, Delete } from '@element-plus/icons-vue'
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

// 选中的原始节点（来自 Pinia）
const selectedNode = computed(() => nodeStore.selectedNode)

// --- 1. 定义“中间人”局部状态 ---
const formData = ref<any>({})
let isInitializing = false    // 标记位：防止在数据初始化时触发不必要的同步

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
</style>