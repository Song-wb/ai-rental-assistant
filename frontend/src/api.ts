export class ApiError extends Error {}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers || undefined);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...init, headers });
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new ApiError(data?.message || `请求失败（${response.status}）`);
  }
  return data as T;
}

export function money(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "未知";
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 0 }).format(value) + " 元";
}

export function scoreText(value: number | null | undefined): string {
  if (value === null || value === undefined) return "未知";
  return Number(value).toFixed(1).replace(/\.0$/, "");
}

export const groupLabel: Record<string, string> = {
  pass: "满足硬条件",
  review: "待核实",
  fail: "不满足硬条件",
  unscored: "尚未评分",
};

export const statusLabel: Record<string, string> = {
  source_claim: "来源陈述",
  user_confirmed: "已确认",
  ai_inference: "模型推测",
  disputed: "有冲突",
};

export const checkLabel: Record<string, string> = {
  pending: "待看房",
  confirmed: "已核实",
  unconfirmed: "看过但仍未核实",
  na: "不适用",
};
