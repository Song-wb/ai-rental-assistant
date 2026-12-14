export interface Field {
  field: string;
  label: string;
  status: string | null;
  value: string | number | boolean | string[] | null;
  excerpt: string;
  claims: { value: unknown }[];
}

export type Draft = Record<string, string | number>;
export const numberKeys = new Set(["rent", "monthly_fees", "deposit", "rooms", "area", "commute_minutes"]);
export const isBoolean = (key: string) => key === "elevator" || key === "pets" || key.startsWith("need_");

function displayValue(value: Field["value"]): string {
  return Array.isArray(value) ? value.join("，") : String(value ?? "");
}

export function draftFor(fields: Field[]): Draft {
  return Object.fromEntries(fields.map(f => [f.field, displayValue(f.value)]));
}

// Only submit changed facts. Opening a form must not turn every advertised claim into a confirmation.
export function changesFor(fields: Field[], draft: Draft): Record<string, unknown> {
  const changed: Record<string, unknown> = {};
  for (const { field: key, value } of fields) {
    const raw = String(draft[key] ?? "").trim();
    if (raw === displayValue(value)) continue;
    if (!raw) {
      if (key.startsWith("need_")) changed[key] = null;
      else if (key === "amenities") changed[key] = [];
      continue;
    }
    if (isBoolean(key)) changed[key] = raw === "true";
    else if (key === "amenities") changed[key] = raw.split(/[,，、]/).map(s => s.trim()).filter(Boolean);
    else if (numberKeys.has(key)) changed[key] = Number(raw);
    else changed[key] = raw;
  }
  return changed;
}
