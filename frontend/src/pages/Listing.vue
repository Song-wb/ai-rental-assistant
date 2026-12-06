<template>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="listing">
    <router-link class="textish" :to="`/p/${listing.project_id}`">返回比较</router-link>
    <div class="project-head">
      <div>
        <h1>{{ listing.title }}</h1>
        <p class="meta">资料版本 {{ listing.revision }} · {{ listing.source_url || "没有来源链接" }}</p>
      </div>
      <button class="primary" :disabled="busy" @click="analyze">整理这份资料</button>
    </div>
    <div v-if="listing.ai.mode === 'sample'" class="banner">样例分析不会把图片解释成事实。采光、漏水和房东身份都需要现场核实。</div>
    <p v-if="listing.analysis?.status === 'failed'" class="error">分析失败：{{ listing.analysis.error_message }} 手工确认的字段和已有报告都还在。</p>
    <p v-if="listing.analysis?.status === 'stale'" class="note">上次分析开始后资料有改动，那次结果没有覆盖当前版本。</p>
    <div class="listing-layout">
      <section class="panel">
        <h2>原文</h2>
        <pre class="small" style="white-space: pre-wrap">{{ listing.text || "还没有原文。" }}</pre>
        <div class="images" v-if="listing.images.length">
          <img v-for="image in listing.images" :key="image.id" :src="image.url" alt="房源图片" />
        </div>
        <label style="margin-top: 16px">补充图片<input type="file" accept="image/jpeg,image/png,image/webp" @change="upload" /></label>
      </section>
      <section class="panel">
        <h2>有效字段</h2>
        <p class="small">已确认优先。没有确认时，只用当前版本里一致的来源陈述。冲突和模型推测不进入分数。</p>
        <form @submit.prevent="confirm">
          <div v-for="field in editable" :key="field.field">
            <label>
              {{ field.label }}
              <span v-if="field.status" class="tag" :class="field.status === 'user_confirmed' ? '' : 'claim'">{{ statusLabel[field.status] }}</span>
              <input v-if="field.kind === 'text'" v-model="draft[field.field]" :placeholder="field.value === null ? '未知' : ''" />
              <select v-else v-model="draft[field.field]">
                <option value="">未知</option>
                <option value="true">是</option>
                <option value="false">否</option>
              </select>
            </label>
            <p v-if="field.excerpt" class="small">摘录：{{ field.excerpt }}</p>
          </div>
          <button class="primary" :disabled="busy">保存我确认的修改</button>
        </form>
      </section>
    </div>
    <section class="panel" style="margin-top: 22px" v-if="listing.score">
      <h2>这套房现在的判断</h2>
      <p>{{ groupLabel[listing.score.group] }} · 月度成本 {{ money(listing.score.monthly_cost) }}</p>
      <p v-for="item in listing.score.hard" :key="item.key" class="small">{{ item.label }}：{{ item.detail }}</p>
    </section>
    <section class="panel" style="margin-top: 22px">
      <h2>疑点</h2>
      <p v-if="!listing.findings.length" class="small">当前版本还没有疑点。可以先整理资料。</p>
      <article v-for="item in listing.findings" :key="item.id" class="finding">
        <strong>{{ item.observation }}</strong>
        <p>{{ item.limitation }}</p>
        <p class="small">要问：{{ item.question }}</p>
        <p class="small">看房时：{{ item.action }}</p>
      </article>
    </section>
    <section class="panel" style="margin-top: 22px">
      <h2>看房清单</h2>
      <p class="small">勾选清单不会自动改分数。如果核实出新的月费，请在上面的字段里确认。</p>
      <article v-for="item in listing.checklist" :key="item.id" class="finding">
        <strong>{{ item.action }}</strong>
        <div class="row" style="margin-top: 8px">
          <select v-model="item.result_status" style="max-width: 220px">
            <option v-for="(label, key) in checkLabel" :key="key" :value="key">{{ label }}</option>
          </select>
          <input v-model="item.note" placeholder="现场备注" />
          <button class="ghost" @click="saveCheck(item)">保存</button>
        </div>
      </article>
    </section>
  </template>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { api, checkLabel, groupLabel, money, statusLabel } from "../api";

const route = useRoute();
const listing = ref<any>(null);
const error = ref("");
const busy = ref(false);
const draft = reactive<Record<string, string>>({});

const editable = computed(() => {
  const fields = listing.value?.fields || [];
  return fields.filter((field: any) =>
    ["rent", "monthly_fees", "deposit", "location", "area", "commute_minutes", "elevator", "pets"].includes(field.field),
  ).map((field: any) => ({
    ...field,
    kind: field.field === "elevator" || field.field === "pets" ? "bool" : "text",
  }));
});

function syncDraft() {
  for (const field of editable.value) {
    if (field.value === true) draft[field.field] = "true";
    else if (field.value === false) draft[field.field] = "false";
    else if (field.value === null || field.value === undefined) draft[field.field] = "";
    else draft[field.field] = String(field.value);
  }
}

async function load() {
  listing.value = await api<any>("/api/v1/listings/" + route.params.id);
  syncDraft();
}

async function analyze() {
  error.value = "";
  busy.value = true;
  try {
    const job = await api<any>("/api/v1/listings/" + route.params.id + "/analysis-jobs", { method: "POST" });
    let current = job;
    for (let i = 0; i < 40 && (current.status === "queued" || current.status === "running"); i += 1) {
      await new Promise((resolve) => setTimeout(resolve, 500));
      current = await api<any>("/api/v1/analysis-jobs/" + job.id);
    }
    await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function confirm() {
  error.value = "";
  busy.value = true;
  const confirmBody: Record<string, unknown> = {};
  for (const field of editable.value) {
    const raw = draft[field.field];
    const original = field.value === true ? "true" : field.value === false ? "false" : field.value == null ? "" : String(field.value);
    if (raw === original || raw === "") continue;
    if (field.kind === "bool") confirmBody[field.field] = raw === "true";
    else if (["rent", "monthly_fees", "deposit", "area", "commute_minutes"].includes(field.field)) confirmBody[field.field] = Number(raw);
    else confirmBody[field.field] = raw;
  }
  try {
    await api("/api/v1/listings/" + route.params.id, {
      method: "PATCH",
      body: JSON.stringify({ expected_revision: listing.value.revision, confirm: confirmBody }),
    });
    await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function upload(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  error.value = "";
  busy.value = true;
  const body = new FormData();
  body.append("file", file);
  try {
    await api("/api/v1/listings/" + route.params.id + "/sources", { method: "POST", body });
    await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
    input.value = "";
  }
}

async function saveCheck(item: any) {
  error.value = "";
  try {
    await api("/api/v1/checklist-items/" + item.id, {
      method: "PATCH",
      body: JSON.stringify({ result_status: item.result_status, note: item.note }),
    });
  } catch (err: any) {
    error.value = err.message;
  }
}

onMounted(() => load().catch((err) => (error.value = err.message)));
</script>
