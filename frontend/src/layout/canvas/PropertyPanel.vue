<template>
  <div class="property-panel-container">
    <div v-if="node" class="node-properties">
      <div class="panel-header">
        <div class="header-left">
          <span class="node-type-tag">{{ node.type.toUpperCase() }}</span>
          <span class="node-id">ID: {{ node.id }}</span>
        </div>
      </div>

      <el-form label-position="top" size="small" class="custom-form">
        <el-form-item label="NAME / LABEL" v-if="'name' in node.data.props">
          <el-input v-model="node.data.props.name" placeholder="e.g. X1, K1..." />
        </el-form-item>

        <el-form-item label="BITWIDTH" v-if="'bitwidth' in node.data.props">
          <el-input-number v-model="node.data.props.bitwidth" :min="1" :max="256" class="full-width" />
        </el-form-item>

        <el-form-item label="VALUE (HEX/DEC)" v-if="node.type === 'constant'">
          <el-input v-model="node.data.props.value" placeholder="0xFF" />
        </el-form-item>

        <template v-if="node.type === 'rotate'">
          <el-form-item label="DIRECTION">
            <el-select v-model="node.data.props.direction" class="full-width">
              <el-option label="Left Shift (<<<)" value="left" />
              <el-option label="Right Shift (>>>)" value="right" />
            </el-select>
          </el-form-item>
          <el-form-item label="OFFSET">
            <el-input-number v-model="node.data.props.offset" :min="0" :max="node.data.props.bitwidth || 32" class="full-width" />
          </el-form-item>
        </template>

        <el-form-item label="IO_MODE" v-if="node.type === 'plain-var'">
          <el-radio-group v-model="node.data.props.mode" size="small">
            <el-radio-button value="input" label="INPUT" />
            <el-radio-button value="output" label="OUTPUT" />
          </el-radio-group>
        </el-form-item>
      </el-form>
    </div>

    <div v-else class="snapshot-manager">
      <div class="panel-header">
        <span class="node-type-tag">SNAPSHOT_MANAGER</span>
      </div>

      <div class="manager-actions">
        <el-button type="primary" size="small" class="full-width snapshot-btn" @click="handleTakeSnapshot">
          <el-icon><Camera /></el-icon> TAKE_NEW_SNAPSHOT
        </el-button>
        <el-button size="small" class="full-width" @click="handleNewCanvas">
          <el-icon><Plus /></el-icon> NEW_EMPTY_CANVAS
        </el-button>
      </div>

      <h3 class="section-title">SAVED_SNAPSHOTS</h3>
      
      <div class="snapshot-list">
        <div v-for="(snap, name) in snapshotStore.savedSnapshots" :key="name" class="snap-item">
          <div class="snap-info" @click="handleRestore(name)">
            <span class="snap-name">{{ name }}</span>
            <span class="snap-time">{{ snap.timestamp || 'NO_DATE' }}</span>
          </div>
          <div class="snap-ctrl">
            <el-button link type="primary" @click.stop="handleRename(name)">
              <el-icon><Edit /></el-icon>
            </el-button>
            <el-button link type="danger" @click.stop="snapshotStore.deleteSnapshot(name)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
        </div>

        <el-empty v-if="Object.keys(snapshotStore.savedSnapshots).length === 0" description="EMPTY_DATABASE" :image-size="40" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useNodeStore } from '@/stores/useNodeStore'
import { useSnapshotActions } from '@/composables/useSnapshotActions' // 引入新封装的逻辑
import { Camera, Plus, Edit, Delete } from '@element-plus/icons-vue'

const nodeStore = useNodeStore()
const node = computed(() => nodeStore.selectedNode)

// 从 Composable 中解构逻辑
const { 
  handleTakeSnapshot, 
  handleRestore, 
  handleRename, 
  handleNewCanvas, 
  snapshotStore 
} = useSnapshotActions()
</script>

<style lang="scss"scoped>
@use "@/styles/property_panel.scss" as *;
</style>