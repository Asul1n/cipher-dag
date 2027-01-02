import { defineStore } from 'pinia'

export interface GraphEdge {
    id: string
    source: string
    target: string
    sourceHandle?: string | null
    targetHandle?: string | null
    [key: string]: unknown
}

export const useEdgeStore = defineStore('edgeStore', {
    state: () => ({
        edges: [] as GraphEdge[],
        selectedEdgeIds: [] as string[],
    }),

    persist: true,

    getters: {
        // 获取选中边对象
        selectedEdges: (state) => {
            return state.edges.filter((e) => state.selectedEdgeIds.includes(e.id))
        },
    },

    actions: {
        // 添加一条边
        addEdge(edge: GraphEdge) {
            this.edges.push(edge)
        },

       // 删除边（可单条，也可批量）
        removeEdges(ids: string[] | string) {
            const idSet = new Set(Array.isArray(ids) ? ids : [ids])
            this.edges = this.edges.filter((e) => !idSet.has(e.id))
        },

        // 删除节点相关边 
        removeNodeEdges(nodeId: string) {
            this.edges = this.edges.filter((e) => e.source !== nodeId && e.target !== nodeId)
        },

        // 清空所有边 
        clearEdges() {
            this.edges = []
        },

        // 根据边变更事件同步
        onEdgesChange(changes: { type: string; id: string; item?: GraphEdge }[]) {
            changes.forEach((change) => {
                switch (change.type) {
                case 'add':
                    if (change.item) this.addEdge(change.item)
                    break
                case 'remove':
                    this.removeEdges(change.id)
                    break
                }
            })
        },

        // // 处理导出逻辑 */
        // onExportClick() {
        //     // 注意：在 Options Store 中使用 composable 需要在 action 内部调用
        //     const { exportGraph } = useExportGraph()
        //     const json = exportGraph()
        //     console.log(json)
        // },
    }

})


