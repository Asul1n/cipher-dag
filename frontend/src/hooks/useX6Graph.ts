import { onUnmounted, shallowRef } from 'vue'
import { Graph, Edge } from '@antv/x6'
// 1. 导入 v2 插件
import { Snapline } from '@antv/x6-plugin-snapline'
import { Selection } from '@antv/x6-plugin-selection'
import { Keyboard } from '@antv/x6-plugin-keyboard'

import { registerAllShapes } from '@/config/shapes' 
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'

const graph = shallowRef<Graph>()

export function useX6Graph(containerId?: string) {

  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()

  /**
   * 校验连线位宽并更新样式与标签
   */
  const validateEdgeBitwidth = (edge: any) => {
    const sourceNode = edge.getSourceNode();
    const targetNode = edge.getTargetNode();

    if (sourceNode && targetNode) {
      const sBit = sourceNode.getData()?.bitwidth;
      const tBit = targetNode.getData()?.bitwidth;

      if (sBit !== tBit) {
        // --- 错误状态：红色连线 + 红色箭头 + 错误标签 ---
        edge.attr({
          line: {
            stroke: '#ef4444',
            strokeWidth: 2,
            // 定义目标端箭头
            targetMarker: {
              name: 'block', // 经典块状箭头
              width: 8,
              height: 6,
              fill: '#ef4444', // 箭头填充色
              stroke: '#ef4444',
            },
          },
        });

        // 设置 Error Tag
        edge.setLabels([{
          markup: [
            { tagName: 'rect', selector: 'body' },
            { tagName: 'text', selector: 'label' },
          ],
          attrs: {
            label: { text: `Mismatch: ${sBit}b ≠ ${tBit}b`, fill: '#ffffff', fontSize: 10 },
            body: { fill: '#ef4444', stroke: '#ef4444', rx: 4, ry: 4, refWidth: '120%', refHeight: '120%' }
          },
          position: { distance: 0.5, offset: -15 }
        }]);
      } else {
        // --- 正常状态：深色连线 + 深色箭头 + 无标签 ---
        edge.attr({
          line: {
            stroke: '#1e293b',
            strokeWidth: 1.5,
            targetMarker: {
              name: 'block',
              width: 8,
              height: 6,
              fill: '#1e293b',
              stroke: '#1e293b',
            },
          },
        });
        edge.setLabels([]); 
      }
    }
  };

  /**
   * 初始化画布
   * @param containerId 容器ID
   * @param forceReinit 是否强制重新初始化（用于新建画布场景）
   */
  const initGraph = () => {
    // 如果已经存在实例，且容器 DOM 仍然匹配，就不重复初始化
    if (graph.value) return graph.value;

    if (!containerId) return
    const container = document.getElementById(containerId)
    if (!container) return

    // // 如果已经有实例了，先销毁旧的（彻底解决无法拖拽和残留问题）
    // if (graph.value) {
    //   graph.value.dispose()
    // }

    registerAllShapes()

    const instance = new Graph({
      container: container,
      autoResize: true,
      grid: { size: 10, visible: true, type: 'dot' },
      // 添加滚轮缩放配置
      mousewheel: {
        enabled: true,
        modifiers: ['ctrl', 'meta'], // 推荐按住 Ctrl 键滚动缩放，防止与页面滚动冲突
        factor: 1.1,                 // 缩放因子
        maxScale: 3,                 // 最大放大倍数
        minScale: 0.3,               // 最小缩小倍数
      },

      // 添加画布平移配置（否则缩放后无法移动画布）
      panning: {
        enabled: true,
        eventTypes: ['leftMouseDown'], // 允许左键平移，或者配合 modifiers 使用
        modifiers: 'shift',            // 推荐：按住 Shift + 左键 拖拽画布
      },
      interacting: {
        nodeMovable: true,
        edgeMovable: true,
        edgeLabelMovable: true, // 允许移动标签（可选）
        arrowheadMovable: true, // 允许拖动箭头重新连接
        vertexMovable: true,    // 允许移动路径点
      },
      connecting: {
        router: 'manhattan',
        highlight: true,    // 当连接有效时，目标磁吸点高亮样式
        connector: { name: 'rounded', args: { radius: 8 } },
        snap: { radius: 20 },
        allowNode: false,
        validateMagnet({ magnet }) {
          // 限制只有输出点可以作为连线起始
          return magnet.getAttribute('port-group') !== 'in'
        },
        validateConnection({ sourceCell, targetCell, sourceMagnet, targetMagnet }) {
          // 1. 基础验证：确保都有磁吸点（Ports）
          if (!sourceMagnet || !targetMagnet) return false

          // 2. 方向验证：必须从 out 到 in
          if (sourceMagnet.getAttribute('port-group') !== 'out' ||
              targetMagnet.getAttribute('port-group') !== 'in') {
            return false
          }

          // 3. 允许自连验证 (可选：防止自己连自己)
          if (sourceCell === targetCell) return false

          return true
        },
      }
    })

    // 3. 链式调用插件
    instance
      .use(new Snapline({ enabled: true, sharp: true }))
      .use(new Selection({ 
        enabled: true, 
        rubberband: true, 
        showNodeSelectionBox: true,
        showEdgeSelectionBox: true, // 关键：开启连线选中框
        pointerEvents: 'auto',      // 确保点击事件正常触发
      }))
      .use(new Keyboard({ enabled: true }))

    graph.value = instance

    // --- 事件监听 (统一管理同步) ---
    
    // A. 节点添加同步
    instance.on('node:added', ({ node, options }) => {
      // 如果是恢复/导入的数据，跳过 Store 写入逻辑，因为 Store 里已经有这些数据了
      if (options.imported || options.silent) return

      // 只有新拖入的节点（不在store里）才执行添加逻辑
      if (nodeStore.nodes.find(n => n.id === node.id)) return
      
      const shape = node.shape || ''
      const type = node.shape.replace('cipher-', '')
      const pos = node.position() // 获取 X6 节点的当前坐标
      
      nodeStore.addNode({
        id: node.id,
        type: type,
        shape: shape,
        x: pos.x,
        y: pos.y,
        data: node.getData() || {} 
      })

      node.on('change:data', () => {
        const edges = instance.getConnectedEdges(node)
        edges.forEach(edge => validateEdgeBitwidth(edge))
      })
    })

    // B. 位置同步 (用 node:change:position 替代 node:moved 更实时)
    instance.on('node:change:position', ({ node, options }) => {
      // 如果是从 PropertyPanel 触发的 silent 更新，则不往 Store 写，防止死循环
      if (options.imported || options.silent) return

      const { x, y } = node.position()
      nodeStore.updateNodeData(node.id, { x, y } as any)
    })

    // C. 数据同步与位宽校验
    instance.on('node:change:data', ({ node }) => {
      const newData = node.getData();
      nodeStore.updateNodeData(node.id, { ...newData })
      // 校验与该节点相关的所有连线
      const edges = instance.getConnectedEdges(node);
      edges.forEach(edge => validateEdgeBitwidth(edge));
    })

    // D. 选中同步 (让 PropertyPanel 知道选了谁)
    instance.on('node:selected', ({ node }) => {
      nodeStore.selectedNodeId = node.id
    })
    instance.on('node:unselected', () => {
      nodeStore.selectedNodeId = null
    })

    // E. 删除同步
    instance.on('edge:connected', ({ edge }) => {
      validateEdgeBitwidth(edge);
    })

    // 监听手动触发的校验请求
    instance.on('edge:check-bitwidth', ({ edge } : any) => {
      validateEdgeBitwidth(edge);
    })

    instance.on('node:removed', ({ node }) => nodeStore.removeNode(node.id))
    instance.on('edge:removed', ({ edge }) => edgeStore.removeEdges(edge.id))

    // 4. 初始化数据载入 (使用 silent 模式防止触发 node:added 循环)
    if (nodeStore.nodes.length > 0) {
      const x6Nodes = nodeStore.nodes.map(n => ({
        id: n.id,
        shape: `cipher-${n.type}`,
        x: (n as any).x || 100, // 兼容性处理
        y: (n as any).y || 100,
        data: n.data, // 将 store 里的业务参数传给 X6
      }))
      
      // 注意：必须包装在 { nodes: ... } 结构中
      instance.fromJSON({ nodes: x6Nodes }, { silent: true }) 

      instance.centerContent() // 将内容移动到画布中心
    }

    graph.value = instance
    return instance
  }

  // onUnmounted(() => graph.value?.dispose())

  return { graph, initGraph }
}