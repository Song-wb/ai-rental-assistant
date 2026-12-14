<template>
  <div class="report-wrap">
    <p v-if="error" class="alert error">{{ error }}</p>
    <template v-if="report">
      <router-link v-if="report.project_id" class="back" :to="`/p/${report.project_id}`"><Icon name="back" :size="18" />返回项目</router-link>

      <div class="page-head">
        <div>
          <h1>{{ report.title }}</h1>
          <div class="subline"><span>对比报告 · {{ when }}</span></div>
        </div>
        <div class="actions">
          <button class="btn" @click="printPage">打印 / PDF</button>
          <button class="btn btn-primary" @click="download"><Icon name="download" :size="18" />导出 Markdown</button>
        </div>
      </div>

      <section v-if="comparison.length" class="card comparison">
        <table>
          <thead><tr><th>房源</th><th>月支出</th><th>排序分</th></tr></thead>
          <tbody>
            <tr v-for="(item, index) in comparison" :key="index">
              <td>{{ item.title }}<span class="state" :class="item.group">{{ groupLabel[item.group] }}</span><span v-if="item.risks" class="risk-line">需核实{{ item.risks }}</span></td>
              <td class="num">{{ money(item.cost) }}</td>
              <td class="num">{{ item.group === "pass" ? item.score : "—" }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="explanation" class="comparison-note"><Icon name="compare" />{{ explanation }}</p>
        <button class="link-btn" type="button" :aria-expanded="expanded" aria-controls="report-body" @click="expanded = !expanded">
          {{ expanded ? "收起完整报告" : "查看完整报告" }}
        </button>
      </section>
      <article id="report-body" class="card report-doc report-rendered" :class="{ 'report-collapsed': comparison.length && !expanded }" v-html="rendered"></article>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import Icon from "../Icon.vue";
import { useRoute } from "vue-router";
import { api, groupLabel, money } from "../api";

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

function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderMarkdown(md: string): string {
  const lines = md.split(/\r?\n/);
  const out: string[] = [];
  let inList = false;
  for (const rawLine of lines) {
    const line = escapeHtml(rawLine);
    const trimmed = line.trim();
    if (!trimmed) {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      continue;
    }
    if (trimmed.startsWith("### ")) {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      out.push(`<h3>${trimmed.slice(4)}</h3>`);
    } else if (trimmed.startsWith("## ")) {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      out.push(`<h2>${trimmed.slice(3)}</h2>`);
    } else if (trimmed.startsWith("# ")) {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      // The project title is already shown in the page header.
    } else if (trimmed.startsWith("- ")) {
      if (!inList) {
        out.push("<ul>");
        inList = true;
      }
      const indent = rawLine.startsWith("    ") ? " style='margin-left: 24px'" : rawLine.startsWith("  ") ? " style='margin-left: 12px'" : "";
      out.push(`<li${indent}>${trimmed.slice(2)}</li>`);
    } else if (trimmed.startsWith("&gt; ")) {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      out.push(`<blockquote>${trimmed.slice(5)}</blockquote>`);
    } else {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
      out.push(`<p>${trimmed}</p>`);
    }
  }
  if (inList) out.push("</ul>");
  return out.join("\n");
}

// Keep saved reports immutable. Older snapshots with a different format use the full document.
const expanded = ref(false);
const groups: Record<string, string> = { "满足硬条件": "pass", "待核实": "review", "不满足硬条件": "fail" };
const explanation = computed(() => String(report.value?.content || "").split(/\r?\n/).find(
  line => line.endsWith("并列第一。") || line.endsWith("一项拉开了最大分差。")
));
const comparison = computed(() => {
  const rows: { title: string; cost: number | null; score: string; risks: string; group: string }[] = [];
  let group = "";
  const lines = String(report.value?.content || "").split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith("## ")) group = groups[line.slice(3)] || "";
    if (!line.startsWith("### ")) continue;
    const heading = line.match(/^### \d+\. (.+)$/);
    if (!heading || !group) return [];
    let end = i + 1;
    while (end < lines.length && !lines[end].startsWith("##")) end++;
    const fields = lines.slice(i + 1, end).join("\n");
    const risks = Array.from(fields.matchAll(/^- 风险核实（([^）]+)）/gm), m => m[1]).join("、");
    const cost = fields.match(/^- 月度成本：(未知|[\d.]+ 元)$/m);
    const score = fields.match(/^- 排序分：([\d.]+)$/m);
    if (!cost || (group === "pass" && !score && !fields.includes("- 资料不足"))) return [];
    rows.push({
      title: heading[1], group, risks, score: score?.[1] || "—",
      cost: cost[1] === "未知" ? null : parseFloat(cost[1]),
    });
  }
  return rows;
});

const rendered = computed(() => renderMarkdown(report.value?.content || ""));

function printPage() {
  window.print();
}

function download() {
  const blob = new Blob([report.value.content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${report.value.title || "选房报告"}.md`;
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
