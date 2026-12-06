<template>
  <section class="hero">
    <p class="meta">课程实践 · 智能助理</p>
    <h1>把房源资料整理成能核对的比较。</h1>
    <p class="lede">
      粘贴描述、上传图片，先区分来源陈述和现场核实，再按你的预算和通勤做可复现的比较。模型负责摘录和提问，不负责给房子排名。
    </p>
  </section>
  <div class="grid" style="margin-top: 28px">
    <section class="panel">
      <h2>新建一次选房</h2>
      <label>项目名称<input v-model="name" placeholder="例如：毕业前在学校附近租房" /></label>
      <label>城市<input v-model="city" placeholder="上海" /></label>
      <p v-if="error" class="error">{{ error }}</p>
      <div class="row">
        <button class="primary" :disabled="busy" @click="create">创建项目</button>
        <button class="ghost" :disabled="busy" @click="sample">打开课程样例</button>
      </div>
      <p class="small">样例是四套合成房源，用来演示完整、缺费用、超预算，以及通勤权重改变后的排序。</p>
    </section>
    <section>
      <h2 class="section-title">已有项目</h2>
      <div v-if="!items.length" class="panel small">还没有项目。可以新建，也可以直接打开课程样例。</div>
      <div class="projects">
        <router-link v-for="item in items" :key="item.id" class="project-link" :to="`/p/${item.id}`">
          <strong>{{ item.name }}</strong>
          <span class="meta">{{ item.city || "未填城市" }} · {{ item.listing_count }} 套房源</span>
        </router-link>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { api } from "../api";

const router = useRouter();
const items = ref<any[]>([]);
const name = ref("");
const city = ref("上海");
const error = ref("");
const busy = ref(false);

async function load() {
  const data = await api<{ items: any[] }>("/api/v1/projects");
  items.value = data.items;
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
