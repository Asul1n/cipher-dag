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
            @dragstart="onDragStart"
          />
        </div>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, defineComponent, h, type PropType } from 'vue'
import { nodeRegistry} from '@/config/nodeRegistry' 
import type { NodeRegistryItem } from "@/types/node-props";
import { useNodeStore } from '@/stores/useNodeStore' //

const store = useNodeStore() //
const activePanels = ref<string>('input')

/**
 * NodeItem 渲染条目
 */
const NodeItem = defineComponent({
  name: 'NodeItem',
  props: {
    item: {
      type: Object as PropType<NodeRegistryItem>, // 使用最新的 Registry 类型
      required: true
    }
  },
  emits: ['select', 'dragstart'],
  setup(props, { emit }) {
    const handleClick = () => emit('select', props.item)
    const handleDragStart = (e: DragEvent) => emit('dragstart', e, props.item)

    return () =>
      h('div', { 
        class: 'lib-item', 
        draggable: 'true',       // 1. 开启原生拖拽
        onDragstart: handleDragStart, // 2. 绑定开始拖拽事件
        onClick: handleClick 
      }, [
        props.item.icon ? h('img', { src: props.item.icon, class: 'icon' }) : null,
        h('div', { class: 'info' }, [
          h('span', { class: 'label' }, props.item.label),
        ])
      ])
  }
})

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
    const bucket = item.category ? result[item.category] : undefined
    if (bucket) {
      bucket.push(item)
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

const onDragStart = (e: DragEvent, item: NodeRegistryItem) => {
  if (e.dataTransfer) {
    // 设置拖拽的数据类型，这必须和 useCanvasInteraction 里的 getData('type') 一致
    e.dataTransfer.setData('type', item.type)
    e.dataTransfer.effectAllowed = 'move'
  }
}
</script>

<style lang="scss" scoped>
@use "@/styles/node_library.scss" as *;
</style>