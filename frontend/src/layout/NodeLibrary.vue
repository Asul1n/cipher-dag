<template>
  <div class="node-library-container">
    <el-collapse v-model="activePanels" accordion class="academic-collapse">
      <el-collapse-item 
        v-for="(items, cat) in categorized" 
        :key="cat" 
        :name="cat"
      >
        <template #title>
          <div class="category-header">
            <span class="dot"></span>
            <span class="text">{{ getCategoryTitle(cat) }}</span>
            <span class="count">{{ items.length }}</span>
          </div>
        </template>

        <div class="items-grid">
          <NodeItem
            v-for="item in items"
            :key="item.type"
            :item="item"
            @select="onAdd(item)"
          />
        </div>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, defineComponent, h, type PropType } from 'vue'
import { nodeRegistry, type NodeRegistryItem } from '@/config/nodeRegistry' //
import { useNodeStore } from '@/stores/useNodeStore' //
import { nanoid } from 'nanoid'
import type { WorkflowNode } from '@/types/node-props' //

const store = useNodeStore() //
const activePanels = ref<string>('input')

/**
 * NodeItem 渲染条目
 * --------------------------------------------------------
 * 已经过优化，直接从 NodeRegistryItem 的 data 中读取 label 和 icon
 */
const NodeItem = defineComponent({
  name: 'NodeItem',
  props: {
    item: {
      type: Object as PropType<NodeRegistryItem>, // 使用最新的 Registry 类型
      required: true
    }
  },
  emits: ['select'],
  setup(props, { emit }) {
    const handleClick = () => emit('select', props.item)
    return () =>
      h('div', { class: 'lib-item', onClick: handleClick }, [
        // 优先读取 data 内的图标配置
        props.item.data.icon ? h('img', { src: props.item.data.icon, class: 'icon' }) : null,
        h('div', { class: 'info' }, [
          h('span', { class: 'label' }, props.item.data.label), // 使用 data 里的 label
          props.item.desc ? h('span', { class: 'desc' }, props.item.desc) : null
        ])
      ])
  }
})

/**
 * 实例化节点并添加到 Store
 * --------------------------------------------------------
 * 核心：直接使用配置表中的 data 模板进行深拷贝，确保初始 ports 和 props 完整
 */
function onAdd(cfg: NodeRegistryItem) {
  const id = nanoid()
  
  // 1. 深拷贝 data 对象，切断引用，防止多个节点共享同一份 props
  const instanceData = JSON.parse(JSON.stringify(cfg.data))

  // 2. 构造符合 WorkflowNode 接口的完整对象
  const newNode: WorkflowNode = {
    id,
    type: cfg.type,                     // 对应注册类型
    vueRender: cfg.vueRender,           // 必须传递，用于 nodeComponentMap 查找组件
    position: { x: 100, y: 100 },       // 默认初始位置
    data: instanceData                  // 包含 label, icon, props, ports
  }

  store.addNode(newNode) //
}

/**
 * 自动分类逻辑
 * --------------------------------------------------------
 * 彻底解耦：不再硬编码类型列表，直接读取 nodeRegistry 中的 category 字段
 */
const categorized = computed(() => {
  const result: Record<string, NodeRegistryItem[]> = {
    input: [],
    key: [],
    linear: [],
    nonlinear: [],
    constant: []
  }
  
  nodeRegistry.forEach(item => {
    if (result[item.category]) {
      result[item.category].push(item)
    }
  })
  
  return result
})

// 中文标题映射
const getCategoryTitle = (cat: string) => {
  const titles: Record<string, string> = {
    input: '输入变量',
    key: '密钥组件',
    linear: '线性组件',
    nonlinear: '非线性组件',
    constant: '常量组件'
  }
  return titles[cat] || cat
}
</script>

<style lang="scss" scoped>
@use "@/styles/node_library.scss" as *;
</style>