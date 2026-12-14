from datetime import datetime, timezone

from app.scoring import DIMENSIONS, RULE_VERSION, active_weights

GROUP_TITLES = {
    "pass": "满足硬条件",
    "review": "待核实",
    "fail": "不满足硬条件",
}


def _local(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M")


def render_report(project, preference, cards, findings_by_listing, created_at, ai_mode: str, comparison="") -> str:
    payload = preference.payload
    weights = active_weights(payload)
    history = {"sample": "仅样例规则", "manual": "无已完成的解析", "live": "外部模型", "mixed": "样例规则与外部模型"}
    lines = [
        "# 选房报告：%s" % project.name,
        "",
        "- 生成时间：%s" % _local(created_at),
        "- 规则版本：%s · 偏好版本：%s" % (RULE_VERSION, preference.version),
        "- 所选房源的历史解析方式：%s" % history[ai_mode],
        "",
        "## 偏好",
        "",
        "- 月预算：%g 元" % payload["budget"],
        "- 单程通勤%s：%g 分钟" % ("上限" if payload.get("commute_hard") else "目标（可超出）", payload["commute_limit_minutes"]),
        "- 生效权重：" + "，".join(f"{DIMENSIONS.get(key, '家电设施')} {weight:.2%}"
                              for key, weight in weights.items() if weight),
        "",
        "先核对硬条件，再按组内排序分比较。未知费用不会按 0 元计算。月支出只含月租与固定月费。",
        "",
    ]
    if comparison:
        lines.extend([comparison, ""])
    grouped = {"pass": [], "review": [], "fail": []}
    for card in cards:
        grouped[card["score"]["group"]].append(card)
    for key in ("pass", "review", "fail"):
        rows = grouped[key]
        if not rows:
            continue
        lines.extend(["## " + GROUP_TITLES[key], ""])
        for index, card in enumerate(rows, start=1):
            score = card["score"]
            lines.append("### %d. %s" % (index, card["title"]))
            lines.append("")
            for risk in card.get("risks", []):
                lines.append(f'- 风险核实（{risk["label"]}）原文提到「{risk["excerpt"]}」，{risk["action"]}。')
            if key != "pass":
                lines.append("- 暂不参与候选排名。")
            elif score["insufficient"]:
                lines.append("- 资料不足，不把排序分解释成适配程度。")
            else:
                lines.append("- 排序分：%g" % score["rank_score"])
                lines.append("- 已知项适配分 %g × 评分覆盖率 %g%% ≈ %g 分（覆盖率按权重计算）" %
                             (score["fit"], round(score["coverage"] * 100, 2), score["rank_score"]))
            if score["monthly_cost"] is None:
                lines.append("- 月度成本：未知")
            else:
                lines.append("- 月度成本：%g 元" % score["monthly_cost"])
            if card.get("rent") is not None:
                fee_text = "未知" if card.get("monthly_fees") is None else "%g 元" % card["monthly_fees"]
                lines.append("- 月租：%g 元；已知固定月费：%s" % (card["rent"], fee_text))
            lines.append("- 硬条件：")
            for item in score["hard"]:
                state = {"pass": "满足", "fail": "不满足", "unknown": "未知"}[item["status"]]
                lines.append("  - %s：%s。%s" % (item["label"], state, item["detail"]))
            lines.append("- 评分明细（未知项暂不贡献分数）：")
            for item in score["items"]:
                shown = "未知" if not item["known"] else "%g" % item["score"]
                lines.append("  - %s：%s（权重 %.2f%%）。%s" % (item["label"], shown, 100 * item["weight"], item["detail"]))
            findings = findings_by_listing.get(card["id"]) or []
            if findings:
                lines.append("- 疑点：")
                for finding in findings:
                    lines.append("  - %s %s" % (finding.observation, finding.limitation))
                    if finding.action:
                        lines.append("    - 核实：%s" % finding.action)
            else:
                lines.append("- 疑点：当前版本没有记录。")
            lines.append("")
    lines.append("## 局限")
    lines.append("")
    lines.append("评分反映当前偏好和已有资料。现场情况需另行核实，后续修改不会改写本报告。")
    lines.append("")
    return "\n".join(lines)
