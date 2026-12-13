<template>
  <div class="shell">
    <header class="topbar">
      <div class="topbar-inner">
        <router-link to="/" class="brand">
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
            <path d="M3 10 12 3l9 7v10H3zM9 14l2 2 4-5"/>
          </svg>租房助理</router-link>
        <nav class="top-nav">
          <router-link v-if="$route.path !== '/'" to="/">全部项目</router-link>
          <a v-else href="/slides" target="_blank" rel="noopener">课程汇报 ↗</a>
        </nav>
      </div>
    </header>
    <main class="container">
      <router-view />
    </main>
  </div>
</template>
