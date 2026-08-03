import {defineStore} from 'pinia'
import type { NodeBusinessProps, WorkflowNode } from '@/types/node-props'

export const useNodeStore = defineStore('nodeStore', {
    state: () => ({
        nodes: [] as WorkflowNode[],
        selectedNodeId: null as string | null,
    }),

    persist: true,

    getters: {
        // 获取当前选中的节点对象
        selectedNode: (state) => state.nodes.find(n => n.id === state.selectedNodeId),
        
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

        /**
         * 更新节点业务属性
         * 用于属性面板：修改位宽、变量名等
         */
        updateNodeData(id: string, newData: Partial<NodeBusinessProps>) {
            const node = this.nodes.find(n => n.id === id)
            if (node) {
                // 直接合并到 data，不再有 .props 层级
                node.data = { ...node.data, ...newData }
            }
        },

        updateAllNodesBitwidth(newBitwidth: number) {
            this.nodes.forEach(node => {
            // 只有需要位宽属性的节点才更新
            if (node.data && typeof node.data.bitwidth !== 'undefined') {
                node.data.bitwidth = newBitwidth;
            }
            });
            // 强制触发 X6 视图更新（如果 X6 没自动感应）
            // window.dispatchEvent(new CustomEvent('global-bitwidth-sync', { detail: newBitwidth }));
        },

        setSelected(id: string | null) {
            this.selectedNodeId = id
        }
    }
})