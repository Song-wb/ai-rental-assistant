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
  if (value === null || value === undefined || Number.isNaN(value)) return "待定";
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 }).format(value) + " 元";
}

export function scoreText(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return Number(value).toFixed(2).replace(/\.?0+$/, "");
}

export const groupLabel: Record<string, string> = {
  pass: "符合硬条件",
  review: "待确认",
  fail: "不符合硬条件",
  unscored: "未评分",
};

export const statusLabel: Record<string, string> = {
  source_claim: "原文",
  user_confirmed: "已确认",
  ai_inference: "推测",
  disputed: "有冲突",
};

export const checkLabel: Record<string, string> = {
  pending: "待看房",
  confirmed: "已核实",
  unconfirmed: "仍待确认",
  na: "不适用",
};

export const categoryLabel: Record<string, string> = {
  fee: "费用",
  conflict: "信息冲突",
  lighting: "采光",
  visual: "图片",
  condition: "房屋状况",
  layout: "户型",
  instruction: "异常文案",
  general: "提示",
};

export const severityLabel: Record<string, string> = {
  high: "重点",
  medium: "关注",
  low: "一般",
};
