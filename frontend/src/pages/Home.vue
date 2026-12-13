<template>
  <div class="home-wrap">
    <header class="page-head">
      <h1>我的项目</h1>
      <div class="actions">
        <button class="btn" :disabled="busy" @click="sample">导入示例</button>
        <button v-if="items.length" class="btn btn-primary" :disabled="busy" @click="creating = true">＋ 新建项目</button>
      </div>
    </header>

    <p v-if="error && !creating" class="alert error">{{ error }}</p>

    <Panel v-if="creating" title="新建项目" :busy="busy" :error="error" @close="creating = false; error = ''">
      <form @submit.prevent="create">
        <label class="field">项目名称<input v-model.trim="name" required maxlength="200" autofocus placeholder="例如：毕业租房" /></label>
        <label class="field">城市<input v-model="city" placeholder="上海" /></label>
        <button class="btn btn-primary btn-block" :disabled="busy">创建项目</button>
      </form>
    </Panel>

    <form v-if="loaded && !items.length" class="home-create" @submit.prevent="create">
      <div class="home-create-row">
        <label class="field">项目名称<input v-model.trim="name" required maxlength="200" placeholder="例如：毕业前在学校附近租房" /></label>
        <label class="field">城市<input v-model="city" placeholder="上海" /></label>
        <button class="btn btn-primary" :disabled="busy">创建</button>
      </div>
    </form>

    <div v-if="items.length" class="list-card project-index">
      <router-link v-for="item in items" :key="item.id" class="list-row" :to="`/p/${item.id}`">
        <svg class="project-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 20V5a1 1 0 0 1 1-1h5l3 3h8a1 1 0 0 1 1 1v12H3Z" />
          <path d="M3 10h18" />
        </svg>
        <strong class="project-name" :title="created(item.created_at)">{{ item.name }}</strong>
        <span class="city">{{ item.city }}</span>
        <span class="count">{{ item.listing_count }} 套房源</span>
        <svg class="chevron" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="m7 4 6 6-6 6" /></svg>
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Panel from "../Panel.vue";
import { api } from "../api";

const router = useRouter();
const creating = ref(false);
const loaded = ref(false);
const items = ref<any[]>([]);
const name = ref("");
const city = ref("上海");
const error = ref("");
const busy = ref(false);

function created(raw: string) {
  if (!raw || !Number.isFinite(Date.parse(raw))) return "";
  return new Date(raw).toLocaleDateString("zh-CN", { year: "numeric", month: "short", day: "numeric" });
}

async function load() {
  const data = await api<{ items: any[] }>("/api/v1/projects");
  items.value = data.items;
  loaded.value = true;
}

async function create() {
  error.value = "";
  busy.value = true;
  try {
    const project = await api<any>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify({ name: name.value, city: city.value }),
    });
    router.push("/p/" + project.id);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function sample() {
  error.value = "";
  busy.value = true;
  try {
    const project = await api<any>("/api/v1/sample-project", { method: "POST" });
    router.push("/p/" + project.id);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

onMounted(() => load().catch((err) => (error.value = err.message)));
</script>
