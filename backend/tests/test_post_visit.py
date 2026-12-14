"""The four-listing example, with one verified fact changed after a viewing."""
import pytest

from app.scoring import need_key


@pytest.fixture
def viewing(client):
    project = "/api/v1/projects/" + client.post("/api/v1/sample-project").json()["id"]
    before = client.get(project).json()
    first = before["groups"]["pass"][0]
    return project, before, "/api/v1/listings/" + first["id"]


def confirm(client, url, fields):
    revision = client.get(url).json()["revision"]
    response = client.patch(url, json={"expected_revision": revision, "confirm": fields})
    assert response.status_code == 200, response.text


def test_viewing_reorders_without_changing_weights_or_previous_report(client, viewing):
    project, before, url = viewing
    first, second = before["groups"]["pass"]
    assert [first["score"]["rank_score"], second["score"]["rank_score"]] == [71.75, 66.75]
    selection = {"listing_ids": [first["id"], second["id"]]}
    old = client.post(project + "/reports", json=selection).json()
    key = need_key("卧室不临街")
    confirm(client, url, {key: False})
    after = client.get(project).json()
    assert after["preference"] == before["preference"]
    assert after["weights_in_use"] == before["weights_in_use"]
    new_first, new_second = after["groups"]["pass"]
    assert new_first == second
    assert new_second["id"] == first["id"]
    assert new_second["score"]["rank_score"] == 51.75
    assert new_second["score"]["coverage"] == 1
    assert after["groups"]["review"] == before["groups"]["review"]
    assert after["groups"]["fail"] == before["groups"]["fail"]
    assert after["telemetry"]["tokens"] == before["telemetry"]["tokens"]
    current = client.post(project + "/reports", json=selection).json()
    assert "51.75" in current["content"] and "71.75" in old["content"]
    assert client.get("/api/v1/reports/" + old["id"] + "/export").text == old["content"]


def test_observation_is_not_a_fact_until_confirmed_and_survives_reanalysis(client, viewing):
    _, before, url = viewing
    initial = client.get(url).json()
    note = initial["checklist"][0]
    saved = client.patch("/api/v1/checklist-items/" + note["id"],
                         json={"note": "卧室窗外是马路", "result_status": "confirmed"})
    assert saved.status_code == 200
    assert client.get(url).json()["score"] == before["groups"]["pass"][0]["score"]
    key = need_key("卧室不临街")
    confirm(client, url, {key: False})
    assert client.post(url + "/analysis-jobs").is_success
    updated = client.get(url).json()
    assert updated["text"] == initial["text"]
    field = next(f for f in updated["fields"] if f["field"] == key)
    assert field["value"] is False and field["status"] == "user_confirmed"
    assert updated["score"]["rank_score"] == 51.75
    assert any(item["note"] == "卧室窗外是马路" for item in updated["checklist"])


def test_verified_failure_of_mandatory_need_removes_candidate(client, viewing):
    project, before, url = viewing
    pref = before["preference"]
    next(n for n in pref["needs"] if n["text"] == "卧室不临街")["hard"] = True
    assert client.put(project + "/preferences", json=pref).is_success
    confirm(client, url, {need_key("卧室不临街"): False})
    groups = client.get(project).json()["groups"]
    assert [r["title"] for r in groups["pass"]] == ["新江湾一居"]
    assert "衡山路两居" in [r["title"] for r in groups["fail"]]


@pytest.mark.parametrize("fees,expected", [(0, "pass"), (3000, "pass"), (3001, "fail")])
def test_post_visit_fixed_fees_resolve_unknown_cost(client, viewing, fees, expected):
    project, before, _ = viewing
    card = before["groups"]["review"][0]
    confirm(client, "/api/v1/listings/" + card["id"], {"monthly_fees": fees})
    groups = client.get(project).json()["groups"]
    updated = next(item for item in groups[expected] if item["id"] == card["id"])
    assert updated["score"]["monthly_cost"] == 5000 + fees
    assert not groups["review"]
