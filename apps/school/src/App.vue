<script setup lang="ts">
import { RouterView } from 'vue-router'
</script>

<template>
  <!-- 根组件只做路由出口：登录页与业务布局平级，避免登录页嵌套进侧栏壳 -->
  <RouterView />
</template>
