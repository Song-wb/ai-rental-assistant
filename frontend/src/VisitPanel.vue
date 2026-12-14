<template>
  <Panel :title="listing ? listing.title : '看房后补录'" :busy="busy" :error="error" @close="emit('close')">
    <template v-if="!listing">
      <button v-for="card in cards" :key="card.id" class="list-row visit-choice" type="button"
        :disabled="busy" @click="choose(card.id)">
        <strong>{{ card.title }}</strong>
        <Icon name="chevron" :size="19" />
      </button>
    </template>
    <form v-else class="visit-form" @submit.prevent="save">
      <fieldset :disabled="busy">
        <ListingInputs :fields="mainFields" :draft="draft" visit />
        <details class="fold">
          <summary>更多房源信息</summary>
          <ListingInputs :fields="moreFields" :draft="draft" visit />
        </details>
        <button class="btn btn-primary btn-block" :disabled="!hasChanges">{{ busy ? "保存中…" : "保存并重新筛选" }}</button>
      </fieldset>
    </form>
  </Panel>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import Panel from "./Panel.vue";
import Icon from "./Icon.vue";
import ListingInputs from "./ListingInputs.vue";
import { api } from "./api";
import { changesFor, draftFor, type Draft, type Field } from "./listingFields";

defineProps<{ cards: { id: string; title: string }[] }>();
const emit = defineEmits<{ close: []; saved: [id: string] }>();
type Listing = { id: string; title: string; revision: number; fields: Field[] };
const listing = ref<Listing>();
const draft = ref<Draft>({});
const busy = ref(false);
const error = ref("");
const keys = ["rent", "monthly_fees", "commute_minutes", "area"];
const fields = computed(() => listing.value?.fields ?? []);
const mainFields = computed(() => [
  ...keys.flatMap(key => fields.value.filter(f => f.field === key)),
  ...fields.value.filter(f => f.field.startsWith("need_")),
]);
const moreFields = computed(() => fields.value.filter(f => !keys.includes(f.field) && !f.field.startsWith("need_")));
const changes = computed(() => changesFor(fields.value, draft.value));
const hasChanges = computed(() => Object.keys(changes.value).length > 0);

async function choose(id: string) {
  error.value = "";
  busy.value = true;
  try {
    const data = await api<Listing>("/api/v1/listings/" + id);
    draft.value = draftFor(data.fields);
    listing.value = data;
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}

async function save() {
  const item = listing.value;
  if (busy.value || !item || !hasChanges.value) return;
  error.value = "";
  busy.value = true;
  try {
    await api("/api/v1/listings/" + item.id, {
      method: "PATCH",
      body: JSON.stringify({ expected_revision: item.revision, confirm: changes.value }),
    });
    emit("saved", item.id);
  } catch (err: any) {
    error.value = err.message;
  } finally {
    busy.value = false;
  }
}
</script>
