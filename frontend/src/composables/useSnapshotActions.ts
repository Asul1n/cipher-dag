// src/composables/useSnapshotActions.ts
import { useSnapshotStore } from '@/stores/useSnapshotStore'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { ElMessageBox, ElMessage } from 'element-plus'
import type { Graph } from '@antv/x6'
import { type ShallowRef } from 'vue'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { convertLegacySnapshotToEntry } from '@/utils/roundfuncGraph'
import type { CanonicalRoundFunction } from '@/types/roundfunc'

export function useSnapshotActions(graph: ShallowRef<Graph | undefined>) {
  const snapshotStore = useSnapshotStore()
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()
  const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

  /** 1. 拍照保存快照（规范格式） */
  const handleTakeSnapshot = async () => {
    if (!graph.value) return

    try {
      const result = await ElMessageBox.prompt('请输入快照名称', 'SAVE_SNAPSHOT', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputValue: `MAP_${new Date().toLocaleTimeString()}`
      }) as { value: string }

      if (result.value) {
        const canonical = exportCurrentToRoundFunction()
        if (canonical.nodes.length === 0) {
          ElMessage.warning('画布为空，无法保存')
          return
        }
        snapshotStore.saveSnapshot(result.value, {
          id: `snap_${Date.now()}`,
          name: result.value,
          graph: canonical,
          timestamp: new Date().toLocaleString()
        })
        ElMessage.success('映射保存成功')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 2. 加载/恢复快照（统一渲染器；兼容未迁移的旧原始 cell 快照） */
  const handleRestore = async (name: string) => {
    const snap = snapshotStore.savedSnapshots[name]
    if (!graph.value || !snap) return

    try {
      let canonical: CanonicalRoundFunction | null = null
      if (snap.graph && snap.graph.nodes) {
        canonical = snap.graph as CanonicalRoundFunction
      } else {
        // 迁移前遗留的旧结构（nodes/edges/viewport）：尽力转换为规范格式
        const legacy = convertLegacySnapshotToEntry(snap as any)
        canonical = legacy?.graph ?? null
      }

      if (!canonical || canonical.nodes.length === 0) {
        ElMessage.warning('该快照无可用节点数据')
        return
      }

      renderRoundFunctionToGraph(canonical)
      ElMessage.success(`映射 "${name}" 已加载`)
    } catch (err) {
      console.error('[Snapshot Debug] 恢复过程抛出异常:', err)
      ElMessage.error('渲染过程出错')
    }
  }

  /** 3. 重命名 */
  const handleRename = async (oldName: string) => {
    try {
      const result = await ElMessageBox.prompt('请输入新名称', 'RENAME', {
        inputValue: oldName
      }) as { value: string }

      if (result.value && result.value !== oldName) {
        snapshotStore.renameSnapshot(oldName, result.value)
        ElMessage.success('RENAMED_SUCCESSFULLY')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 4. 新建画布 */
  const handleNewCanvas = () => {
    const instance = graph.value
    if (!instance) return

    ElMessageBox.confirm('确定要创建新画布吗？当前未保存的映射将丢失。', '新建画布', {
      type: 'warning'
    }).then(() => {
      instance.clearCells()
      nodeStore.$reset()
      edgeStore.clearEdges()
      instance.zoomTo(1)
      instance.center()
      ElMessage.info('画布已重置')
    }).catch(() => {})
  }

  /** 删除映射 */
  const handleDeleteSnapshot = (name: string) => {
    ElMessageBox.confirm(`确定要删除映射 "${name}" 吗？此操作不可恢复。`, '删除确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }).then(() => {
      snapshotStore.deleteSnapshot(name)
      ElMessage.success('映射已删除')
    }).catch(() => {})
  }

  return {
    handleTakeSnapshot,
    handleDeleteSnapshot,
    handleRestore,
    handleRename,
    handleNewCanvas,
    snapshotStore
  }
}
