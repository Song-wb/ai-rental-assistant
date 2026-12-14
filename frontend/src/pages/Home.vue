<template>
  <div class="home-wrap">
    <Teleport to="#project-actions">
      <button class="sample-link" :disabled="busy" @click="sample">
        <Icon name="layers" :size="19" />{{ busy && !creating ? "导入中…" : "导入示例" }}
      </button>
    </Teleport>
    <header class="page-head directory-head">
      <h1>我的项目</h1>
      <div v-if="items.length" class="directory-tools">
        <label class="search">
          <Icon name="search" :size="19" />
          <input v-model="query" type="search" aria-label="搜索项目或城市" placeholder="搜索项目或城市" />
        </label>
      </div>
      <button v-if="items.length" class="btn btn-primary" :disabled="busy" @click="creating = true">
        <Icon name="plus" />新建项目
      </button>
    </header>
    <p v-if="error && !creating" class="alert error" role="alert">
      {{ error }} <button v-if="!loaded" class="link-btn" @click="load">重试</button>
    </p>

    <Panel v-if="creating" title="新建项目" :busy="busy" :error="error" @close="creating = false; error = ''">
      <form @submit.prevent="create">
        <label class="field">项目名称<input v-model.trim="name" required maxlength="200" autofocus placeholder="例如，在学校附近租房" /></label>
        <label class="field">城市<input v-model.trim="city" placeholder="上海" /></label>
        <button class="btn btn-primary btn-block" :disabled="busy || !name.trim()">{{ busy ? "创建中…" : "创建项目" }}</button>
      </form>
    </Panel>

    <p v-if="!loaded && !error" role="status" class="muted">正在加载项目…</p>
    <section v-else-if="loaded && !items.length" class="start-project">
      <div>
        <h2>开始第一次选房</h2>
        <p>看房前筛选房源，看房后补充实情再比较。</p>
        <button class="btn btn-primary" :disabled="busy" @click="creating = true"><Icon name="plus" />新建项目</button>
      </div>
    </section>
    <div v-else-if="items.length && !projects.length" class="empty" role="status">
      没有匹配的项目。<button class="link-btn" @click="query = ''">清除搜索</button>
    </div>
    <div v-else-if="projects.length" class="project-index">
      <router-link v-for="item in projects" :key="item.id" class="project-link"
        :to="'/p/' + item.id" :title="item.name" :aria-label="item.name + '，' + item.listing_count + ' 套房源'">
        <strong class="project-name">{{ projectTitle(item.name) }}</strong>
        <span v-if="item.city" class="city"><Icon name="pin" :size="17" />{{ item.city }}</span>
        <span class="listing-count">{{ item.listing_count }} 套房源</span>
        <Icon name="chevron" class="project-arrow" :size="19" />
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Panel from "../Panel.vue";
import Icon from "../Icon.vue";
import { api } from "../api";
import { projectTitle } from "../projectTitle";

interface ProjectItem {
  id: string;
  name: string;
  city: string;
  listing_count: number;
}
const query = ref("");
const router = useRouter();
const creating = ref(false);
const loaded = ref(false);
const items = ref<ProjectItem[]>([]);
const name = ref("");
const city = ref("上海");
const error = ref("");
const busy = ref(false);

const projects = computed(() => {
  const q = query.value.trim().toLowerCase();
  if (!q) return items.value;
  return items.value.filter(item => [item.name, item.city, projectTitle(item.name)]
    .some(value => value?.toLowerCase().includes(q)));
});

async function load() {
  error.value = "";
  try {
    const data = await api<{ items: ProjectItem[] }>("/api/v1/projects");
    items.value = data.items;
    loaded.value = true;
  } catch (err: any) {
    error.value = err.message;
  }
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

onMounted(load);
</script>
