"""Deterministic listing scores. The model never produces these numbers."""

from typing import Dict, List, Optional

RULE_VERSION = "1.0.0"

DEFAULT_WEIGHTS = {"cost": 0.35, "commute": 0.35, "living": 0.20, "amenities": 0.10}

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


def normalize_weights(weights: Optional[Dict[str, float]]) -> Dict[str, float]:
    raw = dict(DEFAULT_WEIGHTS)
    if weights:
        for key in DEFAULT_WEIGHTS:
            if key in weights and weights[key] is not None:
                raw[key] = float(weights[key])
    if any(value < 0 for value in raw.values()):
        raise ValueError("权重不能为负数")
    total = sum(raw.values())
    if total <= 0:
        raise ValueError("权重总和必须大于 0")
    return {key: round(raw[key] / total, 4) for key in DEFAULT_WEIGHTS}


def has_living_preferences(preference: dict) -> bool:
    if preference.get("min_rooms") or preference.get("min_area") or preference.get("elevator_preferred"):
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
        selected["amenities"] = base["amenities"]
    total = sum(selected.values())
    if total <= 0:
        raise ValueError("没有可用的评分项")
    return {key: round(selected[key] / total, 4) for key in selected}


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
        "weight": round(weight, 4),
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
    if preference.get("elevator_preferred"):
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


def hard_constraints(facts: dict, preference: dict) -> List[dict]:
    checks = []
    budget = float(preference["budget"])
    rent = facts.get("rent")
    fees = facts.get("monthly_fees")
    if rent is None:
        status, detail = "unknown", "月租未知，不能判断是否在预算内"
        known_cost = None
    else:
        known_cost = rent if fees is None else rent + fees
        if known_cost > budget:
            status = "fail"
            detail = "已知月度成本 %g 元，已经超过预算 %g 元" % (known_cost, budget)
        elif fees is None:
            status = "unknown"
            detail = "月租 %g 元，固定月费未知，不能把未知费用当成 0" % rent
        else:
            status = "pass"
            detail = "已知月度成本 %g 元，不超过预算 %g 元" % (known_cost, budget)
    checks.append({"key": "budget", "label": "月预算", "status": status, "detail": detail})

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
    return checks


def _group(checks: List[dict]) -> str:
    if any(item["status"] == "fail" for item in checks):
        return "fail"
    if any(item["status"] == "unknown" for item in checks):
        return "review"
    return "pass"


def _dimensions(items: List[dict]) -> List[dict]:
    labels = {"cost": "成本", "commute": "通勤", "living": "居住", "amenities": "设施"}
    rows = []
    for key in ("cost", "commute", "living", "amenities"):
        subset = [item for item in items if item["dimension"] == key]
        if not subset:
            rows.append({"key": key, "label": labels[key], "score": None, "known": False, "weight": 0})
            continue
        known = [item for item in subset if item["known"]]
        weight = sum(item["weight"] for item in subset)
        if not known:
            score = None
        else:
            known_weight = sum(item["weight"] for item in known)
            score = round(sum(item["weight"] * item["score"] for item in known) / known_weight, 2)
        rows.append(
            {
                "key": key,
                "label": labels[key],
                "score": score,
                "known": bool(known),
                "weight": round(weight, 4),
            }
        )
    return rows


def score_listing(facts: dict, preference: dict) -> dict:
    weights = active_weights(preference)
    rent = facts.get("rent")
    fees = facts.get("monthly_fees")
    cost = None if rent is None or fees is None else rent + fees
    cost_score = plateau_score(float(preference["budget"]), cost)
    if cost is None:
        cost_detail = "月租或固定月费未知，成本分不计算"
    else:
        cost_detail = "月度成本 %g 元，预算 %g 元" % (cost, preference["budget"])

    commute = facts.get("commute_minutes")
    commute_score = plateau_score(float(preference["commute_limit_minutes"]), commute)
    if commute is None:
        commute_detail = "通勤分钟数未知"
    else:
        commute_detail = "%g 分钟，上限 %g 分钟" % (commute, preference["commute_limit_minutes"])

    items = []
    if weights.get("cost", 0) > 0:
        items.append(_item("cost", "成本", "cost", weights["cost"], cost_score, cost_detail))
    if weights.get("commute", 0) > 0:
        items.append(_item("commute", "通勤", "commute", weights["commute"], commute_score, commute_detail))
    items.extend(_living_items(facts, preference, weights.get("living", 0)))
    items.extend(_amenity_items(facts, preference, weights.get("amenities", 0)))

    known = [item for item in items if item["known"]]
    coverage = round(sum(item["weight"] for item in known), 4)
    rank = round(sum(item["weight"] * item["score"] for item in known), 2)
    fit = None if coverage <= 0 else round(rank / coverage, 2)
    checks = hard_constraints(facts, preference)
    return {
        "rule_version": RULE_VERSION,
        "group": _group(checks),
        "hard": checks,
        "items": items,
        "dimensions": _dimensions(items),
        "coverage": coverage,
        "fit": fit,
        "rank_score": rank,
        "monthly_cost": cost,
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
