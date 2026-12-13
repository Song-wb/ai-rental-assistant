"""Deterministic listing scores. The model never produces these numbers."""

from hashlib import sha256
from math import isfinite
from typing import Dict, List, Optional

from app.config import RULE_VERSION

DIMENSIONS = {"cost": "经济成本", "commute": "通勤交通", "living": "房屋条件",
              "nearby": "周边配套", "environment": "居住环境"}
DEFAULT_WEIGHTS = dict.fromkeys(DIMENSIONS, 1.0)
LEGACY_WEIGHTS = {"cost": 0.35, "commute": 0.35, "living": 0.20, "amenities": 0.10}

FIELD_LABELS = {
    "rent": "月租",
    "monthly_fees": "已知固定月费",
    "deposit": "押金",
    "payment": "付款方式",
    "location": "位置",
    "layout": "户型",
    "rooms": "房间数",
    "area": "面积",
    "floor": "楼层",
    "elevator": "电梯",
    "orientation": "朝向",
    "lease_type": "租赁方式",
    "pets": "宠物",
    "amenities": "设施",
    "commute_minutes": "通勤分钟",
    "commute_mode": "出行方式",
}

NUMBER_FIELDS = {"rent", "monthly_fees", "deposit", "rooms", "area", "commute_minutes"}
BOOL_FIELDS = {"elevator", "pets"}
LIST_FIELDS = {"amenities"}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def legacy(weights):
    return bool(weights and "amenities" in weights and not {"nearby", "environment"}.intersection(weights))


def normalize_weights(weights: Optional[Dict[str, float]]) -> Dict[str, float]:
    keys = LEGACY_WEIGHTS if legacy(weights) else DEFAULT_WEIGHTS
    if weights and set(weights) - keys.keys():
        raise ValueError("请检查评分维度")
    raw = {key: float((weights or keys).get(key, 0)) for key in keys}
    if any(not isfinite(value) or value < 0 for value in raw.values()):
        raise ValueError("权重不能为负数")
    total = sum(raw.values())
    if not isfinite(total) or total <= 0:
        raise ValueError("请至少选择一个在意的维度")
    return {key: value / total for key, value in raw.items()}


def need_key(text):
    return "need_" + sha256(text.encode("utf-8")).hexdigest()[:32]


def need_result(facts, need):
    return facts.get(need_key(need["text"]))


def commute_score(limit, minutes):
    if minutes is None:
        return None
    ratio = minutes / limit
    return round(max(0, 100 - 20 * ratio if ratio <= 1 else 80 * (3 - 2 * ratio)), 2)


def has_living_preferences(preference: dict) -> bool:
    if preference.get("min_rooms") or preference.get("min_area") or (preference.get("elevator_preferred") and not preference.get("elevator_hard")):
        return True
    lease = preference.get("lease_type") or "either"
    if lease in ("whole", "shared") and not preference.get("lease_hard"):
        return True
    if preference.get("pets_required") and not preference.get("pets_hard"):
        return True
    return False


def active_weights(preference: dict) -> Dict[str, float]:
    """Drop dimensions the user did not turn on, then normalize again."""
    base = normalize_weights(preference.get("weights"))
    selected = {"cost": base["cost"], "commute": base["commute"]}
    if has_living_preferences(preference):
        selected["living"] = base["living"]
    if preference.get("amenities"):
        key = "amenities" if legacy(base) else "living"
        selected[key] = base[key]
    for need in preference.get("needs", []):
        if not need["hard"] and not legacy(base):
            key = need["dimension"]
            selected[key] = base[key]
    total = sum(selected.values())
    if total <= 0:
        raise ValueError("请给至少一个有具体条件的维度设置重要程度")
    return {key: value / total for key, value in selected.items() if value > 0}


