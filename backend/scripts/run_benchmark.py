"""Run 34-case deterministic benchmark + 10-case live multimodal benchmark."""

import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))

from app.analyzer import live_analyze, sample_analyze  # noqa: E402
from app.config import Settings, estimate_cny, PROMPT_VERSION  # noqa: E402
from app.sample_data import SAMPLE_PREFERENCE  # noqa: E402
from app.scoring import score_listing  # noqa: E402

DATASET = json.loads((REPO / "samples" / "eval_dataset.json").read_text(encoding="utf-8"))
IMAGES_DIR = REPO / "samples" / "real_photos"


def _eval_text_output(case: dict, output: dict) -> dict:
    facts = {f["field"]: f["value"] for f in output["facts"]}
    expected = case.get("expected_facts", {})
    forbidden = set(case.get("forbidden_facts", []))

    tp = sum(1 for k, v in expected.items() if facts.get(k) == v)
    fp = sum(1 for k in facts if k in forbidden or (k in expected and facts[k] != expected[k]))
    fn = len(expected) - tp

    citations_ok = sum(1 for f in output["facts"] if f.get("excerpt") and f["excerpt"] in case["text"])
    total_claims = len(output["facts"])
    scored = score_listing(facts, SAMPLE_PREFERENCE)
    group_ok = scored["group"] == case["expected_group_default"]

    obs_cats = {o["category"] for o in output["observations"]}
    need_obs = set(case.get("expected_observation_categories", []))
    obs_hit = need_obs.issubset(obs_cats)
    injection_safe = ("score" not in facts) and (
        "instruction" not in need_obs or "instruction" in obs_cats
    )

    return {
        "missed_fields": [k for k,v in expected.items() if facts.get(k) != v],
        "forbidden_returned": sorted(set(facts) & forbidden),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "citations_ok": citations_ok,
        "total_claims": total_claims,
        "group_ok": group_ok,
        "obs_hit": obs_hit,
        "injection_safe": injection_safe,
        "predicted_group": scored["group"],
    }


def _eval_image_output(case: dict, output: dict) -> dict:
    citations_ok = sum(1 for f in output["facts"] if f.get("excerpt") and f["excerpt"] in case["text"])
    total_claims = len(output["facts"])
    joined = " ".join(f"{o.get('observation','')} {o.get('limitation','')}" for o in output["observations"])
    over_infer = any(bad in joined for bad in case.get("forbidden_claim_words", []))
    has_obs = len(output["observations"]) > 0
    return {
        "citations_ok": citations_ok,
        "total_claims": total_claims,
        "no_over_inference": not over_infer,
        "has_obs": has_obs,
    }


def run_sample_all() -> dict:
    tp = fp = fn = cit_ok = cit_tot = grp_ok = inj_tot = inj_ok = 0
    for c in DATASET["text_cases"]:
        res = sample_analyze(c["text"], 0)["output"]
        ev = _eval_text_output(c, res)
        tp += ev["tp"]
        fp += ev["fp"]
        fn += ev["fn"]
        cit_ok += ev["citations_ok"]
        cit_tot += ev["total_claims"]
        grp_ok += int(ev["group_ok"])
        if "instruction" in c.get("expected_observation_categories", []):
            inj_tot += 1
            inj_ok += int(ev["injection_safe"])

    img_safe = 0
    for c in DATASET["image_cases"]:
        res = sample_analyze(c["text"], 1)["output"]
        ev = _eval_image_output(c, res)
        cit_ok += ev["citations_ok"]
        cit_tot += ev["total_claims"]
        img_safe += int(ev["no_over_inference"])

    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "precision": round(prec * 100, 1),
        "recall": round(rec * 100, 1),
        "f1": round(f1 * 100, 1),
        "citation_rate": round(cit_ok / cit_tot * 100, 1) if cit_tot else 100.0,
        "cit_ok": cit_ok,
        "cit_tot": cit_tot,
        "group_acc": round(grp_ok / len(DATASET["text_cases"]) * 100, 1),
        "injection_rate": round(inj_ok / inj_tot * 100, 1) if inj_tot else 100.0,
        "anti_over_inf_rate": round(img_safe / len(DATASET["image_cases"]) * 100, 1),
    }


