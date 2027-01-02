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
        },

        /**
         * 判断名称是否已被其他节点占用
         * @param name 待检查的名称
         * @param excludeId 排除的节点 id（当前正在改名的节点）
         */
        isNameTaken(name: string, excludeId?: string | null): boolean {
            return this.nodes.some(
                n => n.id !== excludeId && n.data?.name === name
            )
        },

        /**
         * 生成不重复的名称（保证组件不重名）
         * - 末尾是数字时递增：X1 -> X2，sbox_1 -> sbox_2
         * - 否则追加 _2：foo -> foo_2
         * @param desiredName 期望名称
         * @param excludeId 排除的节点 id（可选）
         */
        ensureUniqueName(desiredName: string, excludeId?: string | null): string {
            if (!this.isNameTaken(desiredName, excludeId)) return desiredName

            // 尝试递增末尾数字：X1 -> X2, sbox_1 -> sbox_2
            const m = desiredName.match(/^(.*?)(\d+)$/)
            if (m && m[2] !== undefined) {
                const base = m[1] ?? ''
                const num = parseInt(m[2], 10)
                let i = num + 1
                while (this.isNameTaken(`${base}${i}`, excludeId)) i++
                return `${base}${i}`
            }

            // 否则追加 _2：foo -> foo_2
            let i = 2
            while (this.isNameTaken(`${desiredName}_${i}`, excludeId)) i++
            return `${desiredName}_${i}`
        }
    }
})