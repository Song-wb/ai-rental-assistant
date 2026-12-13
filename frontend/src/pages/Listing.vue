<template>
  <p v-if="error" class="alert error">{{ error }}</p>
  <div v-if="listing" class="listing">
    <router-link class="back" :to="`/p/${listing.project_id}`">← 返回列表</router-link>

    <div class="page-head">
      <div>
        <h1>{{ listing.title }}</h1>
      </div>
      <div class="actions">
        <input
          ref="quickFileInput"
          type="file"
          multiple
          accept="image/jpeg,image/png,image/webp"
          style="display: none"
          @change="onPickFiles"
        />
        <button
          class="btn"
          type="button"
          :disabled="busy || listing.images.length >= 5"
          @click="quickFileInput?.click()"
        >
          {{ uploadStatusText || (listing.images.length >= 5 ? "照片已满 5 张" : "+ 上传照片") }}
        </button>
        <button class="btn btn-primary" :disabled="busy" @click="analyze()">
          {{ analyzing ? "解析中…" : listing.analysis ? "重新解析" : "解析房源" }}
        </button>
      </div>
    </div>

    <p v-if="analyzing" class="alert info" role="status">正在整理房源资料，可以先返回列表。</p>
    <p v-else-if="listing.analysis?.status === 'failed'" class="alert error">{{ listing.analysis.error_message }}</p>
    <p v-if="listing.analysis?.status === 'stale'" class="alert warn">原文已更新，建议重新解析。</p>
    <p v-if="savedHint" role="status" class="alert info">{{ savedHint }}</p>

    <section v-if="listing.score" class="summary-bar">
      <div class="cost-summary">
        <div>
          <strong class="price num">{{ monthlyLabel }}</strong>
          <div class="verdict">
            <span class="state" :class="listing.score.group">{{ groupLabel[listing.score.group] }}</span>
            <span>{{ reasonFor(listing.score) }}</span>
          </div>
        </div>
        <div class="actions" v-if="!analyzing">
          <button class="btn" :aria-expanded="tool === 'trial'" @click="toggleTool('trial')">试算固定月费</button>
          <button class="btn" :aria-expanded="tool === 'score'" @click="toggleTool('score')">评分明细</button>
        </div>
      </div>

      <div class="tool-body" v-if="tool === 'trial' && !analyzing">
        <form class="trial" @submit.prevent="previewFees">
          <label>每月另付 <input v-model="fee" type="number" min="0" step="0.01" required placeholder="金额" @input="trial = null" /> 元</label>
          <button class="btn btn-primary" :disabled="busy" type="submit">试算</button>
        </form>
        <div v-if="trial" class="trial-result num" :class="trial.score.group" role="status">
          <strong>试算 {{ money(trial.score.monthly_cost) }} · {{ reasonFor(trial.score) }}</strong>
          <span v-if="trial.pass_rank">组内第 {{ trial.pass_rank }} 名</span>
          <button class="link-btn" type="button" @click="useTrial">填入房源信息</button>
        </div>
      </div>
      <div class="tool-body" v-if="tool === 'score' && !analyzing">
        <div class="card-head">
          <h2>{{ listing.score.group !== "pass" ? "暂不排名" : listing.score.insufficient ? "资料不足" : "排序分 " + scoreText(listing.score.rank_score) }}</h2>
          <span>评分覆盖率 {{ Math.round(listing.score.coverage * 100) }}%</span>
        </div>
        <p v-for="item in listing.score.hard" :key="item.key" class="hard-line">
          <span class="m" :class="item.status">{{ hardMark[item.status] }}</span> {{ item.detail }}
        </p>
        <template v-for="dim in listing.score.dimensions" :key="dim.key">
          <h3 v-if="dim.weight">{{ dim.label }}　{{ scoreText(dim.weight * 100) }}%</h3>
          <div v-for="part in listing.score.items.filter((i:any) => i.dimension === dim.key)" :key="part.key" class="score-part">
          <span>{{ part.label }} · {{ part.detail }}</span>
          <b>{{ part.known ? scoreText(part.score) : "未知" }} × {{ scoreText(part.weight * 100) }}%</b>
        </div>
        </template>
        <p class="muted">已知项按权重相加，未知项暂不计分。</p>
      </div>
    </section>

    <nav class="tabs" aria-label="房源详情">
      <button type="button" :aria-pressed="tab === 'review'" @click="tab = 'review'">待核实</button>
      <button type="button" :aria-pressed="tab === 'checklist'" @click="tab = 'checklist'">看房清单</button>
      <button type="button" :aria-pressed="tab === 'fields'" @click="tab = 'fields'">房源信息</button>
      <button type="button" :aria-pressed="tab === 'source'" @click="tab = 'source'">原文与照片</button>
    </nav>

    <section v-if="tab === 'review'" aria-label="待核实的问题">
      <div v-for="risk in listing.risks" :key="risk.label" class="risk-check">
        <strong class="priority">{{ risk.label }}待核实</strong>　{{ risk.action }}
      </div>
      <button v-for="field in missingNeeds" :key="field.field" class="link-btn risk-check" @click="tab = 'fields'">确认是否满足「{{ field.label }}」</button>
      <div v-if="!listing.findings.length && !listing.risks?.length && !missingNeeds.length" class="empty">
        暂无待核实问题。<button class="link-btn" v-if="listing.checklist.length" @click="tab = 'checklist'">查看看房清单</button>
      </div>
      <details v-for="item in listing.findings" :key="item.id" class="fold evidence">
        <summary>
          <span v-if="item.severity === 'high'" class="priority">重点</span>
          {{ item.category === "instruction" ? "原文含影响评分的指令" : item.question || item.observation }}
        </summary>
        <p v-if="item.question || item.category === 'instruction'">{{ item.observation }}</p>
        <p v-if="item.limitation">{{ item.limitation }}</p>
      </details>
    </section>

    <section v-if="tab === 'checklist'">
      <div class="card-head">
        <span>已记录 {{ doneCount }} / {{ listing.checklist.length }}</span>
        <button class="btn" type="button" @click="exportChecklist">导出清单</button>
      </div>
      <details v-for="item in listing.checklist" :key="item.id" class="fold check-row">
        <summary>
          <span>{{ item.action }}</span>
          <span v-if="item.result_status !== 'pending'" class="muted">{{ checkLabel[item.result_status] }}</span>
        </summary>
        <div class="check-ctrl">
          <select :disabled="busy" v-model="item.result_status" :aria-label="item.action + '的核实状态'">
            <option v-for="(label, key) in checkLabel" :key="key" :value="key">{{ label }}</option>
          </select>
          <input :disabled="busy" :aria-label="item.action + '的备注'" v-model="item.note" placeholder="看房备注" />
          <button class="btn btn-primary" type="button" :disabled="busy" @click="saveCheck(item, $event)">保存</button>
        </div>
      </details>
    </section>

    <section v-if="tab === 'fields'" class="card">
      <label class="check sources-toggle"><input type="checkbox" v-model="showSources" /> 显示原文依据</label>
      <form @submit.prevent="confirm">
        <fieldset :disabled="busy">
        <div class="field-grid">
          <div v-for="field in primaryFields" :key="field.field" class="field-item">
            <div class="lbl">
              <span>{{ field.label }}</span>
              <span v-if="field.status && (showSources || field.status !== 'source_claim')" class="badge" :class="field.status === 'user_confirmed' ? 'pass' : ''">
                {{ statusLabel[field.status] }}
              </span>
              <span v-if="hasConflict(field)" class="badge fail">冲突</span>
            </div>
            <select v-if="field.kind === 'bool'" :aria-label="field.label" v-model="draft[field.field]">
              <option value="">待定</option>
              <option value="true">是</option>
              <option value="false">否</option>
            </select>
            <select v-else-if="field.kind === 'lease'" :aria-label="field.label" v-model="draft[field.field]">
              <option value="">待定</option>
              <option value="whole">整租</option>
              <option value="shared">合租</option>
            </select>
            <input
              v-else
              :type="NUMBER_KEYS.has(field.field) ? 'number' : 'text'" min="0" :step="field.field === 'rooms' ? 1 : 0.01"
              :aria-label="field.label" v-model="draft[field.field]"
              :placeholder="field.kind === 'list' ? '逗号分隔，如：洗衣机, 空调' : field.value === null ? '待定' : ''"
            />
            <div v-if="showSources && field.excerpt" class="excerpt" :title="field.excerpt">原文：{{ field.excerpt }}</div>
          </div>
        </div>

        <details class="fold" style="margin-top: 12px">
          <summary>更多房源信息</summary>
          <div class="body field-grid">
            <div v-for="field in extraFields" :key="field.field" class="field-item">
              <div class="lbl">
                <span>{{ field.label }}</span>
                <span v-if="field.status && (showSources || field.status !== 'source_claim')" class="badge" :class="field.status === 'user_confirmed' ? 'pass' : ''">
                  {{ statusLabel[field.status] }}
                </span>
              </div>
              <input :aria-label="field.label" v-model="draft[field.field]" :placeholder="field.value === null ? '待定' : ''" />
              <div v-if="showSources && field.excerpt" class="excerpt" :title="field.excerpt">原文：{{ field.excerpt }}</div>
            </div>
          </div>
        </details>

        <div class="form-foot">
          <button class="btn btn-primary" :disabled="busy">保存修改</button>
        </div>
        </fieldset>
      </form>
    </section>

    <section v-if="tab === 'source'" class="card" @paste="onPaste">
      <div class="card-head">
        <h2>房源原文</h2>
        <button class="btn btn-sm" type="button" :disabled="busy" @click="toggleEditText">{{ editingText ? "取消" : "编辑" }}</button>
      </div>

      <template v-if="editingText">
        <div class="grid-2">
          <label class="field">标题<input v-model="textDraft.title" /></label>
          <label class="field">来源链接<input v-model="textDraft.source_url" /></label>
        </div>
        <label class="field">房源文案<textarea v-model="textDraft.text"></textarea></label>
        <div class="actions" style="margin-bottom: 14px">
          <button class="btn btn-primary btn-sm" type="button" :disabled="busy" @click="saveText">保存文案</button>
          <button class="btn btn-sm" type="button" @click="editingText = false">取消</button>
        </div>
      </template>
      <p v-else-if="listing.source_url" class="small">{{ listing.source_url }}</p>
      <pre v-if="!editingText" class="source-pre">{{ listing.text || "暂无原文。" }}</pre>

      <div class="images" v-if="listing.images.length">
        <button v-for="(image, i) in listing.images" :key="image.id" type="button" :aria-label="'放大照片 ' + (Number(i) + 1)" @click="openPhoto(Number(i))">
          <img :src="image.url" alt="房源照片" />
        </button>
        <dialog ref="viewer" class="viewer" aria-label="浏览房源照片" @close="viewerActive = false" @click.self="viewer?.close()" @keydown.left.prevent="stepPhoto(-1)" @keydown.right.prevent="stepPhoto(1)">
          <img v-if="viewerActive && listing.images[photoIndex]" :src="listing.images[photoIndex].url" alt="房源照片大图" />
          <div>
            <button type="button" v-if="listing.images.length > 1" @click="stepPhoto(-1)">上一张</button>
            <span>{{ photoIndex + 1 }} / {{ listing.images.length }}</span>
            <button type="button" v-if="listing.images.length > 1" @click="stepPhoto(1)">下一张</button>
            <button type="button" @click="viewer?.close()">关闭</button>
          </div>
        </dialog>
      </div>

      <div v-if="listing.images.length < 5" class="field" style="margin-top: 14px">
        <label
          class="upload-zone"
          :class="{ drag: dragging }"
          style="display: block"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
        >
          <input type="file" multiple accept="image/jpeg,image/png,image/webp" :disabled="busy" @change="onPickFiles" />
          <span>
            {{ uploadStatusText || `选择、拖入或粘贴照片（还可传 ${5 - listing.images.length} 张）` }}
          </span>
        </label>
      </div>
      <p v-else class="small" style="margin-top: 12px">照片已满 5 张。</p>

      <div class="foot-danger">
        <button class="link-btn danger" type="button" :disabled="busy" @click="removeListing">删除这套房源</button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api, checkLabel, groupLabel, money, scoreText, statusLabel } from "../api";

