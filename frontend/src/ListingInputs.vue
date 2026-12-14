<template>
  <div class="field-grid">
    <div v-for="f in fields" :key="f.field" class="field-item" :class="{ 'visit-need': visit && isNeed(f) }">
      <div class="lbl">
        <span>{{ label(f) }}</span>
        <span v-if="f.status && (showSources || f.status !== 'source_claim')" class="badge" :class="{ pass: f.status === 'user_confirmed' }">{{ statusLabel[f.status] }}</span>
        <span v-if="hasConflict(f)" class="badge fail">冲突</span>
      </div>
      <div v-if="visit && isNeed(f)" class="seg" role="group" :aria-label="f.label">
        <button v-for="choice in answers" :key="choice.value" type="button"
          :aria-pressed="draft[f.field] === choice.value" @click="draft[f.field] = choice.value">
          {{ choice.label }}
        </button>
      </div>
      <select v-else-if="isBoolean(f.field)" v-model="draft[f.field]" :aria-label="label(f)" :required="!isNeed(f) && f.value != null">
        <option value="">待核实</option>
        <option value="true">{{ isNeed(f) ? "符合" : "是" }}</option>
        <option value="false">{{ isNeed(f) ? "不符合" : "否" }}</option>
      </select>
      <select v-else-if="f.field === 'lease_type'" v-model="draft[f.field]" :aria-label="label(f)" :required="f.value != null">
        <option value="">待核实</option>
        <option value="whole">整租</option>
        <option value="shared">合租</option>
      </select>
      <input v-else v-model="draft[f.field]" :aria-label="label(f)"
        :type="numberKeys.has(f.field) ? 'number' : 'text'" min="0" :required="f.value != null && f.value !== '' && f.field !== 'amenities'" :step="f.field === 'rooms' ? 1 : 0.01"
        :placeholder="f.field === 'amenities' ? '如洗衣机、空调' : f.value == null ? '待核实' : ''" />
      <div v-if="showSources && f.excerpt" class="excerpt" :title="f.excerpt">原文：{{ f.excerpt }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { statusLabel } from "./api";
import { isBoolean, numberKeys, type Draft, type Field } from "./listingFields";

const props = defineProps<{ fields: Field[]; draft: Draft; showSources?: boolean; visit?: boolean }>();
const answers = [
  { value: "true", label: "符合" },
  { value: "false", label: "不符合" },
  { value: "", label: "待核实" },
];
const visitLabels: Record<string, string> = {
  rent: "月租（元）", monthly_fees: "额外固定月费（元）", commute_minutes: "单程通勤（分钟）", area: "面积（㎡）",
};
const label = (f: Field) => props.visit ? visitLabels[f.field] ?? f.label : f.label;
const isNeed = (f: Field) => f.field.startsWith("need_");
function hasConflict(f: Field) {
  return f.status !== "user_confirmed" && new Set((f.claims ?? []).map(c => JSON.stringify(c.value))).size > 1;
}
</script>
