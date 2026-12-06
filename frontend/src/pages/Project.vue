<template>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="board">
    <div class="project-head">
      <div>
        <router-link class="textish" to="/">全部项目</router-link>
        <h1>{{ board.project.name }}</h1>
        <p class="meta">{{ board.project.city || "未填城市" }} · 偏好版本 {{ board.preference?.version || "尚未保存" }}</p>
      </div>
      <button class="primary" :disabled="!selected.length || busy" @click="makeReport">生成报告</button>
    </div>
    <div v-if="board.ai.mode === 'sample'" class="banner">
      现在是样例分析：字段来自可检查的规则，没有调用外部模型。配置 AI_API_KEY 后，提取会改走模型，分数仍然由同一套规则计算。
    </div>
    <p v-if="shift" class="note">{{ shift }}</p>
    <div class="split">
      <form class="panel" @submit.prevent="save">
        <h2>偏好</h2>
        <label>月预算（元）<input v-model.number="form.budget" type="number" min="1" /></label>
        <label>通勤上限（分钟）<input v-model.number="form.commute_limit_minutes" type="number" min="1" /></label>
        <label>期望面积至少（㎡，可空）<input v-model="form.min_area" type="number" min="1" /></label>
        <label class="check"><input v-model="form.elevator_preferred" type="checkbox" /> 希望有电梯</label>
        <label>希望有的设施，用逗号分开<input v-model="amenityText" placeholder="洗衣机, 空调" /></label>
        <div class="weights">
          <label>成本权重<input v-model.number="form.weights.cost" type="number" min="0" step="0.05" /></label>
          <label>通勤权重<input v-model.number="form.weights.commute" type="number" min="0" step="0.05" /></label>
          <label>居住权重<input v-model.number="form.weights.living" type="number" min="0" step="0.05" /></label>
          <label>设施权重<input v-model.number="form.weights.amenities" type="number" min="0" step="0.05" /></label>
        </div>
        <div class="row">
          <button class="ghost" type="button" @click="applyPreset(defaultWeights)">默认权重</button>
          <button class="ghost" type="button" @click="applyPreset(commuteWeights)">更看重通勤</button>
        </div>
        <button class="primary" :disabled="busy">保存并重算</button>
        <p class="small">没有勾选的居住条件不占权重。未知费用不会按 0 计算。不超过预算时成本分为 100，在 1.5 倍预算时降到 0。</p>
      </form>
      <section>
        <div class="panel" style="overflow-x: auto">
          <h2>比较</h2>
          <p v-if="!board.preference" class="small">先保存偏好。没有偏好时只保存资料，不计算分数。</p>
          <table v-else>
            <thead>
              <tr>
                <th></th>
                <th>房源</th>
                <th>分组</th>
                <th>成本</th>
                <th>通勤</th>
                <th>居住</th>
                <th>设施</th>
                <th>完整度</th>
                <th>排序分</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="card in flat" :key="card.id">
                <td><input type="checkbox" :value="card.id" v-model="selected" /></td>
                <td><router-link :to="`/l/${card.id}`">{{ card.title }}</router-link></td>
                <td>{{ groupLabel[card.score.group] }}</td>
                <td>{{ dim(card, "cost") }}</td>
                <td>{{ dim(card, "commute") }}</td>
                <td>{{ dim(card, "living") }}</td>
                <td>{{ dim(card, "amenities") }}</td>
                <td>{{ card.score.insufficient ? "资料不足" : Math.round(card.score.coverage * 100) + "%" }}</td>
                <td>{{ card.score.insufficient ? "—" : scoreText(card.score.rank_score) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <section v-for="key in ['pass', 'review', 'fail']" :key="key" class="group">
          <h2 class="section-title">{{ groupLabel[key] }}</h2>
          <div v-if="!board.groups[key].length" class="small">这一组是空的。</div>
          <div class="cards">
            <router-link v-for="card in board.groups[key]" :key="card.id" class="card" :to="`/l/${card.id}`">
              <span class="tag" :class="key">{{ groupLabel[key] }}</span>
              <strong>{{ card.title }}</strong>
              <span class="meta">{{ card.location || "位置未知" }} · 月租 {{ money(card.rent) }} · 通勤 {{ card.commute_minutes ?? "未知" }} 分钟</span>
              <p class="small">{{ reason(card) }}</p>
              <div class="scores" v-if="card.score && !card.score.insufficient">
                <span>排序分 <b>{{ scoreText(card.score.rank_score) }}</b></span>
                <span>适配 <b>{{ scoreText(card.score.fit) }}</b></span>
              </div>
            </router-link>
          </div>
        </section>
        <section class="group">
          <h2 class="section-title">添加房源</h2>
          <form class="panel" @submit.prevent="addListing">
            <label>标题<input v-model="draft.title" placeholder="例如：学校南门合租" /></label>
            <label>来源链接，只记录，不会自动打开<input v-model="draft.source_url" /></label>
            <label>原文<textarea v-model="draft.text" placeholder="把房源描述粘贴在这里"></textarea></label>
            <button class="primary" :disabled="busy">保存原文</button>
          </form>
        </section>
        <section class="group" v-if="board.reports.length">
          <h2 class="section-title">已生成的报告</h2>
          <div class="projects">
            <router-link v-for="item in board.reports" :key="item.id" class="project-link" :to="`/r/${item.id}`">
              <strong>{{ item.title }}</strong>
              <span class="meta">{{ item.created_at }} · {{ item.ai_mode === "sample" ? "样例分析" : "模型提取" }}</span>
            </router-link>
          </div>
        </section>
      </section>
    </div>
  </template>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { api, groupLabel, money, scoreText } from "../api";

const route = useRoute();
const router = useRouter();
const board = ref<any>(null);
const error = ref("");
const busy = ref(false);
const shift = ref("");
const selected = ref<string[]>([]);
const amenityText = ref("洗衣机");
const draft = reactive({ title: "", text: "", source_url: "" });
const defaultWeights = { cost: 0.35, commute: 0.35, living: 0.2, amenities: 0.1 };
const commuteWeights = { cost: 0.15, commute: 0.7, living: 0.1, amenities: 0.05 };
const form = reactive<any>({
  budget: 8000,
  commute_limit_minutes: 40,
  min_area: 40,
  elevator_preferred: true,
  lease_type: "either",
  lease_hard: false,
  pets_required: false,
  pets_hard: false,
  weights: { ...defaultWeights },
});

const flat = computed(() => {
  if (!board.value?.preference) return [];
  return ["pass", "review", "fail"].flatMap((key) => board.value.groups[key]);
});

function fill(preference: any) {
  if (!preference) return;
  form.budget = preference.budget;
  form.commute_limit_minutes = preference.commute_limit_minutes;
  form.min_area = preference.min_area ?? "";
  form.elevator_preferred = preference.elevator_preferred;
  form.lease_type = preference.lease_type;
  form.lease_hard = preference.lease_hard;
  form.pets_required = preference.pets_required;
  form.pets_hard = preference.pets_hard;
  form.weights = {
    cost: Number(Number(preference.weights.cost).toFixed(2)),
    commute: Number(Number(preference.weights.commute).toFixed(2)),
    living: Number(Number(preference.weights.living).toFixed(2)),
    amenities: Number(Number(preference.weights.amenities).toFixed(2)),
  };
  amenityText.value = (preference.amenities || []).join("，");
}

function orderOf(data: any) {
  return ["pass", "review", "fail"].flatMap((key) => data.groups[key].map((card: any) => card.title));
}

async function load(previous: string[] = []) {
  const data = await api<any>("/api/v1/projects/" + route.params.id);
  board.value = data;
  fill(data.preference);
  const ids = ["pass", "review", "fail", "unscored"].flatMap((key) => data.groups[key].map((card: any) => card.id));
  if (!selected.value.length) selected.value = ids.slice(0, 5);
  if (previous.length) {
    const next = orderOf(data);
    if (previous.join() !== next.join()) {
      shift.value = `排序已按新权重重算：${previous.join(" → ")} 变为 ${next.join(" → ")}。房源资料没有变，变化来自权重，不是模型重新打分。`;
    }
  }
}

function payload() {
  return {
    ...form,
    min_area: form.min_area === "" || form.min_area === null ? null : Number(form.min_area),
    amenities: amenityText.value.split(/[,，]/).map((item) => item.trim()).filter(Boolean),
  };
}

async function save() {
  error.value = "";
  busy.value = true;
  const previous = board.value?.preference ? orderOf(board.value) : [];
  try {
    await api("/api/v1/projects/" + route.params.id + "/preferences", {
      method: "PUT",
      body: JSON.stringify(payload()),
    });
    await load(previous);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

function applyPreset(weights: any) {
  form.weights = { ...weights };
  save();
}

async function addListing() {
  error.value = "";
  busy.value = true;
  try {
    const created = await api<any>("/api/v1/projects/" + route.params.id + "/listings", {
      method: "POST",
      body: JSON.stringify(draft),
    });
    router.push("/l/" + created.id);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function makeReport() {
  error.value = "";
  busy.value = true;
  try {
    const report = await api<any>("/api/v1/projects/" + route.params.id + "/reports", {
      method: "POST",
      body: JSON.stringify({ listing_ids: selected.value.slice(0, 5) }),
    });
    router.push("/r/" + report.id);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

function dim(card: any, key: string) {
  const item = card.score.dimensions.find((row: any) => row.key === key);
  if (!item || !item.weight) return "未启用";
  return item.known ? scoreText(item.score) : "未知";
}

function reason(card: any) {
  const hard = card.score?.hard?.find((item: any) => item.status !== "pass");
  if (hard) return hard.detail;
  if (card.score?.insufficient) return "已知资料太少，先不要把它的排序分理解成适配程度。";
  return "硬条件里没有已知的违反项。排序只用已知资料，缺失项不贡献分数。";
}

onMounted(() => load().catch((err) => (error.value = err.message)));
</script>
