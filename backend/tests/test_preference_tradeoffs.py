"""Independent checks of preference changes and eligibility, without network access."""
import pytest

from app.sample_data import SAMPLE_PREFERENCE
from app.scoring import DIMENSIONS, active_weights, need_key, score_listing
from app.service import clean_preference, AppError

MARKET = need_key("附近有超市")
QUIET = need_key("卧室不临街")
BASE = {"rent": 6000, "monthly_fees": 0, "commute_minutes": 40,
        "area": 55, "elevator": True, "amenities": ["洗衣机"], MARKET: True, QUIET: True}


@pytest.mark.parametrize("focus", DIMENSIONS)
def test_each_level_profile_equals_manual_percentage(focus):
    levels = dict.fromkeys(DIMENSIONS, 1)
    levels[focus] = 4
    percentages = dict.fromkeys(DIMENSIONS, 12.5)
    percentages[focus] = 50
    automatic = clean_preference({**SAMPLE_PREFERENCE, "levels": levels})
    manual = clean_preference({**SAMPLE_PREFERENCE, "weights": percentages})
    assert active_weights(automatic)[focus] == .5
    for f in [BASE, {**BASE, "area": None, QUIET: False, "commute_minutes": 22}]:
        assert score_listing(f, automatic) == score_listing(f, manual)


@pytest.mark.parametrize("dimension,change", [
    ("cost", {"monthly_fees": 500}), ("commute", {"commute_minutes": 55}),
    ("living", {"elevator": False}), ("nearby", {MARKET: False}),
    ("environment", {QUIET: False}),
])
def test_more_weight_amplifies_only_relevant_difference(dimension, change):
    def gap(level):
        pref = clean_preference({**SAMPLE_PREFERENCE, "levels": {**SAMPLE_PREFERENCE["weights"], dimension: level}})
        return score_listing(BASE, pref)["rank_score"] - score_listing({**BASE, **change}, pref)["rank_score"]
    assert gap(0) == 0 < gap(1) < gap(2) < gap(4)


@pytest.mark.parametrize("field,requirement,denied", [
    ("commute_minutes", {"commute_hard": True}, 41),
    ("pets", {"pets_hard": True, "pets_required": True}, False),
    ("lease_type", {"lease_type": "whole", "lease_hard": True}, "shared"),
    ("elevator", {"elevator_hard": True}, False),
    (QUIET, {"needs": [{"dimension": "environment", "text": "卧室不临街", "hard": True}]}, False),
])
def test_zero_soft_weight_never_waives_hard_constraints(field, requirement, denied):
    pref = {**SAMPLE_PREFERENCE, **requirement, "weights": {"cost": 1}}
    unknown = score_listing({**BASE, field: None}, pref)
    failed = score_listing({**BASE, field: denied}, pref)
    assert unknown["rank_score"] == failed["rank_score"]
    assert (unknown["group"], failed["group"]) == ("review", "fail")


@pytest.mark.parametrize("label,dimension", [
    ("没有中介费","cost"), ("地铁直达","commute"), ("有独立书房","living"),
    ("附近有医院","nearby"), ("卧室朝小区内侧","environment"),
])
def test_add_one_need_without_stealing_other_dimensions(label,dimension):
    new = {"text":label, "dimension":dimension, "hard":False}
    pref = {**SAMPLE_PREFERENCE,"needs": [*SAMPLE_PREFERENCE["needs"],new]}
    missing, no, yes = [score_listing({**BASE,need_key(label):v},pref) for v in (None,False,True)]
    assert missing["coverage"] < no["coverage"] == yes["coverage"] == 1
    assert missing["rank_score"] == no["rank_score"] < yes["rank_score"]
    assert [d["weight"] for d in missing["dimensions"]] == pytest.approx([.2]*5)


@pytest.mark.parametrize("needs", [
    [{"text":"   ", "dimension":"living"}],
    [{"text":"需要车位", "dimension":"parking"}],
    [{"text":"附近有超市", "dimension":"nearby"}, {"text":" 附近有超市 ", "dimension":"living"}],
    [{"text":"一室\n二室", "dimension":"living"}],
])
def test_invalid_needs_are_rejected_before_scoring(needs):
    with pytest.raises(AppError):
        clean_preference({**SAMPLE_PREFERENCE,"needs":needs})
