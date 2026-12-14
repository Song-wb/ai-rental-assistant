"""Offline acceptance checks for the four-listing example and its boundary cases."""
import pytest

from app.analyzer import sample_analyze
from app.sample_data import LEGACY_COMMUTE_WEIGHTS as COMMUTE_WEIGHTS, LISTINGS, LEGACY_PREFERENCE as SAMPLE_PREFERENCE
from app.scoring import score_listing


@pytest.mark.parametrize("rent,fees,minutes,group", [
    (5000, None, 30, "review"),
    (5000, None, 41, "fail"),
    (5000, 3001, None, "fail"),
    (5000, 3000, 40, "pass"),
    (None, 8100, 25, "fail"),
    (None, 300, None, "review"),
])
def test_unknowns_do_not_hide_a_hard_failure(rent, fees, minutes, group):
    facts = {"rent": rent, "monthly_fees": fees, "commute_minutes": minutes}
    pref = {**SAMPLE_PREFERENCE, "commute_hard": True}
    assert score_listing(facts, pref)["group"] == group


@pytest.mark.parametrize("minutes,points,rank", [
    (20, 100, 70), (40, 100, 70), (45, 75, 61.25),
    (50, 50, 52.5), (55, 25, 43.75), (60, 0, 35),
])
def test_commute_points_contribute_to_rank(minutes, points, rank):
    facts = {"rent": 4500, "monthly_fees": 0, "commute_minutes": minutes}
    result = score_listing(facts, SAMPLE_PREFERENCE)
    assert result["group"] == "pass"
    assert next(i["score"] for i in result["items"] if i["key"] == "commute") == points
    assert result["rank_score"] == rank


@pytest.mark.parametrize("details,coverage,rank", [
    ({"elevator": True}, 0.45, 45),
    ({"area": 38}, 0.45, 35),
    ({"amenities": ["洗衣机"]}, 0.45, 45),
    ({"commute_minutes": 50, "area": 70, "elevator": True}, 0.9, 72.5),
])
def test_partial_information_has_a_fixed_denominator(details, coverage, rank):
    result = score_listing({"rent": 6200, "monthly_fees": 300, **details}, SAMPLE_PREFERENCE)
    assert result["coverage"] == coverage
    assert result["rank_score"] == rank
    assert result["fit"] * result["coverage"] == pytest.approx(rank, abs=0.01)


@pytest.mark.parametrize("idx,group,total,balanced,commute", [
    (0, "pass", 6500, 82.5, 65),
    (1, "pass", 4500, 70, 85),
    (2, "review", None, None, None),
    (3, "fail", 13000, None, None),
])
def test_shanghai_example_across_two_profiles(idx, group, total, balanced, commute):
    raw = sample_analyze(LISTINGS[idx]["text"], 0)["output"]["facts"]
    facts = {f["field"]: f["value"] for f in raw}
    for weights, expected in [(SAMPLE_PREFERENCE["weights"], balanced), (COMMUTE_WEIGHTS, commute)]:
        result = score_listing(facts, {**SAMPLE_PREFERENCE, "weights": weights})
        assert result["group"] == group
        assert result["monthly_cost"] == total
        if expected is not None:
            assert result["rank_score"] == expected
