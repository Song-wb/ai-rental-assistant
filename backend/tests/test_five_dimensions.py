"""Executable acceptance criteria for the five dimensions and the classroom demo."""
import hashlib
import json
from pathlib import Path

import pytest

from app.analyzer import need_claims, sample_analyze
from app.sample_data import COMMUTE_WEIGHTS, LISTINGS, SAMPLE_PREFERENCE
from app.scoring import DIMENSIONS, active_weights, commute_score, need_key, score_listing
from app.service import clean_preference, risk_checks


def sample(index):
    claims = sample_analyze(LISTINGS[index]["text"], 0, SAMPLE_PREFERENCE["needs"])["output"]["facts"]
    return {x["field"]: x["value"] for x in claims}


@pytest.mark.parametrize("levels,expected", [
    (SAMPLE_PREFERENCE["weights"], [71.75, 66.75]),
    (COMMUTE_WEIGHTS, [59.84, 75.47]),
    ({**SAMPLE_PREFERENCE["weights"], "cost": 4}, [51.88, 58.12]),
])
def test_deck_results(levels, expected):
    pref = clean_preference({**SAMPLE_PREFERENCE, "levels": levels})
    scores = [score_listing(sample(i), pref) for i in range(4)]
    assert [s["group"] for s in scores] == ["pass", "pass", "review", "fail"]
    assert [s["rank_score"] for s in scores[:2]] == expected
    assert [s["coverage"] for s in scores[:2]] == [1, 1]
    assert [d["label"] for d in scores[0]["dimensions"]] == list(DIMENSIONS.values())


@pytest.mark.parametrize("minutes,score", [(0,100),(20,90),(40,80),(50,40),(60,0),(90,0),(None,None)])
def test_time_curve(minutes,score):
    assert commute_score(40, minutes) == score


@pytest.mark.parametrize("value,group", [(True,"pass"),(False,"fail"),(None,"review")])
def test_custom_hard_condition_is_independent_of_weight(value,group):
    label = "至少租半年"
    pref = {**SAMPLE_PREFERENCE, "needs": [{"text":label, "dimension":"nearby", "hard":True}]}
    score = score_listing({**sample(0), need_key(label):value}, pref)
    assert score["group"] == group
    assert all(i["key"] != need_key(label) for i in score["items"])


def test_fixed_shares_and_no_credit_for_unknown():
    f = sample(0)
    del f[need_key("附近有超市")]
    result = score_listing(f, SAMPLE_PREFERENCE)
    assert result["coverage"] == 0.8 and result["rank_score"] == 51.75
    assert sum(i["weight"] for i in result["items"] if i["dimension"]=="living") == pytest.approx(.2)
    assert score_listing(sample(1), {**SAMPLE_PREFERENCE, "elevator_hard":True})["group"] == "fail"


@pytest.mark.parametrize("quote", ["整租，有独立卫浴。", "书房待确认", "附近有超市", "卧室宽敞。是否有书房？"])
def test_unsupported_need_is_unknown(quote):
    assert not need_claims([{"text":"有独立书房"}], quote, [{"index":0, "met":False, "excerpt":quote}])


def test_denial_and_invalid_indexes():
    rows = need_claims([{"text":"有独立书房"}], "没有书房", [
        {"index":1, "met":True, "excerpt":"没有书房"},
        {"index":0, "met":False, "excerpt":"没有书房"}])
    assert len(rows)==1 and rows[0]["value"] is False


def test_custom_requirement_round_trip(client):
    project = "/api/v1/projects/" + client.post("/api/v1/sample-project").json()["id"]
    pref = client.get(project).json()["preference"]
    pref.update(levels=COMMUTE_WEIGHTS, needs=pref["needs"] + [
        {"text":"必须有书房","dimension":"living","hard":True}])
    assert client.put(project + "/preferences",json=pref).status_code==200
    board = client.get(project).json()
    assert not board["groups"]["pass"]
    assert board["weights_in_use"]["commute"] == .5
    row = next(c for c in board["groups"]["review"] if c["title"] == "新江湾一居")
    url = "/api/v1/listings/" + row["id"]
    key = need_key("必须有书房")
    for value, group in [(True,"pass"),(False,"fail"),(None,"review")]:
        before = client.get(url).json()
        assert client.patch(url, json={"expected_revision":before["revision"], "confirm":{key:value}}).status_code==200
        assert client.get(url).json()["score"]["group"]==group
    assert "必须有书房" in client.get(url+"/checklist/export").text


def test_separate_risk_and_report(client):
    project = "/api/v1/projects/" + client.post("/api/v1/sample-project").json()["id"]
    before = client.get(project).json()
    card = before["groups"]["pass"][0]
    url = "/api/v1/listings/" + card["id"]
    data = client.get(url).json()
    text = data["text"] + "新装修，消防通道，转租，另收中介费。"
    assert len(risk_checks(text)) == 4
    client.patch(url,json={"expected_revision":data["revision"],"text":text})
    client.post(url+"/analysis-jobs")
    after = client.get(project).json()
    assert after["groups"]["pass"][0]["score"] == card["score"]
    report = client.post(project+"/reports",json={"listing_ids":[r["id"] for r in before["groups"]["pass"]]}).json()
    assert all(t in report["content"] for t in ["室内空气","消防","合同","额外收费","周边配套","居住环境",after["comparison"]])


@pytest.mark.parametrize("levels", [dict.fromkeys(DIMENSIONS,0),dict.fromkeys(DIMENSIONS,3),{"cost":1}])
def test_invalid_levels(client,levels):
    project = "/api/v1/projects/" + client.post("/api/v1/projects",json={"name":"条件校验"}).json()["id"]
    assert client.put(project+"/preferences",json={**SAMPLE_PREFERENCE,"levels":levels}).status_code == 400


def test_photo_sources():
    root = Path(__file__).resolve().parents[2]
    evidence = json.loads((root/"docs/evidence/real-photo-results.json").read_text(encoding="utf-8"))
    photos = root/"samples/real_photos"
    assert len(evidence["sources"])==7
    for file, source in evidence["sources"].items():
        assert hashlib.sha256((photos/file).read_bytes()).hexdigest() == source["sha256"]
    assert len(evidence["runs"])==10
    for row in evidence["runs"]:
        assert row["answers"] == [True,True,None]
        assert row["has_action"] and all(row["scene_terms"])
