import pytest

from app.sample_data import SAMPLE_PREFERENCE
from app.scoring import score_listing


@pytest.mark.parametrize("fees,group,left", [
    (None, "review", 900), (0, "pass", 900), (320, "pass", 580),
    (900, "pass", 0), (900.01, "fail", -0.01),
])
def test_budget_threshold(fees, group, left):
    score = score_listing({"rent": 6100, "monthly_fees": fees}, {**SAMPLE_PREFERENCE, "budget": 7000})
    assert score["group"] == group
    assert score["budget_margin"]["remaining"] == left
    assert (score["monthly_cost"] is None) == (fees is None)


@pytest.mark.parametrize("minutes,group", [(None, "review"), (40, "pass"), (41, "fail")])
def test_optional_commute_ceiling(minutes, group):
    facts = {"rent": 6000, "monthly_fees": 0, "commute_minutes": minutes}
    assert score_listing(facts, SAMPLE_PREFERENCE)["group"] == "pass"
    assert score_listing(facts, {**SAMPLE_PREFERENCE, "commute_hard": True})["group"] == group


def test_savings_uses_total_and_does_not_override_hard_limits():
    pref = {**SAMPLE_PREFERENCE, "prefer_savings": True}
    def score(rent, fees):
        return score_listing({"rent": rent, "monthly_fees": fees}, pref)
    assert score(5000, 0)["rank_score"] > score(4800, 500)["rank_score"]
    assert score(4800, None)["group"] == "review"
    assert score(8000, 1)["group"] == "fail"
    assert score(None, 8001)["group"] == "fail"


def test_explanation_and_report_order(client):
    project = client.post("/api/v1/sample-project").json()
    url = "/api/v1/projects/" + project["id"]
    board = client.get(url).json()
    review = board["groups"]["review"][0]
    assert "3000 元" in client.get("/api/v1/listings/" + review["id"] + "/checklist/export").text
    ids = [card["id"] for card in reversed(board["groups"]["pass"])] + [review["id"]]
    report = client.post(url + "/reports", json={"listing_ids": ids}).json()
    text = report["content"]
    assert text.index("衡山路") < text.index("新江湾")
    assert "仅样例规则" in text and "评分覆盖率" in text
    assert "3000 元" in text
    pref = {**board["preference"], "commute_hard": True, "prefer_savings": True}
    assert client.put(url + "/preferences", json=pref).status_code == 200
    board = client.get(url).json()
    assert board["preference"]["prefer_savings"] is True
    assert [row["title"] for row in board["groups"]["pass"]] == ["新江湾一居"]
    assert client.get("/api/v1/reports/" + report["id"]).json()["content"] == text


def test_inactive_weights_do_not_break_project_load(client):
    project = client.post("/api/v1/projects", json={"name": "空偏好"}).json()
    url = "/api/v1/projects/" + project["id"]
    pref = {"budget": 8000, "commute_limit_minutes": 40,
            "weights": {"cost": 0, "commute": 0, "living": 1, "amenities": 0}}
    assert client.put(url + "/preferences", json=pref).status_code == 400
    assert client.get(url).json()["preference"] is None


def test_three_amenities_rounding():
    pref = {**SAMPLE_PREFERENCE, "amenities": ["A", "B", "C"],
            "weights": {"cost": 0, "commute": 0, "living": 0, "amenities": 1}}
    score = score_listing({"amenities": ["A", "B", "C"]}, pref)
    assert score["rank_score"] == 100 and score["coverage"] == 1


def test_fee_preview_is_read_only_and_respects_other_constraints(client):
    pid = client.post("/api/v1/sample-project").json()["id"]
    url = "/api/v1/projects/" + pid
    board = client.get(url).json()
    listing = "/api/v1/listings/" + board["groups"]["review"][0]["id"]
    saved = client.get(listing).json()
    preview = listing + "/fee-preview?monthly_fees="
    result = client.get(preview + "3000").json()
    assert result["pass_rank"] == 1 and result["score"]["monthly_cost"] == 8000
    over = client.get(preview + "3000.01").json()
    assert over["pass_rank"] is None and over["score"]["group"] == "fail"
    assert client.get(preview + "-1").status_code == 400
    assert client.get(listing).json() == saved
    assert client.get(url).json()["telemetry"] == board["telemetry"]
    pref = {**board["preference"], "commute_hard": True, "commute_limit_minutes": 25}
    client.put(url + "/preferences", json=pref)
    assert client.get(preview + "320").json()["score"]["group"] == "fail"
