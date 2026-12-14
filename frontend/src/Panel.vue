<template>
  <dialog ref="panel" class="panel" :aria-label="title" @cancel.prevent="close" @click.self="outside">
    <div class="panel-body">
      <div class="card-head">
        <h2>{{ title }}</h2>
        <button type="button" class="close" aria-label="关闭" :disabled="busy" @click="close"><Icon name="close" /></button>
      </div>
      <p v-if="error" role="alert" class="alert error">{{ error }}</p>
      <slot />
    </div>
  </dialog>
</template>

<script setup lang="ts">
import Icon from "./Icon.vue";
import { onMounted, onBeforeUnmount, ref } from "vue";

const props = defineProps<{ title: string; busy: boolean; error?: string }>();
const emit = defineEmits<{ close: [] }>();
const panel = ref<HTMLDialogElement | null>(null);

function close() {
  if (!props.busy) emit("close");
}
function outside(event: MouseEvent) {
  const box = panel.value?.getBoundingClientRect();
  if (box && (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom)) close();
}

onMounted(() => panel.value?.showModal());
onBeforeUnmount(() => panel.value?.close());
</script>
