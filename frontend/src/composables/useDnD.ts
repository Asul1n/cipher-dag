// Drag and Drop（拖放）
import { useNodeStore } from '@/stores/useNodeStore'
import type {WorkflowNode} from '@/types/node-props'

export function useDnD() {
    const nodeStore = useNodeStore()

    const onDragOver = (event: DragEvent) => {
        event.preventDefault()
        if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
    }

    const onDrop = (event: DragEvent, position: { x: number, y: number }) => {
        const type = event.dataTransfer?.getData('node-type')
        if (!type) return

        const newNode: WorkflowNode = {
            id: `node_${Date.now()}`,
            type,
            position,
            data: {
                label: type,
                type: type,
                props: nodeStore.getDefaultProps(type) // 确保 store 返回的是 NodeProps 类型
            }
        }
        nodeStore.addNode(newNode)
    }

    return { onDragOver, onDrop }
}