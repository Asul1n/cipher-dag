import { useMenuStore } from '@/stores/useMenuStore'
import { useProjectStore } from '@/stores/useProjectStore'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { useExportGraph } from '@/composables/useExportGraph'
import { useSnapshotStore } from '@/stores/useSnapshotStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { convertLegacySnapshotToEntry } from '@/utils/roundfuncGraph'
import type { CanonicalRoundFunction } from '@/types/roundfunc'
import type { Graph } from '@antv/x6'
import type { ShallowRef } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'

export function useRadialMenu(graph?: ShallowRef<Graph | undefined>) {
    const menuStore = useMenuStore()
    const snapshotStore = useSnapshotStore()
    const projectStore = useProjectStore()
    const nodeStore = useNodeStore()
    const edgeStore = useEdgeStore()
    const { exportGraph, exportAnfGraph } = useExportGraph()
    const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

    // 1. 事件拦截逻辑：将 VueFlow 的事件数据转发给 Pinia Store
    const menuHandlers = {
        onNodeContextMenu: ({ event, node }: any) => {
            event.preventDefault()
            menuStore.showMenu(event.clientX, event.clientY, 'node', node.id)
        },
        onEdgeContextMenu: ({ event, edge }: any) => {
            event.preventDefault()
            menuStore.showMenu(event.clientX, event.clientY, 'edge', edge.id)
        },
        onPaneContextMenu: (event: MouseEvent) => {
            event.preventDefault()
            // 画布右键通常 targetId 为空或 'canvas'
            menuStore.showMenu(event.clientX, event.clientY, 'canvas', '')
        },
        closeMenu: () => {
            menuStore.hideMenu()
        }
    }

    // 2. 轮盘菜单动作分发
    const handleRadialAction = (action: string) => {
        switch (action) {
            case 'delete':
                // 直接调用 Store 已有的删除逻辑
                menuStore.deleteTarget()
                break
            case 'snapshot':
                console.log('SYSTEM_ACTION: CAPTURING_SNAPSHOT...')
                // 这里可以实现保存逻辑
                handleSaveSnapshot()
                break
            case 'sync-params':
                // 解决你之前提到的同步问题：强制同步全局位宽到当前节点
                if (menuStore.target?.type === 'node') {
                    const newBW = projectStore.setBranchBitwidth
                    nodeStore.updateNodeData(menuStore.target.id, { bitwidth: newBW })
                }
                menuStore.hideMenu()
                break
            case 'export-graph': 
                handleExport(exportGraph, 'STANDARD_GRAPH')
                break
            case 'export-anf': 
                // 注意：ANF 导出需要传入当前 graph 实例以获取最新数据
                handleExport(() => {
                    if (!graph?.value) throw new Error('画布实例尚未初始化')
                    return exportAnfGraph(graph.value)
                }, 'ANF_GRAPH')
                break
            default:
                menuStore.hideMenu()
        }
    }

    // 抽离统一的导出打印逻辑
    const handleExport = (exportFn: () => any, label: string) => {
        try {
            console.log(`SYSTEM_ACTION: GENERATING_${label}_DATA...`)
            const data = exportFn()
            
            console.log(`--- ${label} JSON ---`)
            console.log(JSON.stringify(data, null, 2))
            console.log('---------------------------')
            
            ElMessage.success(`${label} 数据已成功导出至控制台`)
        } catch (error) {
            console.error(`${label}_FAILED:`, error)
            ElMessage.error('导出失败，请检查控制台')
        } finally {
            menuStore.hideMenu()
        }
    }

    /** 1. 保存当前快照（规范格式） */
    const handleSaveSnapshot = async () => {
        try {
            const result = await ElMessageBox.prompt('请输入轮函数/快照名称', 'SAVE_SNAPSHOT', {
                confirmButtonText: '保存',
                cancelButtonText: '取消',
                inputValue: `Round_Func_${new Date().toLocaleTimeString()}`
            }) as { value: string; action: string };

            const name = result.value;
            const canonical = exportCurrentToRoundFunction();
            if (canonical.nodes.length === 0) {
                ElMessage.warning('画布为空，无法保存');
                return;
            }
            snapshotStore.saveSnapshot(name, {
                id: `snap_${Date.now()}`,
                name: name,
                graph: canonical,
                timestamp: new Date().toLocaleString()
            });
            ElMessage.success('快照已存入本地库');
        } catch (e) {
            // 用户点击取消或关闭弹窗
        }
    }
    /** 2. 切换/加载快照（统一渲染器，兼容未迁移的旧快照） */
    const loadSnapshot = (id: string) => {
        const snap = snapshotStore.savedSnapshots[id]
        if (snap) {
            let canonical: CanonicalRoundFunction | null = null
            if (snap.graph?.nodes) {
                canonical = snap.graph
            } else {
                const legacy = convertLegacySnapshotToEntry(snap as any)
                canonical = legacy?.graph ?? null
            }
            if (canonical && canonical.nodes.length > 0) {
                renderRoundFunctionToGraph(canonical)
                ElMessage.success(`已切换至: ${snap.name}`)
            }
        }
    }

    /** 3. 新建画布 (清空) */
    const createNewCanvas = () => {
        ElMessageBox.confirm('确定要清空画布创建新设计吗？未保存的修改将丢失。', 'NEW_FLOW').then(() => {
            nodeStore.clearNodes() // 调用已有的清空逻辑
            edgeStore.edges = []
            ElMessage.success('画布已初始化')
        })
    }


    return {
        ...menuHandlers,
        handleRadialAction,
        menuState: menuStore // 直接暴露整个 Store 供模板使用
    }
}