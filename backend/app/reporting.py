from datetime import datetime, timezone

GROUP_TITLES = {
    "pass": "满足硬条件",
    "review": "待核实",
    "fail": "不满足硬条件",
}
STATUS_LABELS = {
    "source_claim": "来源陈述",
    "user_confirmed": "已确认",
    "ai_inference": "模型推测",
    "disputed": "有冲突",
}


def _fmt(value) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, list):
        return "、".join(str(item) for item in value) or "无"
    if value == "whole":
        return "整租"
    if value == "shared":
        return "合租"
    return str(value)


def _local(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M")


def render_report(project, preference, cards, findings_by_listing, created_at, ai_mode: str) -> str:
    payload = preference.payload
    weights = payload.get("weights") or {}
    lines = [
        "# 选房报告：%s" % project.name,
        "",
        "- 生成时间：%s" % _local(created_at),
        "- 规则版本：%s" % cards[0]["score"]["rule_version"] if cards else "- 规则版本：1.0.0",
        "- 偏好版本：%s" % preference.version,
        "- 分析模式：%s" % ("样例规则，未调用外部模型" if ai_mode == "sample" else "外部模型提取，分数仍由规则计算"),
        "",
        "## 偏好",
        "",
        "- 月预算：%g 元" % payload["budget"],
        "- 通勤上限：%g 分钟" % payload["commute_limit_minutes"],
        "- 权重：成本 %g，通勤 %g，居住 %g，设施 %g"
        % (
            weights.get("cost", 0.35),
            weights.get("commute", 0.35),
            weights.get("living", 0.20),
            weights.get("amenities", 0.10),
        ),
        "",
        "分数来自确定性规则。模型只负责提取资料和提出疑点，不决定名次。未知费用不会按 0 元计算。",
        "",
    ]
    grouped = {"pass": [], "review": [], "fail": []}
    for card in cards:
        grouped[card["score"]["group"]].append(card)
    for key in ("pass", "review", "fail"):
        lines.append("## " + GROUP_TITLES[key])
        lines.append("")
        rows = grouped[key]
        if not rows:
            lines.append("这一组没有房源。")
            lines.append("")
            continue
        for index, card in enumerate(rows, start=1):
            score = card["score"]
            lines.append("### %d. %s" % (index, card["title"]))
            lines.append("")
            if score["insufficient"]:
                lines.append("- 资料不足，不把排序分解释成适配程度。")
            else:
                lines.append("- 保守排序分：%g" % score["rank_score"])
                lines.append("- 已知项适配分：%s" % ("资料不足" if score["fit"] is None else "%g" % score["fit"]))
                lines.append("- 信息完整度：%g%%" % round(score["coverage"] * 100, 1))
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
            lines.append("- 分项：")
            for item in score["items"]:
                shown = "未知" if not item["known"] else "%g" % item["score"]
                lines.append("  - %s：%s（权重 %g）。%s" % (item["label"], shown, item["weight"], item["detail"]))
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
    lines.append("这是课程演示用的启发式规则，不是经过用户研究校准的租房质量模型。报告生成后不再随房源修改而变化。")
    lines.append("")
    return "\n".join(lines)
