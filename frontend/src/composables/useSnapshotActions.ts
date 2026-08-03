// src/composables/useSnapshotActions.ts
import { useSnapshotStore, type GraphSnapshot } from '@/stores/useSnapshotStore'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { ElMessageBox, ElMessage } from 'element-plus'
import type { Graph, Node } from '@antv/x6'
import { type ShallowRef, nextTick } from 'vue'

export function useSnapshotActions(graph: ShallowRef<Graph | undefined>) {
  const snapshotStore = useSnapshotStore()
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()

  /** 1. 拍照保存快照 */
  const handleTakeSnapshot = async () => {
    const instance = graph.value
    if (!instance) return

    try {
      const result = await ElMessageBox.prompt('请输入快照名称', 'SAVE_SNAPSHOT', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputValue: `MAP_${new Date().toLocaleTimeString()}`
      }) as { value: string }
      
      const name = result.value

      if (name) {
        // 过滤掉所有 X6 插件生成的辅助节点（通常没有 type 或 type 不在你的定义内）
        const allNodes = instance.getNodes();
        console.log('[Save Debug] 当前画布节点总数:', allNodes.length);
        
        const businessNodes = allNodes.map(node => {
            const data = node.getData();
            console.log(`[Save Debug] 节点 ${node.id} 的数据:`, data);
            return {
                id: node.id,
                type: data?.type || node.shape.replace('cipher-', ''), // 增加保底：从 shape 解析 type
                position: node.position(),
                data: data,
                size: node.size()
            };
        });

        // 只提取业务连线
        const businessEdges = instance.getEdges().map(edge => ({
          id: edge.id,
          source: edge.getSource(),
          target: edge.getTarget(),
          data: edge.getData(),
          zIndex: edge.getZIndex()
        }));

        snapshotStore.saveSnapshot(result.value, {
          id: `snap_${Date.now()}`,
          name: result.value,
          nodes: businessNodes,
          edges: businessEdges,
          viewport: {
            zoom: instance.zoom(),
            translation: instance.translate()
          },
          timestamp: new Date().toLocaleString()
        })
        ElMessage.success('映射保存成功，已剔除冗余组件')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 2. 加载/恢复快照 (更换画布) */
  /** 2. 加载/恢复快照 */
  const handleRestore = async (name: string) => {
    const instance = graph.value
    const snap = snapshotStore.savedSnapshots[name]
    
    console.log('[Snapshot Debug] 开始执行恢复流程, 映射名称:', name);
    
    if (!instance) {
      console.error('[Snapshot Debug] 错误: X6 Graph instance 尚未初始化');
      return
    }
    if (!snap) {
      console.warn('[Snapshot Debug] 警告: 未在 Store 中找到该映射数据');
      return
    }

    try {
      // A. 预处理
      instance.clearCells()
      nodeStore.clearNodes()
      edgeStore.clearEdges()

      // B. 数据准备
      const x6Nodes = snap.nodes.map(n => ({
        id: n.id,
        shape: `cipher-${n.type}`,
        x: n.position?.x ?? n.x ?? 100,
        y: n.position?.y ?? n.y ?? 100,
        width: n.size?.width || 120,
        height: n.size?.height || 60,
        data: { ...n.data }
      }))

      const x6Edges = snap.edges.map(e => ({
        id: e.id,
        shape: 'edge',
        source: e.source,
        target: e.target,
        zIndex: 1,
        data: { ...e.data }
      }))

      const fullData = [...x6Nodes, ...x6Edges];

      // --- 关键 Log 点 ---
      console.log('[Snapshot Debug] 即将执行 fromJSON, 构造的数据量:', {
        nodes: x6Nodes.length,
        edges: x6Edges.length,
        totalCells: fullData.length
      });
      console.log('[Snapshot Debug] 原始 JSON 数据详情:', fullData);

      // 执行渲染
      instance.fromJSON(fullData);
      
      console.log('[Snapshot Debug] fromJSON 执行完毕，当前画布 Cell 数量:', instance.getCells().length);

      // D. 同步回 Store
      snap.nodes.forEach(n => nodeStore.addNode(n))

      // E. 视口修正
      await nextTick()
      if (snap.viewport && snap.viewport.zoom) {
        console.log('[Snapshot Debug] 正在恢复视口:', snap.viewport);
        instance.zoomTo(snap.viewport.zoom)
        instance.translate(snap.viewport.translation?.tx || 0, snap.viewport.translation?.ty || 0)
      } else {
        console.log('[Snapshot Debug] 未发现视口数据，执行居中');
        instance.centerContent()
      }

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
      
      const newName = result.value
      if (newName && newName !== oldName) {
        snapshotStore.renameSnapshot(oldName, newName)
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
      instance.clearCells() // 清空画布
      nodeStore.$reset()    // 重置 Store
      edgeStore.clearEdges()
      instance.zoomTo(1)    // 重置缩放
      instance.center()     // 回到中心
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
      snapshotStore.deleteSnapshot(name) // 调用 store 的删除方法
      ElMessage.success('映射已删除')
    }).catch(() => {})
  }

  return {
    handleTakeSnapshot,
    handleDeleteSnapshot,
    handleRestore,
    handleRename,
    handleNewCanvas,
    snapshotStore // 暴露 store 以便在组件中遍历列表
  }
}