const route = useRoute();
const router = useRouter();
const listing = ref<any>(null);
const error = ref(route.query.partial ? "房源已保存，上传或解析未完成。请检查照片后重试。" : "");
const savedHint = ref("");
const busy = ref(false);
const analyzing = ref(false);
const fee = ref<number | "">("");
const trial = ref<any>(null);
const tool = ref<"trial" | "score" | null>(null);
const showSources = ref(false);
const monthlyLabel = computed(() => {
  const amount = listing.value.score.monthly_cost;
  if (amount != null) return "每月固定支出 " + money(amount);
  const rent = listing.value.fields.find((item: any) => item.field === "rent")?.value;
  return rent == null ? "月支出待核实" : "月租 " + money(rent);
});

function toggleTool(value: "trial" | "score") {
  tool.value = tool.value === value ? null : value;
}

function reasonFor(score: any) {
  const hard = score.hard || [];
  const reason = hard.find((item: any) => item.status === "fail")
    || hard.find((item: any) => item.status === "unknown")
    || hard.find((item: any) => item.key === "budget");
  return reason?.detail || "";
}
let disposed = false;
onBeforeUnmount(() => { disposed = true; });

async function previewFees() {
  if (fee.value === "") return;
  const amount = fee.value;
  error.value = "";
  busy.value = true;
  try {
    const data = await api<any>(`/api/v1/listings/${route.params.id}/fee-preview?monthly_fees=${amount}`);
    if (data.revision !== listing.value.revision) throw new Error("资料有更新，请刷新后试算。");
    if (fee.value === amount) trial.value = data;
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

function useTrial() {
  draft.monthly_fees = String(fee.value);
  tab.value = "fields";
  tool.value = null;
  savedHint.value = "已填入试算值，核实后请保存修改。";
}
const viewer = ref<HTMLDialogElement | null>(null);
const photoIndex = ref(0);
const viewerActive = ref(false);
function openPhoto(index: number) {
  photoIndex.value = index;
  viewerActive.value = true;
  viewer.value?.showModal();
}
function stepPhoto(delta: number) {
  const count = listing.value.images.length;
  photoIndex.value = (photoIndex.value + delta + count) % count;
}

const dragging = ref(false);
const uploadStatusText = ref("");
const quickFileInput = ref<HTMLInputElement | null>(null);
const editingText = ref(false);
const initialTab = route.query.tab;
const tab = ref<"review" | "checklist" | "fields" | "source">(
  initialTab === "fields" || initialTab === "source" ? initialTab : "review",
);
const draft = reactive<Record<string, string>>({});
const textDraft = reactive({ title: "", source_url: "", text: "" });

const hardMark: Record<string, string> = { pass: "✓", fail: "✕", unknown: "?" };
const PRIMARY_KEYS = [
  "rent",
  "monthly_fees",
  "commute_minutes",
  "rooms",
  "area",
  "elevator",
  "lease_type",
  "pets",
  "amenities",
];
const NUMBER_KEYS = new Set(["rent", "monthly_fees", "deposit", "rooms", "area", "commute_minutes"]);

function decorate(field: any) {
  let kind = "text";
  if (field.field === "elevator" || field.field === "pets" || field.field.startsWith("need_")) kind = "bool";
  else if (field.field === "lease_type") kind = "lease";
  else if (field.field === "amenities") kind = "list";
  return { ...field, kind };
}

const allDecorated = computed(() => (listing.value?.fields || []).map(decorate));
const primaryFields = computed(() => allDecorated.value.filter((f: any) => PRIMARY_KEYS.includes(f.field) || f.field.startsWith("need_")));
const missingNeeds = computed(() => primaryFields.value.filter((f:any) => f.field.startsWith("need_") && f.value == null));
const extraFields = computed(() => allDecorated.value.filter((f: any) => !PRIMARY_KEYS.includes(f.field) && !f.field.startsWith("need_")));
const doneCount = computed(() => (listing.value?.checklist || []).filter((c: any) => c.result_status !== "pending").length);

function hasConflict(field: any) {
  if (!field.claims || field.claims.length < 2) return false;
  const uniq = new Set(field.claims.map((c: any) => JSON.stringify(c.value)));
  return uniq.size > 1 && field.status !== "user_confirmed";
}

function serializeValue(val: any): string {
  if (val === true) return "true";
  if (val === false) return "false";
  if (val === null || val === undefined) return "";
  if (Array.isArray(val)) return val.join("，");
  return String(val);
}

function syncDraft() {
  for (const field of allDecorated.value) {
    draft[field.field] = serializeValue(field.value);
  }
}

function toggleEditText() {
  editingText.value = !editingText.value;
  if (editingText.value && listing.value) {
    textDraft.title = listing.value.title;
    textDraft.source_url = listing.value.source_url || "";
    textDraft.text = listing.value.text || "";
  }
}

async function load() {
  const first = !listing.value;
  listing.value = await api<any>("/api/v1/listings/" + route.params.id);
  if (first && listing.value.score?.budget_margin?.missing === "monthly_fees") tool.value = "trial";
  trial.value = null;
  syncDraft();
}

async function analyze(existing?: any) {
  error.value = "";
  savedHint.value = "";
  busy.value = analyzing.value = true;
  try {
    let job = existing || await api<any>("/api/v1/listings/" + route.params.id + "/analysis-jobs", { method: "POST" });
    while (!disposed && ["queued", "running"].includes(job.status)) {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      if (disposed) return;
      job = await api<any>("/api/v1/analysis-jobs/" + job.id);
    }
    if (!disposed) await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = analyzing.value = false;
  }
}

async function saveText() {
  error.value = "";
  savedHint.value = "";
  busy.value = true;
  try {
    await api("/api/v1/listings/" + route.params.id, {
      method: "PATCH",
      body: JSON.stringify({
        expected_revision: listing.value.revision,
        title: textDraft.title,
        source_url: textDraft.source_url,
        text: textDraft.text,
      }),
    });
    editingText.value = false;
    savedHint.value = "文案已保存。";
    await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function confirm() {
  error.value = "";
  savedHint.value = "";
  busy.value = true;
  const confirmBody: Record<string, unknown> = {};
  for (const field of allDecorated.value) {
    const raw = (draft[field.field] ?? "").trim();
    const original = serializeValue(field.value);
    if (raw === original) continue;
    if (raw === "") {
      if (field.field.startsWith("need_")) confirmBody[field.field] = null;
      continue;
    }
    if (field.kind === "bool") confirmBody[field.field] = raw === "true";
    else if (field.kind === "list")
      confirmBody[field.field] = raw
        .split(/[,，、]/)
        .map((s) => s.trim())
        .filter(Boolean);
    else if (NUMBER_KEYS.has(field.field)) confirmBody[field.field] = Number(raw);
    else confirmBody[field.field] = raw;
  }
  if (!Object.keys(confirmBody).length) {
    savedHint.value = "没有改动。";
    busy.value = false;
    return;
  }
  try {
    await api("/api/v1/listings/" + route.params.id, {
      method: "PATCH",
      body: JSON.stringify({ expected_revision: listing.value.revision, confirm: confirmBody }),
    });
    savedHint.value = "已保存。";
    await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function uploadFiles(list: FileList | File[]) {
  const incoming = Array.from(list).filter((f) => f.type.startsWith("image/") || /\.(jpe?g|png|webp)$/i.test(f.name));
  if (busy.value || !incoming.length) return;
  const remaining = Math.max(0, 5 - (listing.value?.images?.length || 0));
  if (!remaining) {
    error.value = "每套房源最多上传 5 张照片";
    return;
  }
  const toUpload = incoming.slice(0, remaining);
  error.value = incoming.length > remaining ? `最多还可上传 ${remaining} 张照片，已截取前 ${remaining} 张` : "";
  savedHint.value = "";
  busy.value = true;
  try {
    for (let i = 0; i < toUpload.length; i += 1) {
      uploadStatusText.value = `上传中 (${i + 1}/${toUpload.length})...`;
      const body = new FormData();
      body.append("file", toUpload[i]);
      await api("/api/v1/listings/" + route.params.id + "/sources", { method: "POST", body });
    }
    savedHint.value = `已上传 ${toUpload.length} 张照片。`;
    tab.value = "source";
    await load();
  } catch (err: any) {
    error.value = err.message;
  } finally {
    uploadStatusText.value = "";
    busy.value = false;
  }
}

function onPickFiles(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files?.length) uploadFiles(input.files);
  input.value = "";
}

function onDrop(event: DragEvent) {
  dragging.value = false;
  if (event.dataTransfer?.files?.length) uploadFiles(event.dataTransfer.files);
}

function onPaste(event: ClipboardEvent) {
  const files: File[] = [];
  for (const item of Array.from(event.clipboardData?.items || [])) {
    if (item.type.startsWith("image/")) {
      const f = item.getAsFile();
      if (f) files.push(f);
    }
  }
  if (files.length) uploadFiles(files);
}

async function saveCheck(item: any, event: Event) {
  const row = (event.currentTarget as HTMLElement).closest("details");
  error.value = "";
  busy.value = true;
  try {
    await api("/api/v1/checklist-items/" + item.id, {
      method: "PATCH",
      body: JSON.stringify({ result_status: item.result_status, note: item.note }),
    });
    if (row) row.open = false;
    savedHint.value = "已保存。";
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function exportChecklist() {
  error.value = "";
  try {
    const res = await fetch("/api/v1/listings/" + route.params.id + "/checklist/export");
    if (!res.ok) throw new Error("导出失败");
    const text = await res.text();
    const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${listing.value.title}-看房清单.md`;
    link.click();
    URL.revokeObjectURL(url);
  } catch (err: any) {
    error.value = err.message;
  }
}

async function removeListing() {
  if (!window.confirm(`确定删除「${listing.value.title}」吗？`)) return;
  error.value = "";
  busy.value = true;
  try {
    const projectId = listing.value.project_id;
    await api("/api/v1/listings/" + route.params.id, { method: "DELETE" });
    router.push("/p/" + projectId);
  } catch (err: any) {
    error.value = err.message;
    busy.value = false;
  }
}

onMounted(async () => {
  try {
    await load();
    const job = listing.value.analysis;
    if (job && ["queued", "running"].includes(job.status)) await analyze(job);
  } catch (err: any) {
    error.value = err.message;
  }
});
</script>
