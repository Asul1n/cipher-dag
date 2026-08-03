import { ref, onMounted, onUnmounted, computed } from 'vue'
import type { Node } from '@antv/x6'

export function useNodeData<T = any>(node: Node) {
  // 初始获取 X6 节点内部数据
  const data = ref<T>(node.getData())

  const updateHandler = ({ current }: { current: T }) => {
    data.value = current
  }

  onMounted(() => {
    // 监听 X6 内部的数据变更事件
    node.on('change:data', updateHandler)
  })

  onUnmounted(() => {
    // 销毁时移除监听，避免内存泄漏
    node.off('change:data', updateHandler)
  })

  // 返回响应式数据源，供组件内的 computed 使用
  return data
}