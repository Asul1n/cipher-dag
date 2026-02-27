// stores/useMenuStore.ts
import { defineStore } from 'pinia'
import { useNodeStore } from './useNodeStore'
import { useEdgeStore } from './useEdgeStore'

interface MenuTarget {
    type: 'node' | 'edge' | 'canvas'
    id: string
}

interface MenuPosition {
    x: number
    y: number
}

export const useMenuStore = defineStore('menuStore', {
    state: () => ({
        visible: false,                         // 菜单右键现实
        position: {x:0, y:0} as MenuPosition,   // 菜单位置
        target: null as MenuTarget | null,      // 菜单目标：节点、边或画布
    }),

    getters: {
        // 获取当前目标详细信息（用于调试或属性面板显示）
        targetInfo: (state) => {
            if (!state.target) return null

            const nodeStore = useNodeStore()
            const edgeStore = useEdgeStore()
            const { type, id } = state.target

            if (type === 'node') {
                const node = nodeStore.nodes.find((n) => n.id === id)
                return { type, id, label: node?.data?.label }
            } else if (type === 'edge') {
                const edge = edgeStore.edges.find((e) => e.id === id)
                return { type, id, source: edge?.source, target: edge?.target }
            }
            return { type, id }
        },
    },

    actions: {
        /** 显示右键菜单 */
        showMenu(x: number, y: number, type: MenuTarget['type'], id: string) {
            this.visible = true
            this.position.x = x
            this.position.y = y
            this.target = { type, id }

            // 确保菜单位置在可视区域内
            this.adjustMenuPosition()
        },

        /** 隐藏右键菜单 */
        hideMenu() {
            this.visible = false
            this.target = null
        },

        /** 调整菜单位置，防止溢出屏幕 */
        adjustMenuPosition() {
            const menuWidth = 120
            const menuHeight = 40
            const viewportWidth = window.innerWidth
            const viewportHeight = window.innerHeight

            if (this.position.x + menuWidth > viewportWidth) {
                this.position.x = viewportWidth - menuWidth - 10
            }
            if (this.position.y + menuHeight > viewportHeight) {
                this.position.y = viewportHeight - menuHeight - 10
            }
        },

        /** 删除选中的目标节点或边 */
        deleteTarget() {
            if (!this.target) return

            const nodeStore = useNodeStore()
            const edgeStore = useEdgeStore()
            const { type, id } = this.target

            if (type === 'node') {
                // 先删除关联的边，再删除节点
                edgeStore.removeNodeEdges(id)
                nodeStore.removeNode(id)
            } else if (type === 'edge') {
                edgeStore.removeEdges(id)
            }

            this.hideMenu()
        },

        /** 清空画布逻辑 */
        newCanvas() {
            console.log('newCanvas 函数被调用')

            if (confirm('确定要清空当前画布并创建新图吗？该操作不可撤销！')) {
                console.log('确认清空画布')
                const nodeStore = useNodeStore()
                const edgeStore = useEdgeStore()

                // 推荐使用 store 定义的清空方法，保持数据一致性
                if (typeof nodeStore.clearNodes === 'function') {
                nodeStore.clearNodes()
                } else {
                nodeStore.nodes = []
                }

                if (typeof edgeStore.clearEdges === 'function') {
                edgeStore.clearEdges()
                } else {
                edgeStore.edges = []
                }

                alert('画布已清空！您可以开始搭建新的分析路径。')
            }
            this.hideMenu()
        },
    }
})