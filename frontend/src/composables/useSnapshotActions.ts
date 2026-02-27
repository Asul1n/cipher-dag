// src/composables/useSnapshotActions.ts
import { useVueFlow } from '@vue-flow/core'
import { useSnapshotStore } from '@/stores/useSnapshotStore'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { ElMessageBox, ElMessage } from 'element-plus'

export function useSnapshotActions() {
  const { toObject, fromObject } = useVueFlow()
  const snapshotStore = useSnapshotStore()
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()

  /** 1. 拍照保存快照 */
  const handleTakeSnapshot = async () => {
    try {
      const result = await ElMessageBox.prompt('请输入快照名称', 'SAVE_SNAPSHOT', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputValue: `SNAP_${new Date().getTime()}`
      }) as { value: string }
      
      const name = result.value
      if (name) {
        const flowObj = toObject()
        // 构造符合 GraphSnapshot 接口的对象
        snapshotStore.saveSnapshot(name, {
          id: `snap_${Date.now()}`,
          name: name,
          nodes: flowObj.nodes,
          edges: flowObj.edges,
          viewport: flowObj.viewport,
          timestamp: new Date().toLocaleString()
        })
        ElMessage.success('SNAPSHOT_SAVED_SUCCESSFULLY')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 2. 加载/恢复快照 (更换画布) */
  const handleRestore = (name: string) => {
    const snap = snapshotStore.savedSnapshots[name]
    if (snap) {
      fromObject(snap)
      ElMessage.success(`LOADED: ${name}`)
    }
  }

  /** 3. 重命名 */
  const handleRename = async (oldName: string) => {
    try {
      const result = await ElMessageBox.prompt('请输入新名称', 'RENAME', {
        inputValue: oldName
      }) as { value: string }
      
      const newName = result.value
      if (newName && newName !== oldName) {
        snapshotStore.renameSnapshot(oldName, newName)
        ElMessage.success('RENAMED_SUCCESSFULLY')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 4. 新建画布 */
  const handleNewCanvas = () => {
    ElMessageBox.confirm('确定要清空画布吗？未快照的工作将丢失。', 'NEW_CANVAS', {
      type: 'warning'
    }).then(() => {
      nodeStore.clearNodes()
      edgeStore.clearEdges() // 确保 edgeStore 也有对应的 action
      ElMessage.info('CANVAS_RESET')
    }).catch(() => {})
  }

  return {
    handleTakeSnapshot,
    handleRestore,
    handleRename,
    handleNewCanvas,
    snapshotStore // 暴露 store 以便在组件中遍历列表
  }
}