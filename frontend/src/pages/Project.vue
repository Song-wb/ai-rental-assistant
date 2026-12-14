<template>
  <p v-if="error && !panel" role="alert" class="alert error">{{ error }}</p>
  <p v-if="!board && !error" role="status" class="muted">正在加载房源…</p>
  <section v-if="board" class="board">
    <header class="page-head">
      <h1 :title="board.project.name">{{ projectTitle(board.project.name) }}</h1>
      <div v-if="totalListings || !board.preference" class="actions project-actions">
        <button v-if="totalListings" type="button" class="btn" :disabled="busy" @click="openPanel('visit')">看房后补录</button>
        <button v-if="board.preference && totalListings" class="btn" :disabled="busy" @click="openPanel('report')"><Icon name="report" :size="18" />生成报告</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="openPanel('add')"><Icon name="plus" />添加房源</button>
      </div>
    </header>

    <div class="board-tools" v-if="board.preference || totalListings">
      <div v-if="board.preference" class="seg" role="group" aria-label="排序偏好">
        <button v-for="option in presets" :key="option.id" type="button"
          :disabled="busy" :aria-pressed="activePreset === option.id"
          @click="applyPreset(option.weights)">{{ option.title }}</button>
      </div>
      <button class="filter-trigger" :disabled="busy" @click="openPanel('filters')" aria-label="调整选房条件">
        <Icon name="adjust" :size="19" />
        <template v-if="board.preference">
          <span class="limits">预算 {{ money(board.preference.budget) }} · 通勤 {{ board.preference.commute_limit_minutes }} 分钟{{ board.preference.commute_hard ? "以内" : "" }}</span>
          <span class="short">条件</span>
        </template>
        <span v-else>设置选房条件</span>
      </button>
    </div>

    <p class="sr-only" role="status">{{ shift }}</p>
    <div v-if="!totalListings" class="start-project">
      <div>
        <h2>{{ board.preference ? "添加第一套房源" : "先定下选房条件" }}</h2>
        <p>{{ board.preference ? "粘贴房源描述或上传照片，开始比较。" : "设置月预算和通勤时间，筛选合适的房源。" }}</p>
        <button class="btn" :class="{ 'btn-primary': board.preference }" :disabled="busy" @click="openPanel(board.preference ? 'add' : 'filters')">
          <Icon :name="board.preference ? 'plus' : 'adjust'" />{{ board.preference ? "添加房源" : "设置选房条件" }}
        </button>
      </div>
    </div>
    <div v-else class="table-surface">
      <table class="board-table" aria-label="房源对比">
        <thead><tr><th>房源</th><th>每月固定支出</th><th>单程通勤</th><th>排序分</th><th>状态</th></tr></thead>
        <tbody v-for="key in visibleGroups" :key="key" :class="['group-block', key]">
          <tr v-for="card in board.groups[key]" :key="card.id" class="row-item">
            <th scope="row">
              <router-link class="row-main" :title="[card.location, issueNote(card)].filter(Boolean).join(' · ') || card.title" :to="'/l/' + card.id">
                <strong>{{ card.title }}</strong>
                <span v-if="card.area" class="row-area">{{ card.area }} ㎡</span>
                <span v-if="card.risks?.length" class="risk-line">需核实{{ card.risks.map((r:any) => r.label).join("、") }}</span>
              </router-link>
            </th>
            <td class="cost-col">{{ card.score?.monthly_cost != null ? money(card.score.monthly_cost) : card.rent != null ? "月租 " + money(card.rent) : "待定" }}</td>
            <td class="commute-col"><span class="short">通勤 </span>{{ card.commute_minutes == null ? "待确认" : card.commute_minutes + " 分钟" }}</td>
            <td class="score-col" :class="{ unranked: key !== 'pass' || card.score?.insufficient }">
              <span v-if="key === 'pass' && !card.score?.insufficient" class="rank">
                <span class="rank-track" aria-hidden="true"><span :style="{ width: card.score.rank_score + '%' }"></span></span>
                <b>{{ scoreText(card.score.rank_score) }}<span class="short"> 分</span></b>
              </span>
              <span v-else>—</span>
            </td>
            <td class="state-col">
              <span class="state" :class="key" :title="issueNote(card)">
                <Icon :name="key === 'pass' ? 'check' : key === 'fail' ? 'minus' : 'clock'" :size="17" />
                {{ statusText(card, key) }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="visitResult || board.comparison" class="comparison-note" role="status">
        <Icon name="compare" />{{ visitResult || board.comparison }}
        <button v-if="visitResult && board.comparison" type="button" class="link-btn after-visit" @click="visitResult = ''">查看对比</button>
      </p>
    </div>
    <div class="extras">
      <details v-if="board.reports.length" class="reports-section fold">
        <summary>历史报告（{{ board.reports.length }}）</summary>
        <div class="list-card">
          <router-link v-for="item in board.reports" :key="item.id" class="list-row" :to="`/r/${item.id}`">
            <span>
              <strong>{{ item.title }}</strong>
              <span class="meta">{{ formatTime(item.created_at) }}</span>
            </span>
            <span class="muted">查看 →</span>
          </router-link>
        </div>
      </details>
      <details v-if="board.telemetry" class="fold">
        <summary>项目统计</summary>
        <div class="stats-drawer num">
          <span>评分覆盖率<b>{{ board.telemetry.avg_coverage_pct }}%</b></span>
          <span>看房进度<b>{{ board.telemetry.quality.checklist_done }}/{{ board.telemetry.quality.checklist_total }}</b></span>
          <span>引文匹配<b>{{ board.telemetry.quality.verified_citations }}/{{ board.telemetry.quality.total_source_claims }}</b></span>
          <span>解析完成<b>{{ board.telemetry.jobs.completed }}/{{ board.telemetry.jobs.total }}</b></span>
          <span>估算费用<b>¥{{ board.telemetry.tokens.estimated_cost_cny.toFixed(4) }}</b>（{{ board.telemetry.tokens.total_tokens }} tokens）</span>
        </div>
      </details>
    </div>

    <VisitPanel v-if="panel === 'visit'" :cards="visibleGroups.flatMap(key => board.groups[key])"
      @close="closePanel" @saved="refreshAfterVisit" />

    <Panel v-if="panel === 'add'" title="添加房源" :busy="busy" :error="error" @close="closePanel">
      <form class="add-form" ref="addForm" @submit.prevent="addListing(false)" @paste="onPaste">
        <div class="grid-2">
          <label class="field">标题<input v-model.trim="draft.title" required placeholder="例如：学校南门两居" /></label>
          <label class="field">来源链接（选填）<input v-model="draft.source_url" placeholder="https://..." /></label>
        </div>
        <label class="field">房源描述<textarea v-model="draft.text" placeholder="粘贴中介发来的文案或聊天记录"></textarea></label>
        <div class="field">
          <label
            class="upload-zone"
            :class="{ drag: dragging }"
            style="display: block"
            @dragover.prevent="dragging = true"
            @dragleave.prevent="dragging = false"
            @drop.prevent="onDrop"
          >
            <input type="file" multiple accept="image/jpeg,image/png,image/webp" @change="onPickFiles" />
            <Icon name="photo" :size="24" /><span>选择、拖入或粘贴照片　{{ draftFiles.length }}/5</span>
          </label>
          <div v-if="draftFiles.length" class="thumb-grid">
            <div v-for="(item, idx) in draftFiles" :key="item.url" class="thumb">
              <img :src="item.url" :alt="item.file.name" />
              <button class="thumb-remove" type="button" aria-label="移除照片" @click="removeDraftFile(idx)">×</button>
            </div>
          </div>
        </div>
        <div class="form-foot">
          <button class="btn btn-sm" type="submit" :disabled="busy">{{ busy ? "保存中…" : "仅保存" }}</button>
          <button class="btn btn-primary btn-sm" type="button" :disabled="busy" @click="submitAnalysis">
            {{ busy ? saveStatusText || "处理中..." : "保存并解析" }}
          </button>
        </div>
      </form>
    </Panel>

    <Panel v-if="panel === 'filters'" title="选房条件" :busy="busy" :error="error" @close="closePanel">
      <form class="preferences" @submit.prevent="save">
        <fieldset :disabled="busy">
          <div class="grid-2">
            <label class="field">月预算（元）<input v-model.number="form.budget" type="number" step="0.01" required min="1" /></label>
            <label class="field">通勤（分钟）<input required v-model.number="form.commute_limit_minutes" type="number" min="1" /></label>
          </div>

          <label class="check limit"><input type="checkbox" v-model="form.commute_hard" /> 单程通勤不能超时</label>
          <details class="fold">
            <summary>户型、设施与养宠</summary>
            <div class="body">
              <div class="grid-2">
                <label class="field">最少房间<input v-model="form.min_rooms" type="number" min="1" placeholder="不限" /></label>
                <label class="field">最少面积（㎡）<input v-model="form.min_area" type="number" min="1" placeholder="不限" /></label>
              </div>
              <label class="field">
                租赁方式
                <select v-model="form.lease_type">
                  <option value="either">不限</option>
                  <option value="whole">整租</option>
                  <option value="shared">合租</option>
                </select>
              </label>
              <label v-if="form.lease_type !== 'either'" class="check indent">
                <input v-model="form.lease_hard" type="checkbox" /> 必须满足
              </label>
              <label class="check"><input v-model="form.elevator_preferred" type="checkbox" /> 需要电梯</label>
              <label v-if="form.elevator_preferred" class="check indent"><input v-model="form.elevator_hard" type="checkbox" /> 必须有电梯</label>
              <label class="check"><input v-model="form.pets_required" type="checkbox" /> 允许养宠</label>
              <label v-if="form.pets_required" class="check indent">
                <input v-model="form.pets_hard" type="checkbox" /> 必须满足
              </label>
              <label class="field" style="margin-top: 8px">家电设施<input v-model="amenityText" placeholder="洗衣机, 空调" /></label>
            </div>
          </details>

          <details class="fold" ref="needsPanel">
            <summary>周边、环境与特殊需求{{ form.needs.length ? "（" + form.needs.length + "）" : "" }}</summary>
            <div class="body">
              <div class="need-actions">
                <button type="button" class="btn btn-sm" v-for="tip in tips" :key="tip.text"
                  :disabled="form.needs.some((n:any) => n.text === tip.text)" @click="addNeed(tip.dimension, tip.text)">{{ tip.text }}</button>
              </div>
              <div v-for="(need, i) in form.needs" :key="i" class="need-row">
                <input v-model.trim="need.text" maxlength="80" :aria-label="'需求 ' + (Number(i)+1)" placeholder="例如，希望有独立书房" />
                <div class="need-options">
                  <select v-model="need.dimension" aria-label="所属维度">
                    <option v-for="(name,key) in dimensions" :key="key" :value="key">{{ name }}</option>
                  </select>
                  <label class="check"><input v-model="need.hard" type="checkbox" />必须满足</label>
                  <button type="button" class="link-btn" @click="form.needs.splice(i, 1)">删除</button>
                </div>
              </div>
              <button type="button" class="link-btn" :disabled="form.needs.length >= 20" @click="addNeed('living')">＋ 添加需求</button>
              <p v-if="form.needs.length" class="muted">解析时按原文核对。已有房源可重新解析，或在房源信息中确认。</p>
            </div>
          </details>
          <div class="weight-head">
            <strong>排序偏好</strong>
            <button type="button" class="link-btn" @click="switchMode">{{ manual ? "按重要程度选" : "手动填权重" }}</button>
          </div>
          <p v-if="board.preference?.weights?.amenities != null" class="muted">保存后启用五维排序，家电计入房屋条件。</p>
          <div v-for="(name,key) in dimensions" :key="key" class="weight-row">
            <span>{{ name }}</span>
            <button v-if="!enabled(key)" type="button" class="link-btn" @click="addNeed(key)">＋ 添加条件</button>
            <input v-else-if="manual" type="number" v-model.number="form.weights[key]" :aria-label="name" required min="0" step="any" />
            <select v-else v-model.number="form.weights[key]" :aria-label="name">
              <option :value="0">不在意</option>
              <option :value="1">一般</option>
              <option :value="2">重要</option>
              <option :value="4">非常重要</option>
            </select>
            <span class="muted num">{{ enabled(key) && totalWeight ? scoreText(100 * form.weights[key] / totalWeight) + "%" : "—" }}</span>
          </div>
          <p v-if="!totalWeight" class="priority">请至少选一个在意的维度。</p>
          <button class="btn btn-primary btn-block" :disabled="!totalWeight">{{ board.preference ? "更新排序" : "保存条件" }}</button>
        </fieldset>
      </form>
    </Panel>

    <Panel v-if="panel === 'report'" title="选择报告房源" :busy="busy" :error="error" @close="closePanel">
      <form @submit.prevent="makeReport">
        <fieldset :disabled="busy">
          <template v-for="key in visibleGroups" :key="key">
            <label v-for="card in board.groups[key]" :key="card.id" class="report-choice">
              <input type="checkbox" :value="card.id" v-model="selected" :disabled="!selected.includes(card.id) && selected.length >= 5" />
              <span>{{ card.title }}</span><span class="muted">{{ groupLabel[key] }}</span>
            </label>
          </template>
          <button class="btn btn-primary btn-block" :disabled="!selected.length">生成报告（{{ selected.length }}/5）</button>
        </fieldset>
      </form>
    </Panel>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import Panel from "../Panel.vue";
import VisitPanel from "../VisitPanel.vue";
import Icon from "../Icon.vue";
import { projectTitle } from "../projectTitle";
import { api, groupLabel, money, scoreText } from "../api";

const route = useRoute();
const router = useRouter();
const board = ref<any>(null);
const error = ref("");
const busy = ref(false);
const saveStatusText = ref("");
const shift = ref("");
type PanelName = "add" | "filters" | "report" | "visit";
const panel = ref<PanelName | null>(null);
const visitResult = ref("");
const addForm = ref<HTMLFormElement | null>(null);
const dragging = ref(false);
const selected = ref<string[]>([]);
const amenityText = ref("");
const draft = reactive({ title: "", text: "", source_url: "" });
const draftFiles = ref<{ file: File; url: string }[]>([]);

const dimensions: Record<string,string> = {
  cost: "经济成本", commute: "通勤交通", living: "房屋条件", nearby: "周边配套", environment: "居住环境",
};
const defaultWeights = { cost: 1, commute: 1, living: 1, nearby: 1, environment: 1 };
const commuteWeights = { ...defaultWeights, commute: 4 };
const budgetWeights = { ...defaultWeights, cost: 4 };
const manual = ref(false);
const needsPanel = ref<HTMLDetailsElement | null>(null);
const tips = [
  { text: "附近有超市", dimension: "nearby" },
  { text: "卧室不临街", dimension: "environment" },
  { text: "有独立书房", dimension: "living" },
];

function addNeed(dimension: string, text = "") {
  if (form.needs.length >= 20) { error.value = "最多添加 20 条需求"; return; }
  if (needsPanel.value) needsPanel.value.open = true;
  form.needs.push({ text, dimension, hard: false });
  nextTick(() => {
    const rows = needsPanel.value?.querySelectorAll<HTMLInputElement>(".need-row > input");
    rows?.[rows.length - 1]?.focus();
  });
}

function enabled(key: string) {
  if (key === "cost" || key === "commute") return true;
  if (key === "living" && (form.min_area || form.min_rooms || amenityText.value.split(/[,，、]/).some(x => x.trim())
      || (form.elevator_preferred && !form.elevator_hard) || (form.pets_required && !form.pets_hard)
      || (form.lease_type !== "either" && !form.lease_hard))) return true;
  return form.needs.some((n:any) => n.dimension === key && !n.hard && n.text.trim());
}

const totalWeight = computed(() => Object.keys(dimensions).reduce((s, k) => s + (enabled(k) ? Number(form.weights[k]) : 0), 0));

function switchMode() {
  if (manual.value) {
    const max = Math.max(...Object.keys(dimensions).filter(enabled).map(k => Number(form.weights[k])));
    for (const k in dimensions) {
      const x = Number(form.weights[k]);
      form.weights[k] = x <= 0 ? 0 : x < max * .375 ? 1 : x < max * .75 ? 2 : 4;
    }
  }
  manual.value = !manual.value;
}

const form = reactive<any>({
  budget: 8000,
  commute_limit_minutes: 40,
  min_rooms: "",
  min_area: "",
  commute_hard: false,
  needs: [],
  elevator_hard: false,
  elevator_preferred: false,
  lease_type: "either",
  lease_hard: false,
  pets_required: false,
  pets_hard: false,
  weights: { ...defaultWeights },
});

const totalListings = computed(() => {
  if (!board.value) return 0;
  return ["pass", "review", "fail", "unscored"].reduce((sum, key) => sum + (board.value.groups[key]?.length || 0), 0);
});

const visibleGroups = computed(() => {
  if (!board.value) return [];
  return ["pass", "review", "fail", "unscored"].filter((key) => board.value.groups[key]?.length);
});

function sameWeights(a: any, b: any) {
  const keys = Object.keys(dimensions);
  const total = (x:any) => keys.reduce((s,k) => s + Number(x[k]), 0);
  return keys.every(k => Math.abs(a[k]/total(a) - b[k]/total(b)) < 0.00001);
}

const presets = [
  { id: "default", title: "均衡", weights: defaultWeights },
  { id: "commute", title: "通勤优先", weights: commuteWeights },
  { id: "budget", title: "省钱优先", weights: budgetWeights },
];

const activePreset = computed(() => {
  const w = board.value?.preference?.weights;
  if (!w) return "";
  return presets.find(option => sameWeights(w, option.weights))?.id || "";
});

function formatTime(raw: string) {
  if (!raw) return "";
  const date = new Date(raw);
  return Number.isNaN(date.getTime()) ? raw : date.toLocaleString("zh-CN", { hour12: false });
}

function fill(preference: any) {
  if (!preference) return;
  form.commute_hard = Boolean(preference.commute_hard);
  form.needs = (preference.needs || []).map((n:any) => ({ ...n }));
  form.elevator_hard = !!preference.elevator_hard;
  form.budget = preference.budget;
  form.commute_limit_minutes = preference.commute_limit_minutes;
  form.min_rooms = preference.min_rooms ?? "";
  form.min_area = preference.min_area ?? "";
  form.elevator_preferred = preference.elevator_preferred;
  form.lease_type = preference.lease_type;
  form.lease_hard = preference.lease_hard;
  form.pets_required = preference.pets_required;
  form.pets_hard = preference.pets_hard;
  const w = preference.weights;
  const preset = [defaultWeights, commuteWeights, budgetWeights].find(x => sameWeights(w, x));
  manual.value = !preference.levels && !preset;
  form.weights = { ...(preference.levels || preset || (w.amenities != null
    ? {cost: w.cost, commute: w.commute, living: w.living + w.amenities, nearby: 0.1, environment: 0.1}
    : w)) };
  amenityText.value = (preference.amenities || []).join("，");
}

function orderOf(data: any) {
  return data.groups.pass.map((card: any) => card.title);
}

async function load(previous: string[] = []) {
  const firstLoad = !board.value || !board.value.preference;
  const data = await api<any>("/api/v1/projects/" + route.params.id);
  board.value = data;
  visitResult.value = "";
  fill(data.preference);
  const ids = ["pass", "review", "fail", "unscored"].flatMap((key) => data.groups[key].map((card: any) => card.id));
  selected.value = selected.value.filter((id) => ids.includes(id));
  if (firstLoad) selected.value = ids.slice(0, 5);
  const next = orderOf(data);
  shift.value = previous.length && next.length && previous[0] !== next[0] ? next[0] + " 排在首位" : "";
}

function outcome(id: string) {
  const groups = board.value.groups;
  const key = visibleGroups.value.find(group => groups[group].some((c: any) => c.id === id));
  if (!key) return null;
  const index = groups[key].findIndex((c: any) => c.id === id);
  const card = groups[key][index];
  const ranked = key === "pass" && !card.score?.insufficient;
  return { title: card.title, label: ranked ? "第 " + (index + 1) + " 名" : statusText(card, key),
    score: ranked ? scoreText(card.score.rank_score) : null };
}

async function refreshAfterVisit(id: string) {
  const before = outcome(id);
  visitResult.value = "";
  closePanel();
  busy.value = true;
  try {
    await load();
    const after = outcome(id);
    if (!after) return;
    const points = before?.score && after.score && before.score !== after.score
      ? "得分从 " + before.score + " 变为 " + after.score + "，" : "";
    const result = after.score ? "现排" + after.label : "当前状态为“" + after.label + "”";
    visitResult.value = after.title + "已更新，" + points + result + "。";
  } catch {
    error.value = "看房结果已保存，请刷新页面查看最新排序。";
  } finally {
    busy.value = false;
  }
}

function payload() {
  return {
    ...form,
    levels: manual.value ? null : form.weights,
    weights: manual.value ? form.weights : undefined,
    elevator_hard: form.elevator_preferred && form.elevator_hard,
    min_rooms: form.min_rooms === "" || form.min_rooms === null ? null : Number(form.min_rooms),
    min_area: form.min_area === "" || form.min_area === null ? null : Number(form.min_area),
    lease_hard: form.lease_type === "either" ? false : Boolean(form.lease_hard),
    pets_hard: form.pets_required ? Boolean(form.pets_hard) : false,
    amenities: amenityText.value
      .split(/[,，、]/)
      .map((item) => item.trim())
      .filter(Boolean),
  };
}

async function save() {
  error.value = "";
  if (form.needs.some((n:any) => !n.text.trim())) {
    if (needsPanel.value) needsPanel.value.open = true;
    error.value = "请填写或删除空白需求";
    return;
  }
  busy.value = true;
  const previous = board.value?.preference ? orderOf(board.value) : [];
  try {
    await api("/api/v1/projects/" + route.params.id + "/preferences", {
      method: "PUT",
      body: JSON.stringify(payload()),
    });
    await load(previous);
    panel.value = null;
  } catch (err: any) {
    if (!panel.value) fill(board.value.preference);
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

function applyPreset(weights: any) {
  manual.value = false;
  form.weights = { ...weights };
  save();
}

function appendDraftFiles(list: FileList | File[]) {
  const incoming = Array.from(list).filter((f) => f.type.startsWith("image/") || /\.(jpe?g|png|webp)$/i.test(f.name));
  if (!incoming.length) return;
  const remaining = Math.max(0, 5 - draftFiles.value.length);
  if (incoming.length > remaining) {
    error.value = "最多上传 5 张照片";
  } else {
    error.value = "";
  }
  for (const file of incoming.slice(0, remaining)) {
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024) {
      error.value = "请选择不超过 5 MB 的 JPG、PNG 或 WebP 照片";
      continue;
    }
    draftFiles.value.push({ file, url: URL.createObjectURL(file) });
  }
}

function onPickFiles(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files?.length) appendDraftFiles(input.files);
  input.value = "";
}

function onDrop(event: DragEvent) {
  dragging.value = false;
  if (event.dataTransfer?.files?.length) appendDraftFiles(event.dataTransfer.files);
}

function onPaste(event: ClipboardEvent) {
  const files: File[] = [];
  for (const item of Array.from(event.clipboardData?.items || [])) {
    if (item.type.startsWith("image/")) {
      const f = item.getAsFile();
      if (f) files.push(f);
    }
  }
  if (files.length) appendDraftFiles(files);
}

function removeDraftFile(index: number) {
  const [removed] = draftFiles.value.splice(index, 1);
  if (removed) URL.revokeObjectURL(removed.url);
}

function clearDraft() {
  draft.title = "";
  draft.text = "";
  draft.source_url = "";
  for (const item of draftFiles.value) URL.revokeObjectURL(item.url);
  draftFiles.value = [];
}

function openPanel(name: PanelName) {
  error.value = "";
  panel.value = name;
}

function closePanel() {
  if (panel.value === "filters") fill(board.value.preference);
  if (panel.value === "add") clearDraft();
  error.value = "";
  panel.value = null;
}

function submitAnalysis() {
  if (addForm.value?.reportValidity()) addListing(true);
}

async function addListing(analyzeNow = false) {
  error.value = "";
  busy.value = true;
  saveStatusText.value = "保存中...";
  let createdId = "";
  try {
    const created = await api<any>("/api/v1/projects/" + route.params.id + "/listings", {
      method: "POST",
      body: JSON.stringify(draft),
    });
    createdId = created.id;
    const total = draftFiles.value.length;
    for (let i = 0; i < total; i += 1) {
      saveStatusText.value = `上传照片 (${i + 1}/${total})...`;
      const body = new FormData();
      body.append("file", draftFiles.value[i].file);
      await api("/api/v1/listings/" + created.id + "/sources", { method: "POST", body });
    }
    if (analyzeNow) {
      saveStatusText.value = "发起解析...";
      await api("/api/v1/listings/" + created.id + "/analysis-jobs", { method: "POST" });
    }
    clearDraft();
    panel.value = null;
    router.push(total > 0 && !analyzeNow ? `/l/${created.id}?tab=source` : `/l/${created.id}`);
  } catch (err: any) {
    if (createdId) {
      router.push({ path: "/l/" + createdId, query: { tab: "source", partial: "1" } });
    } else {
      error.value = err.message;
    }
  } finally {
    saveStatusText.value = "";
    busy.value = false;
  }
}

onBeforeUnmount(() => {
  for (const item of draftFiles.value) URL.revokeObjectURL(item.url);
});

async function makeReport() {
  error.value = "";
  busy.value = true;
  try {
    const report = await api<any>("/api/v1/projects/" + route.params.id + "/reports", {
      method: "POST",
      body: JSON.stringify({ listing_ids: selected.value }),
    });
    router.push("/r/" + report.id);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

function statusText(card: any, key: string) {
  if (key === "pass") return "符合";
  if (key === "review" && card.score?.budget_margin?.missing === "monthly_fees") return "月费待确认";
  if (key === "fail") {
    const reason = card.score?.hard?.find((item: any) => item.status === "fail");
    if (reason?.key === "budget") return "超预算";
    if (reason?.key === "commute") return "通勤超时";
    return "不符合";
  }
  return groupLabel[key];
}

function issueNote(card: any) {
  const hard = card.score?.hard || [];
  return (hard.find((item: any) => item.status === "fail") || hard.find((item: any) => item.status === "unknown"))?.detail || "";
}

onMounted(() => load().catch((err) => (error.value = err.message)));
</script>
