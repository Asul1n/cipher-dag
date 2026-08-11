<template>
  <div class="round-function-badge" title="点击查看轮函数详情" @click="dialogVisible = true">
    <span class="rf-name">{{ context.name || '未命名' }}</span>
    <span v-if="context.branchNum > 0 || context.bitwidth > 0" class="rf-meta">
      {{ context.branchNum }}路 × {{ context.bitwidth }}bit
    </span>
    <span v-for="tag in context.tags.slice(0, 3)" :key="tag" class="rf-tag">{{ tag }}</span>
    <span v-if="context.source === 'none'" class="rf-state unregistered">未入库</span>
    <span v-else-if="context.modified" class="rf-state modified">已修改</span>

    <RoundFunctionDetailDialog
      v-model:visible="dialogVisible"
      :context="context"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import type { RoundFunctionResultContext } from '@/types/roundfunc'
import RoundFunctionDetailDialog from './RoundFunctionDetailDialog.vue'

defineProps<{
  context: RoundFunctionResultContext
}>()

const dialogVisible = ref(false)
</script>

<style scoped>
.round-function-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background: #f8fafc;
  font-size: 12px;
  cursor: pointer;
  user-select: none;
  transition: border-color 0.15s, background 0.15s;
}
.round-function-badge:hover { border-color: #2563eb; background: #eff6ff; }
.rf-name { font-weight: 600; color: #1e293b; }
.rf-meta { color: #64748b; }
.rf-tag { padding: 0 6px; border-radius: 4px; background: #e2e8f0; color: #475569; font-size: 11px; }
.rf-state { padding: 0 6px; border-radius: 4px; font-size: 11px; }
.rf-state.unregistered { background: #e2e8f0; color: #64748b; }
.rf-state.modified { background: #fef3c7; color: #92400e; }
</style>
