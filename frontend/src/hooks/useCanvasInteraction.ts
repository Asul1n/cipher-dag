import { nodeRegistry } from '@/config/nodeRegistry'
import type { Graph } from '@antv/x6'
import type { ShallowRef } from 'vue'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { useProjectStore } from '@/stores/useProjectStore'
import { useRadialMenu } from '@/composables/useRadialMenu'
import { nanoid } from 'nanoid'

export function useCanvasInteraction(graph: ShallowRef<Graph | undefined>) {
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()
  const projectStore = useProjectStore()
  const { menuState, closeMenu, handleRadialAction } = useRadialMenu(graph)

  /**
   * 1. 初始化右键菜单监听
   */
  const setupContextMenu = () => {
    const instance = graph.value
    if (!instance) return

    // 节点右键
    instance.on('node:contextmenu', ({ x, y, node }) => {
      const pos = instance.localToClient(x, y)
      menuState.visible = true
      menuState.position = { x: pos.x, y: pos.y }
      menuState.target = { type: 'node', id: node.id }
      nodeStore.setSelected(node.id)
    })

    // 画布空白处右键
    instance.on('blank:contextmenu', ({ x, y }) => {
      const pos = instance.localToClient(x, y)
      menuState.visible = true
      menuState.position = { x: pos.x, y: pos.y }
      menuState.target = { type: 'canvas', id: '' }
    })

    // 点击空白处关闭菜单并取消 Store 选中
    instance.on('blank:click', () => {
      closeMenu()
      nodeStore.setSelected(null)
    })
  }

  /**
   * 2. 统一处理菜单动作 (Action)
   * 包含画布操作与 Store 的同步删除
   */
  const handleMenuAction = (action: string) => {
    const instance = graph.value
    if (!instance) return

    const { id, type } = menuState.target || {}

    // 优先处理需要 graph 实例或复杂逻辑的通用动作
    switch (action) {
      case 'delete':
        if (id) {
          instance.removeCell(id)
          if (type === 'node') nodeStore.removeNode(id)
        }
        break
      case 'new':
        instance.clearCells()
        nodeStore.clearNodes()
        break
      // --- 新增：将导出动作转发给 handleRadialAction 处理 ---
      case 'export-graph':
      case 'export-anf':
      case 'export-json':
        handleRadialAction(action) // 这里会调用 useRadialMenu 里的导出打印逻辑
        break
      // ------------------------------------------------
      default:
        // 其他动作（如 snapshot, sync-params）也可以交给 handleRadialAction
        handleRadialAction(action)
    }
    
    // 注意：某些 action 内部已经包含了 closeMenu()，
    // 如果 handleRadialAction 里有关闭逻辑，这里可以根据需要调整
    closeMenu()
  }

  /**
   * 3. 处理拖拽添加节点 (核心同步逻辑)
   * 将原来 useCanvasLogic 中的 Drop 逻辑搬迁至此，并适配 X6
   */
  const handleDropToCanvas = (e: DragEvent) => {
    const instance = graph.value
    const type = e.dataTransfer?.getData('type')
    if (!type || !instance) return

    const registryItem = nodeRegistry.find(item => item.type === type)
    if (!registryItem) return

    const point = instance.clientToLocal(e.clientX, e.clientY)
    const newId = `node-${nanoid(8)}`
    const shape = `cipher-${type}`

    // A. 添加到 X6 画布实例
    // 使用扁平化的默认数据；位宽默认取基本参数配置的单路字长
    const defaultData = JSON.parse(JSON.stringify(registryItem.defaultData))
    if (defaultData && typeof defaultData.bitwidth !== 'undefined') {
      defaultData.bitwidth = projectStore.setBranchBitwidth
    }
    // 保证组件不重名：若默认名已被占用，自动生成唯一名
    if (defaultData && defaultData.name) {
      defaultData.name = nodeStore.ensureUniqueName(defaultData.name)
    }
    const x6Node = instance.addNode({
      id: newId,
      shape: shape,
      x: point.x - 40,
      y: point.y - 15,
      data: defaultData
    })

    // B. 同步到 Pinia Store (搬迁自 useCanvasLogic)
    nodeStore.addNode({
      id: newId,
      type: type,
      shape: shape,
      x: x6Node.position().x,
      y: x6Node.position().y,
      data: x6Node.getData()
    })

    // 默认选中新添加的节点
    nodeStore.setSelected(newId)
    instance.resetSelection(x6Node)

    
  }

  /**
   * 4. 绑定快捷键
   */
  const setupKeyboard = () => {
    const instance = graph.value
    if (!instance) return

    instance.bindKey(['backspace', 'delete'], () => {
      const cells = instance.getSelectedCells()
      if (cells.length) {
        cells.forEach(cell => {
          if (cell.isNode()) nodeStore.removeNode(cell.id) // 同步 Store
          instance.removeCell(cell)
        })
      }
    })
  }

  /**
   * 5. 选中状态同步监听 (搬迁自 useCanvasLogic)
   * 确保在画布上直接点击节点时，Store 能感知到
   */
  const setupSelectionSync = () => {
    const instance = graph.value
    if (!instance) return

    instance.on('node:selected', ({ node }) => {
      nodeStore.setSelected(node.id)
    })

    instance.on('node:unselected', () => {
      // 只有在没有其他节点被选中的情况下才置空
      if (instance.getSelectedCellCount() === 0) {
        nodeStore.setSelected(null)
      }
    })
  }

  return {
    menuState,
    closeMenu,
    setupContextMenu,
    setupKeyboard,
    setupSelectionSync,
    handleMenuAction,
    handleDropToCanvas
  }
}