def plateau_score(limit: Optional[float], actual: Optional[float]) -> Optional[float]:
    """100 inside the limit, falling to 0 at 1.5 times the limit."""
    if limit is None or actual is None or limit <= 0:
        return None
    raw = (1.5 * limit - actual) / (0.5 * limit)
    return round(100.0 * clamp(raw, 0.0, 1.0), 2)


def _item(key, label, dimension, weight, score, detail) -> dict:
    known = score is not None
    return {
        "key": key,
        "label": label,
        "dimension": dimension,
        "weight": weight,
        "score": None if score is None else round(float(score), 2),
        "known": known,
        "detail": detail,
    }


def _living_items(facts: dict, preference: dict, share: float) -> List[dict]:
    specs = []
    if preference.get("min_rooms"):
        rooms = facts.get("rooms")
        score = None if rooms is None else (100 if rooms >= preference["min_rooms"] else 0)
        specs.append(("rooms", "房间数", score, "期望至少 %s 室" % preference["min_rooms"]))
    if preference.get("min_area"):
        area = facts.get("area")
        score = None if area is None else (100 if area >= preference["min_area"] else 0)
        specs.append(("area", "面积", score, "期望至少 %s㎡" % preference["min_area"]))
    if preference.get("elevator_preferred") and not preference.get("elevator_hard"):
        elevator = facts.get("elevator")
        score = None if elevator is None else (100 if elevator else 0)
        specs.append(("elevator", "电梯", score, "期望有电梯"))
    lease = preference.get("lease_type") or "either"
    if lease in ("whole", "shared") and not preference.get("lease_hard"):
        actual = facts.get("lease_type")
        score = None if actual is None else (100 if actual == lease else 0)
        label = "整租" if lease == "whole" else "合租"
        specs.append(("lease", "租赁方式", score, "期望" + label))
    if preference.get("pets_required") and not preference.get("pets_hard"):
        pets = facts.get("pets")
        score = None if pets is None else (100 if pets else 0)
        specs.append(("pets", "宠物", score, "期望允许宠物"))
    if not specs or share <= 0:
        return []
    each = share / len(specs)
    return [_item(key, label, "living", each, score, detail) for key, label, score, detail in specs]


def _amenity_items(facts: dict, preference: dict, share: float) -> List[dict]:
    wanted = [item for item in preference.get("amenities") or [] if item]
    if not wanted or share <= 0:
        return []
    known_list = facts.get("amenities")
    each = share / len(wanted)
    items = []
    for name in wanted:
        if known_list is None:
            score = None
            detail = "资料没有写明设施"
        else:
            score = 100 if name in known_list else 0
            detail = "资料列出的设施：" + ("、".join(known_list) if known_list else "无")
        items.append(_item("amenity:" + name, name, "amenities", each, score, detail))
    return items


def budget_margin(facts: dict, budget: float) -> dict:
    """A bound on the missing amount, never an imputed charge."""
    rent, fees = facts.get("rent"), facts.get("monthly_fees")
    if rent is None and fees is None:
        return {"remaining": None, "missing": "both"}
    missing = "rent" if rent is None else "monthly_fees" if fees is None else None
    known = round(sum(v for v in (rent, fees) if v is not None), 2)
    return {"remaining": round(budget - known, 2), "missing": missing}


