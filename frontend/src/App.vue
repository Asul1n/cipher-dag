<template>
  <el-config-provider>
    <router-view />
  </el-config-provider>
</template>

<script setup lang="ts">
// 引入你刚才写好的侧边栏组件
</script>

<style>
/* 确保基础样式撑满屏幕 */
html, body, #app {
  height: 100%;
  margin: 0;
  padding: 0;
  overflow: hidden; /* 防止出现双滚动条 */
}
</style>