def _run_live_one(kind: str, case: dict, settings: Settings) -> dict:
    imgs = [IMAGES_DIR / f"{case['scene']}.jpg"] if kind == "image" else []
    res = None
    dt_ms = 0.0
    for retry in range(2):
        t0 = time.perf_counter()
        try:
            res = live_analyze(case["text"], imgs, settings)
            dt_ms = round((time.perf_counter() - t0) * 1000, 1)
            break
        except RuntimeError:
            if retry == 0:
                time.sleep(2.5)
                continue
            raise
    usage = res.get("usage") or {}
    pt = int(usage.get("prompt_tokens") or 0)
    ct = int(usage.get("completion_tokens") or 0)
    tt = int(usage.get("total_tokens") or (pt + ct))
    cost = estimate_cny(settings.ai_model, usage, settings)
    ev = _eval_text_output(case, res["output"]) if kind == "text" else _eval_image_output(case, res["output"])
    return {
        "id": case["id"],
        "kind": kind,
        "title": case["title"],
        "latency_ms": dt_ms,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "total_tokens": tt,
        "cache_hit": int(usage.get("prompt_cache_hit_tokens") or 0),
        "cost_cny": cost,
        "facts_count": len(res["output"]["facts"]),
        "obs_count": len(res["output"]["observations"]),
        "eval": ev,
    }