def hard_constraints(facts: dict, preference: dict) -> List[dict]:
    checks = []
    budget = float(preference["budget"])
    fees = facts.get("monthly_fees")
    margin = budget_margin(facts, budget)
    left = margin["remaining"]
    if left is None:
        status, detail = "unknown", "请确认月租和每月固定费用"
    elif left < 0:
        status = "fail"
        detail = f"已知费用至少超预算 {abs(left):g} 元" if margin["missing"] else f"每月超预算 {abs(left):g} 元"
    elif margin["missing"]:
        label = "固定月费" if fees is None else "月租"
        status, detail = "unknown", f"请确认{label}，不超过 {left:g} 元才符合预算"
    else:
        status, detail = "pass", f"每月预算还剩 {left:g} 元" if left else "刚好达到月预算"
    checks.append({"key": "budget", "label": "月预算", "status": status, "detail": detail})

    if preference.get("commute_hard"):
        minutes = facts.get("commute_minutes")
        limit = preference["commute_limit_minutes"]
        if minutes is None:
            status, detail = "unknown", f"请确认单程通勤是否在 {limit:g} 分钟内"
        elif minutes > limit:
            status, detail = "fail", f"单程通勤超出上限 {minutes - limit:g} 分钟"
        else:
            status, detail = "pass", f"单程通勤 {minutes:g} 分钟，符合上限"
        checks.append({"key": "commute", "label": "单程通勤", "status": status, "detail": detail})

    if preference.get("lease_hard") and preference.get("lease_type") in ("whole", "shared"):
        expected = preference["lease_type"]
        actual = facts.get("lease_type")
        label = "整租" if expected == "whole" else "合租"
        if actual is None:
            status, detail = "unknown", "租赁方式未知，不能确认是否为" + label
        elif actual == expected:
            status, detail = "pass", "租赁方式符合：" + label
        else:
            status, detail = "fail", "租赁方式不符合，期望" + label
        checks.append({"key": "lease", "label": "租赁方式", "status": status, "detail": detail})

    if preference.get("pets_required") and preference.get("pets_hard"):
        pets = facts.get("pets")
        if pets is None:
            status, detail = "unknown", "没有写明是否允许宠物"
        elif pets:
            status, detail = "pass", "资料写明允许宠物"
        else:
            status, detail = "fail", "资料写明不允许宠物"
        checks.append({"key": "pets", "label": "宠物", "status": status, "detail": detail})
    mandatory = [(need_key(n["text"]), n["text"]) for n in preference.get("needs", []) if n["hard"]]
    if preference.get("elevator_preferred") and preference.get("elevator_hard"):
        mandatory.append(("elevator", "有电梯"))
    for key, label in mandatory:
        value = facts.get(key)
        status = "unknown" if value is None else "pass" if value else "fail"
        prefix = {"unknown": "请确认是否满足", "pass": "已满足", "fail": "不满足"}[status]
        checks.append({"key": key, "label": label, "status": status, "detail": f"{prefix}「{label}」"})
    return checks


def _group(checks: List[dict]) -> str:
    if any(item["status"] == "fail" for item in checks):
        return "fail"
    if any(item["status"] == "unknown" for item in checks):
        return "review"
    return "pass"


def _dimensions(items: List[dict], old: bool) -> List[dict]:
    labels = {"cost": "成本", "commute": "通勤", "living": "居住", "amenities": "设施"} if old else DIMENSIONS
    rows = []
    for key in labels:
        subset = [item for item in items if item["dimension"] == key]
        if not subset:
            rows.append({"key": key, "label": labels[key], "score": None, "known": False, "weight": 0})
            continue
        known = [item for item in subset if item["known"]]
        weight = sum(item["weight"] for item in subset)
        known_weight = sum(item["weight"] for item in known)
        if not known_weight:
            score = None
        else:
            score = round(sum(item["weight"] * item["score"] for item in known) / known_weight, 2)
        rows.append(
            {
                "key": key,
                "label": labels[key],
                "score": score,
                "known": bool(known),
                "weight": weight,
            }
        )
    return rows


