<template>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="report">
    <router-link v-if="report.project_id" class="textish" :to="`/p/${report.project_id}`">返回比较</router-link>
    <div class="project-head">
      <div>
        <h1>选房报告</h1>
        <p class="meta">{{ when }} · 规则 {{ report.rule_version }} · {{ report.ai_mode === "sample" ? "样例分析" : "模型提取" }}</p>
      </div>
      <button class="primary" @click="download">下载 Markdown</button>
    </div>
    <article class="panel report">{{ report.content }}</article>
  </template>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { api } from "../api";

const route = useRoute();
const report = ref<any>(null);
const error = ref("");
const when = computed(() => {
  const raw = report.value?.created_at;
  if (!raw) return "";
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return raw;
  return date.toLocaleString("zh-CN", { hour12: false });
});

function download() {
  const blob = new Blob([report.value.content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "选房报告.md";
  link.click();
  URL.revokeObjectURL(url);
}

onMounted(async () => {
  try {
    report.value = await api("/api/v1/reports/" + route.params.id);
  } catch (err: any) {
    error.value = err.message;
  }
});
</script>