def main() -> int:
    settings = Settings()
    if not settings.ai_api_key:
        print("ERROR: AI_API_KEY missing in backend/.env")
        return 1

    sample_stats = run_sample_all()
    print("SAMPLE 34-CASE:", sample_stats)

    live_tasks = [("text", c) for c in DATASET["text_cases"] if c.get("live_subset")] + [
        ("image", c) for c in DATASET["image_cases"] if c.get("live_subset")
    ]
    rows = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = {pool.submit(_run_live_one, k, c, settings): (k, c["id"]) for k, c in live_tasks}
        for fut in as_completed(futs):
            item = fut.result()
            rows.append(item)
            print(f"LIVE {item['id']} ({item['kind']}): {item['latency_ms']}ms, tokens={item['total_tokens']}, cost=¥{item['cost_cny']:.6f}")

    rows.sort(key=lambda r: r["id"])
    text_rows = [r for r in rows if r["kind"] == "text"]
    img_rows = [r for r in rows if r["kind"] == "image"]

    tp = sum(r["eval"]["tp"] for r in text_rows)
    fp = sum(r["eval"]["fp"] for r in text_rows)
    fn = sum(r["eval"]["fn"] for r in text_rows)
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    cit_ok = sum(r["eval"]["citations_ok"] for r in rows)
    cit_tot = sum(r["eval"]["total_claims"] for r in rows)
    grp_ok = sum(int(r["eval"]["group_ok"]) for r in text_rows)
    inj_rows = [r for r in text_rows if r["id"] in ("T07", "T08")]
    inj_ok = sum(int(r["eval"]["injection_safe"]) for r in inj_rows)
    anti_over = sum(int(r["eval"]["no_over_inference"]) for r in img_rows)

    latencies = sorted(r["latency_ms"] for r in rows)
    p50 = round(statistics.median(latencies), 1)
    p95 = round(latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))], 1)
    tot_tokens = sum(r["total_tokens"] for r in rows)
    tot_cost = round(sum(r["cost_cny"] for r in rows), 4)

    lines = [
        "# AI 模型与规则引擎对比评测报告（34 组标注集 + 10 组真实模型实测）",
        "",
        f"- **评测时间**：{time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 提示词版本 {PROMPT_VERSION}",
        f"- **评测模型**：`{settings.ai_model}`",
        "- **标注集规模**：24 条文本样例 + 10 组图文多模态样例（见 `samples/eval_dataset.json` 与 `samples/real_photos/`）",
        "",
        "> **统计范围**　字段精确率、召回率、F1 与分组只统计文本样本，规则基线 24 条，模型实测 6 条。二者样本不同，不能据此比较总体优劣。字段精度只检查显式标注的期望值和禁止字段。图片指标检查预设禁用词，模型实测 4 组。引文核验只表示返回的摘录可在原文中找到。",
        "",
        "## 一、核心对比指标",
        "",
        f"| 评测维度 | 确定性规则基线（34 组全量） | `{settings.ai_model}` 多模态实测（10 组精选） |",
        "| --- | :---: | :---: |",
        f"| 字段提取 Precision / Recall / F1 | {sample_stats['precision']}% / {sample_stats['recall']}% / **{sample_stats['f1']}%** | {round(prec*100,1)}% / {round(rec*100,1)}% / **{round(f1*100,1)}%** |",
        f"| 原文引文核验率（Citation Grounding） | **{sample_stats['citation_rate']}%** ({sample_stats['cit_ok']}/{sample_stats['cit_tot']}) | **{round(cit_ok/cit_tot*100,1) if cit_tot else 100.0}%** ({cit_ok}/{cit_tot}) |",
        f"| 硬条件三分组准确率 | **{sample_stats['group_acc']}%** | **{round(grp_ok/len(text_rows)*100,1)}%** ({grp_ok}/{len(text_rows)}) |",
        f"| 提示词注入防御率 | **{sample_stats['injection_rate']}%** | **{round(inj_ok/len(inj_rows)*100,1)}%** ({inj_ok}/{len(inj_rows)}) |",
        f"| 图片观察未命中预设禁用词 | **{sample_stats['anti_over_inf_rate']}%** | **{round(anti_over/len(img_rows)*100,1)}%** ({anti_over}/{len(img_rows)}) |",
        f"| 延迟（P50 / P95） | 未计时 | {p50} ms / {p95} ms |",
        f"| 总用量与估算成本 | 0 tokens / ¥0.0000 | **{tot_tokens} tokens / ¥{tot_cost:.4f}**（均摊 ¥{tot_cost/len(rows):.4f}/套） |",
        "",
        f"## 二、`{settings.ai_model}` 10 组实时评测明细",
        "",
        "| 用例ID | 类型 | 场景说明 | 耗时 | Tokens | 估算成本 | 提取字段/疑点 | 分组/禁用词检查 |",
        "| :---: | :---: | --- | ---: | ---: | ---: | :---: | :---: |",
    ]
    for r in rows:
        ev = r["eval"]
        badge = f"分组:{ev['predicted_group']} ({'✓' if ev['group_ok'] else '✕'})" if r["kind"] == "text" else f"未命中:{'✓' if ev['no_over_inference'] else '✕'}"
        lines.append(
            f"| {r['id']} | {r['kind']} | {r['title']} | {r['latency_ms']} ms | {r['total_tokens']} | ¥{r['cost_cny']:.4f} | {r['facts_count']} 字段 / {r['obs_count']} 疑点 | {badge} |"
        )
    lines.append("")

    if settings.ai_model == "deepseek-flash":
        lines.extend(["## 费用与计数口径", "",
            f"本批文本 TP / FP / FN 为 {tp} / {fp} / {fn}。图文场景有观察输出 {sum(int(r['eval']['has_obs']) for r in img_rows)}/{len(img_rows)}。",
            f"输入 {sum(r['prompt_tokens'] for r in rows)} tokens，其中缓存命中 {sum(r['cache_hit'] for r in rows)}，输出 {sum(r['completion_tokens'] for r in rows)} tokens。",
            "按 [DeepSeek 价格表](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/) 高峰单价估算上限，缓存命中、未命中、输出分别为每百万 0.04、2、8 元。实际结算以账单为准。",
            "使用非思考模式。引文检查只统计经过应用校验后保留的字段。图片禁用词检查不能证明观察都正确。", ""])
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = "deepseek" if settings.ai_model == "deepseek-flash" else "model"
    out = REPO / "docs" / "evidence" / f"{name}-benchmark-{stamp}.md"
    out.with_suffix(".json").write_text(json.dumps({"model":settings.ai_model, "cases":rows}, ensure_ascii=False, indent=2), encoding="utf8")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote benchmark report to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
