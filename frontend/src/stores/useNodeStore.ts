import {defineStore} from 'pinia'
import type {WorkflowNode, NodeProps} from '@/types/node-props'

export const useNodeStore = defineStore('nodeStore', {
    state: () => ({
        nodes: [] as WorkflowNode[],
        selectedNodeId: null as string | null,
    }),

    persist: true,

    getters: {
        // 获取当前选中的节点对象
        selectedNode: (state) => state.nodes.find(n => n.id === state.selectedNodeId),
        
        // 获取默认属性的方法 
        getDefaultProps: () => (type: string): NodeProps => {
            const defaults: Record<string, NodeProps> = {
                'xor': { bitwidth: 8 },
                'rotate': { direction: 'left', offset: 1, bitwidth: 8 },
                'constant': { value: '0', bitwidth: 8 },
                'plain-var': { mode: 'input', name: 'X', bitwidth: 8 }
            }
            return defaults[type] || { bitwidth: 8 }
        }
    },

    actions: {
        // 添加节点
        addNode(node: WorkflowNode) {
            this.nodes.push(node)
        },

        // 删除单个节点
        removeNode(id: string) {
            this.nodes = this.nodes.filter(n => n.id !== id)
            if (this.selectedNodeId === id) {
                this.selectedNodeId = null
            }
        },

        // 清空所有节点
        clearNodes() {
            this.nodes = []
            this.selectedNodeId = null
        },

        // 更新节点属性 (核心：用于属性面板)
        updateNodeProps(id: string, newProps: Partial<NodeProps>) {
            const node = this.nodes.find(n => n.id === id)
            if (node) {
                node.data.props = { ...node.data.props, ...newProps }
            }
        },

        setSelected(id: string | null) {
            this.selectedNodeId = id
        }
    }
})