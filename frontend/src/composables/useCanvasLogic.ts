// @/composables/useCanvasLogic.ts

import { computed, toRaw, ref } from 'vue'
import { useRouter } from 'vue-router'
import { type NodeChange, type Connection, MarkerType } from '@vue-flow/core'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
// import { useResultStore } from '@/stores/useResultStore'
import { nodeRegistry } from '@/config/nodeRegistry'
// import { runAnalysisService } from '@/services/analysisService'
import { useDnD } from '@/composables/useDnD'
import { ElMessage } from 'element-plus'

export function useCanvasLogic() {
  const router = useRouter()
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()
  const analysisStore = useAnalysisStore()
  
  // --- 局部 UI 状态 (原本在 UIStore) ---
  const showPropPanel = ref(false)
  const isAnalyzing = ref(false)

  // --- 外部 Composable ---
  const { onDragOver, onDrop } = useDnD()

  // --- 选中项代理 (VueFlow 双向绑定所需) ---
  const selectedNodeIds = computed({
    get: () => nodeStore.selectedNodeId ? [nodeStore.selectedNodeId] : [],
    set: (arr) => nodeStore.setSelected(arr[0] ?? null)
  })

  const selectedEdgeIds = computed({
    get: () => edgeStore.selectedEdgeIds,
    set: (arr) => edgeStore.selectedEdgeIds = arr
  })

  // --- 属性面板逻辑 ---
  const selectedNode = computed(() => nodeStore.selectedNode)
  
  const selectedNodeModel = computed({
    get: () => {
      if (!selectedNode.value) return null
      return structuredClone(toRaw(selectedNode.value.data.props))
    },
    set: (val) => {
      if (selectedNode.value && val) {
        nodeStore.updateNodeProps(selectedNode.value.id, val)
      }
    }
  })

  // 根据 nodeRegistry 找到对应的面板组件名称
  const panelComponentName = computed(() => {
    const node = selectedNode.value
    if (!node) return null
    return nodeRegistry.find(r => r.type === node.type)?.vueRender || null
  })

  // --- 核心操作 ---
  const handleDrop = (event: DragEvent) => {
    const container = event.currentTarget as HTMLElement
    const rect = container.getBoundingClientRect()
    const position = {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    }
    onDrop(event, position) // 调用 useDnD.ts 中的逻辑
  }

  const getHandlePos = (idx: string | number, total: string | number = 1) => {
    const i = Number(idx);
    const t = Number(total);
    return `${((i + 1) * 100) / (t + 1)}%`;
  }

  const handlePaneClick = () => {
    // _paneClick()
    nodeStore.selectedNodeId = null;
  }

  const onNodeClick = ({ node }: any) => {
    console.log('节点被点击了:', node.id) // 添加调试日志
    nodeStore.setSelected(node.id)
    showPropPanel.value = true
    console.log('showPropPanel 状态:', showPropPanel.value)
  }

  const onConnect = (params: Connection) => {
    edgeStore.addEdge({
      id: `e-${params.source}-${params.target}`,
      ...params,
      type: 'smoothstep',
      markerEnd: { type: MarkerType.ArrowClosed }
    })
  }

  const onNodesChange = (changes: NodeChange[]) => {
    changes.forEach(c => {
      if (c.type === 'remove' && c.id) {
        nodeStore.removeNode(c.id)
        edgeStore.removeNodeEdges(c.id)
      }
    })
  }

//   // --- 分析逻辑 (整合进来) ---
//   const runAnalysis = async (graphData: any) => {
//     isAnalyzing.value = true
//     try {
//       const result = await runAnalysisService(graphData, 'auto', analysisStore.basicParams, {})
//       const resultStore = useResultStore()
//       resultStore.setActiveResult(result.resultId)
      
//       ElMessage.success('分析成功！')
//       router.push('/results') // 直接路由跳转，不再用 activePanel
//     } catch (e) {
//       ElMessage.error('分析失败')
//     } finally {
//       isAnalyzing.value = false
//     }
//   }

  return {
    // 状态
    nodeStore, edgeStore, showPropPanel, isAnalyzing,
    // 代理 & 计算
    selectedNodeIds, selectedEdgeIds, selectedNode, selectedNodeModel, panelComponentName,
    // 交互方法
    onDragOver, onDrop: (e: DragEvent) => { /* 坐标处理 */ },
    onNodeClick, onConnect, onNodesChange,
    getHandlePos, handleDrop , handlePaneClick,
    // runAnalysis
  }
}