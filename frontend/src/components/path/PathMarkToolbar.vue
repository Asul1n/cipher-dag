<!-- frontend/src/components/path/PathMarkToolbar.vue -->
<template>
  <transition name="el-fade-in">
    <div class="path-mark-toolbar">
      <div class="group trail-group">
        <span class="label">轨迹</span>
        <el-button size="small" :disabled="trailIndex <= 0" data-testid="trail-prev" @click="store.prevTrail()">‹</el-button>
        <span class="trail-indicator">{{ trailIndex + 1 }}/{{ store.trailCount }}</span>
        <el-button size="small" :disabled="trailIndex >= store.trailCount - 1" data-testid="trail-next" @click="store.nextTrail()">›</el-button>
      </div>

      <div class="group round-group">
        <span class="label">轮次</span>
        <el-button size="small" :disabled="round <= 1" data-testid="step-backward" @click="store.stepBackward()">◀</el-button>
        <el-slider
          class="round-slider"
          :min="1"
          :max="store.roundNum"
          :model-value="round"
          @update:model-value="store.setRound(Number($event))"
        />
        <span class="round-indicator">{{ round }}/{{ store.roundNum }}</span>
        <el-button size="small" :disabled="round >= store.roundNum" data-testid="step-forward" @click="store.stepForward()">▶</el-button>
        <el-button size="small" :type="store.playing ? 'warning' : 'default'" data-testid="toggle-play" @click="togglePlay">
          {{ store.playing ? '⏸' : '▶▶' }}
        </el-button>
      </div>

      <div class="group union-group">
        <span class="label">活跃并集</span>
        <el-switch :model-value="store.showUnion" data-testid="union-switch" @update:model-value="store.toggleUnion()" />
      </div>

      <el-button class="close-btn" size="small" text data-testid="close" @click="emit('close')">✕</el-button>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { usePathVizStore as UsePathVizStore } from '@/stores/usePathVizStore'

const props = defineProps<{
  store: ReturnType<typeof UsePathVizStore>
}>()

const emit = defineEmits<{ (e: 'close'): void }>()

const store = props.store
const trailIndex = computed(() => store.trailIndex)
const round = computed(() => store.round)

function togglePlay() {
  store.setPlaying(!store.playing)
}
</script>

<style scoped lang="scss">
.path-mark-toolbar {
  position: absolute;
  bottom: 16px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 16px;
  background: rgba(255, 255, 255, 0.95);
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);

  .group {
    display: flex;
    align-items: center;
    gap: 6px;

    .label {
      font-size: 12px;
      color: #64748b;
    }

    .trail-indicator,
    .round-indicator {
      font-size: 12px;
      font-weight: 600;
      min-width: 40px;
      text-align: center;
      font-family: monospace;
    }
  }

  .round-slider {
    width: 160px;
  }

  .close-btn {
    margin-left: 4px;
  }
}
</style>