def score_listing(facts: dict, preference: dict) -> dict:
    weights = active_weights(preference)
    old = legacy(preference.get("weights"))
    rent = facts.get("rent")
    fees = facts.get("monthly_fees")
    cost = None if rent is None or fees is None else round(rent + fees, 2)
    cost_score = plateau_score(float(preference["budget"]), cost)
    if cost is None:
        cost_detail = "月租或固定月费未知，成本分不计算"
    else:
        cost_detail = "月度成本 %g 元，预算 %g 元" % (cost, preference["budget"])

    if cost is not None and (not old or preference.get("prefer_savings")):
        cost_score = round(100 * clamp(1 - cost / preference["budget"], 0, 1), 2)
        cost_detail += "，按剩余预算占比计分（最低 0 分）"

    commute = facts.get("commute_minutes")
    time_score = (plateau_score if old else commute_score)(float(preference["commute_limit_minutes"]), commute)
    if commute is None:
        commute_detail = "通勤分钟数未知"
    else:
        commute_detail = "%g 分钟，目标 %g 分钟" % (commute, preference["commute_limit_minutes"])

    items = []
    if weights.get("cost", 0) > 0:
        items.append(_item("cost", "成本", "cost", weights["cost"], cost_score, cost_detail))
    if weights.get("commute", 0) > 0:
        items.append(_item("commute", "通勤", "commute", weights["commute"], time_score, commute_detail))
    items.extend(_living_items(facts, preference, weights.get("living", 0)))
    if old:
        items.extend(_amenity_items(facts, preference, weights.get("amenities", 0)))
    else:
        appliances = _amenity_items(facts, preference, weights.get("living", 0))
        for item in appliances:
            item["dimension"] = "living"
        items.extend(appliances)
        for need in preference.get("needs", []):
            dim = need["dimension"]
            if need["hard"] or not weights.get(dim):
                continue
            value = need_result(facts, need)
            detail = "待核实" if value is None else "满足" if value else "不满足"
            items.append(_item(need_key(need["text"]), need["text"], dim, 0,
                               None if value is None else 100 if value else 0, detail))
        # One fixed share per dimension, regardless of how many conditions it contains.
        for key, share in weights.items():
            parts = [item for item in items if item["dimension"] == key]
            for item in parts:
                item["weight"] = share / len(parts)

    known = [item for item in items if item["known"]]
    total = sum(item["weight"] for item in items)
    covered = sum(item["weight"] for item in known)
    points = sum(item["weight"] * item["score"] for item in known)
    coverage = round(covered / total, 4) if total else 0
    rank = round(points / total, 2) if total else 0
    fit = round(points / covered, 2) if covered else None
    checks = hard_constraints(facts, preference)
    return {
        "rule_version": RULE_VERSION,
        "group": _group(checks),
        "hard": checks,
        "items": items,
        "dimensions": _dimensions(items, old),
        "coverage": coverage,
        "fit": fit,
        "rank_score": rank,
        "monthly_cost": cost,
        "budget_margin": budget_margin(facts, float(preference["budget"])),
        "insufficient": coverage <= 0,
    }


def coerce_field(field: str, value):
    if field not in FIELD_LABELS:
        raise ValueError("不认识的字段：" + field)
    if value is None or value == "":
        return None
    if field in NUMBER_FIELDS:
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(FIELD_LABELS[field] + "需要是数字")
        if number < 0 or number != number or number in (float("inf"), float("-inf")):
            raise ValueError(FIELD_LABELS[field] + "不能是负数")
        if field in ("rooms",):
            if int(number) != number:
                raise ValueError("房间数需要是整数")
            return int(number)
        return round(number, 2)
    if field in BOOL_FIELDS:
        if isinstance(value, bool):
            return value
        if value in ("true", "yes", "有", "允许", "1", 1):
            return True
        if value in ("false", "no", "无", "不允许", "0", 0):
            return False
        raise ValueError(FIELD_LABELS[field] + "只能是有或无")
    if field == "lease_type":
        mapping = {"whole": "whole", "shared": "shared", "整租": "whole", "合租": "shared"}
        if value not in mapping:
            raise ValueError("租赁方式只能是整租或合租")
        return mapping[value]
    if field in LIST_FIELDS:
        if isinstance(value, str):
            parts = [part.strip() for part in value.replace("，", ",").split(",")]
            return [part for part in parts if part]
        if isinstance(value, list):
            return [str(part).strip() for part in value if str(part).strip()]
        raise ValueError("设施需要是列表")
    return str(value).strip()
