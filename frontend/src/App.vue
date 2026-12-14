<template>
  <header class="topbar">
    <div class="topbar-inner">
      <router-link to="/" class="brand"><img src="./assets/mark.svg" alt="" width="34" height="34" />租房助理</router-link>
      <nav class="top-nav" aria-label="主导航">
        <div id="project-actions"></div>
        <router-link v-if="$route.path !== '/'" to="/"><Icon name="grid" :size="18" />全部项目</router-link>
        <a v-else href="/slides" target="_blank" rel="noopener">课程汇报<Icon name="external" :size="17" /></a>
      </nav>
    </div>
  </header>
  <main class="container">
    <router-view :key="$route.path" />
  </main>
</template>

<script setup lang="ts">
import Icon from "./Icon.vue";
</script>
