// frontend/src/stores/useLayoutStore.ts

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useLayoutStore = defineStore('layout', () => {
  // ==================== State ====================

  // 约束侧边栏状态
  const sidebarCollapsed = ref(false)

  // 当前激活的分析模式
  const activeMode = ref<'auto' | 'fixed' | 'constraint'>('auto')

  // 配置卡片折叠状态
  const collapsedCards = ref<Set<string>>(new Set())

  // ==================== Computed ====================

  const isMobile = computed(() => {
    return window.innerWidth < 1000
  })

  const isTablet = computed(() => {
    return window.innerWidth >= 1000 && window.innerWidth < 1400
  })

  const isDesktop = computed(() => {
    return window.innerWidth >= 1400
  })

  // ==================== Actions ====================

  /**
   * 切换侧边栏展开/折叠状态
   */
  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }

  /**
   * 设置侧边栏状态
   */
  function setSidebarCollapsed(collapsed: boolean) {
    sidebarCollapsed.value = collapsed
  }

  /**
   * 切换分析模式
   */
  function setActiveMode(mode: 'auto' | 'fixed' | 'constraint') {
    activeMode.value = mode
  }

  /**
   * 切换配置卡片折叠状态
   */
  function toggleCard(cardId: string) {
    if (collapsedCards.value.has(cardId)) {
      collapsedCards.value.delete(cardId)
    } else {
      collapsedCards.value.add(cardId)
    }
  }

  /**
   * 判断卡片是否折叠
   */
  function isCardCollapsed(cardId: string): boolean {
    return collapsedCards.value.has(cardId)
  }

  /**
   * 初始化响应式监听
   */
  function initResponsiveListener() {
    const checkWidth = () => {
      // 根据屏幕宽度自动设置侧边栏状态
      if (isMobile.value || isTablet.value) {
        setSidebarCollapsed(true)
      } else {
        setSidebarCollapsed(false)
      }
    }

    // 初始化检查
    checkWidth()

    // 监听窗口大小变化
    window.addEventListener('resize', checkWidth)
  }

  return {
    // State
    sidebarCollapsed,
    activeMode,
    collapsedCards,

    // Computed
    isMobile,
    isTablet,
    isDesktop,

    // Actions
    toggleSidebar,
    setSidebarCollapsed,
    setActiveMode,
    toggleCard,
    isCardCollapsed,
    initResponsiveListener
  }
})