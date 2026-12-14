<template>
  <svg class="icon" :width="size" :height="size" viewBox="0 0 24 24" aria-hidden="true" fill="none"
    stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path :d="paths[name]" />
  </svg>
</template>

<script setup lang="ts">
const paths = {
  plus: "M12 5v14M5 12h14",
  grid: "M3.5 3.5h6v6h-6zM14.5 3.5h6v6h-6zM3.5 14.5h6v6h-6zM14.5 14.5h6v6h-6z",
  search: "M18.5 10.75a7.75 7.75 0 1 1-15.5 0 7.75 7.75 0 1 1 15.5 0ZM16.3 16.3 21 21",
  pin: "M20 10c0 5.4-8 12-8 12S4 15.4 4 10a8 8 0 0 1 16 0Zm-5.2 0a2.8 2.8 0 1 1-5.6 0 2.8 2.8 0 1 1 5.6 0Z",
  chevron: "m9 5 7 7-7 7",
  back: "M20 12H4m6 6-6-6 6-6",
  external: "M6 18 18 6M7 6h11v11",
  layers: "m2 7 10-5 10 5-10 5L2 7Zm0 5 10 5 10-5M2 17l10 5 10-5",
  close: "M6 6l12 12M6 18 18 6",
  report: "M6 3h8l5 5v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Zm7 0v6h6M9 13h6m-6 4h4",
  adjust: "M3 7h4m5 0h9M3 17h9m5 0h4M12 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Zm5 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z",
  check: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM8 12l3 3 5-6",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
  minus: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM8.5 12h7",
  compare: "M3 8h17l-5-5m6 13H4l5 5",
  photo: "M5 3.5h14a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2ZM3 17l5-5 5 5m-2-2 5-5 5 5M10 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0Z",
  download: "M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4M12 3v12m-5-5 5 5 5-5",
};
withDefaults(defineProps<{ name: keyof typeof paths; size?: number }>(), { size: 20 });
</script>
