"""API boundary, optimistic locking, crash recovery, image security, and isolation tests."""

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image


def _make_image_bytes(fmt: str, size=(640, 480), with_exif=False) -> bytes:
    img = Image.new("RGB", size, (210, 220, 230))
    buf = BytesIO()
    if with_exif and fmt == "JPEG":
        exif = Image.Exif()
        exif[0x010F] = "SecretCameraMake"
        exif[0x0131] = "SecretGPSApp"
        img.save(buf, format="JPEG", exif=exif)
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def _create_project_with_pref(client: TestClient, **pref_overrides):
    proj = client.post("/api/v1/projects", json={"name": "边界测试项目", "city": "上海"}).json()
    pref = {
        "budget": 8000,
        "commute_limit_minutes": 40,
        "lease_type": "either",
        "lease_hard": False,
        "min_area": 40,
        "elevator_preferred": True,
        "amenities": ["洗衣机"],
        "weights": {"cost": 0.35, "commute": 0.35, "living": 0.2, "amenities": 0.1},
        **pref_overrides,
    }
    res = client.put(f"/api/v1/projects/{proj['id']}/preferences", json=pref)
    assert res.status_code == 200, res.text
    return proj["id"]


def test_optimistic_lock_returns_409_on_stale_revision(client: TestClient):
    pid = _create_project_with_pref(client)
    created = client.post(
        f"/api/v1/projects/{pid}/listings",
        json={"title": "并发测试", "text": "整租，月租5000元，无物业费。"},
    ).json()
    ok = client.patch(
        f"/api/v1/listings/{created['id']}",
        json={"expected_revision": 1, "confirm": {"rent": 5200}},
    )
    assert ok.status_code == 200
    assert ok.json()["revision"] == 2

    stale = client.patch(
        f"/api/v1/listings/{created['id']}",
        json={"expected_revision": 1, "confirm": {"rent": 9999}},
    )
    assert stale.status_code == 409
    body = stale.json()
    assert {"code", "message", "request_id"} <= set(body.keys())
    detail = client.get(f"/api/v1/listings/{created['id']}").json()
    rent = next(f for f in detail["fields"] if f["field"] == "rent")
    assert rent["value"] == 5200


def test_text_edit_preserves_user_confirmed_but_drops_old_source_claims(client: TestClient):
    pid = _create_project_with_pref(client)
    created = client.post(
        f"/api/v1/projects/{pid}/listings",
        json={"title": "改文案测试", "text": "整租，月租5000元，物业费200元，通勤约25分钟。"},
    ).json()
    client.post(f"/api/v1/listings/{created['id']}/analysis-jobs")
    detail1 = client.get(f"/api/v1/listings/{created['id']}").json()
    # User manually confirms rent = 5100
    client.patch(
        f"/api/v1/listings/{created['id']}",
        json={"expected_revision": detail1["revision"], "confirm": {"rent": 5100}},
    )
    detail2 = client.get(f"/api/v1/listings/{created['id']}").json()
    # Now user edits text without re-analyzing
    client.patch(
        f"/api/v1/listings/{created['id']}",
        json={"expected_revision": detail2["revision"], "text": "整租，月租6000元，通勤约30分钟。"},
    )
    detail3 = client.get(f"/api/v1/listings/{created['id']}").json()
    fields = {f["field"]: f for f in detail3["fields"]}
    assert fields["rent"]["value"] == 5100
    assert fields["rent"]["status"] == "user_confirmed"
    # Old source_claim commute from previous revision is cleared until re-analyzed
    assert fields["commute_minutes"]["value"] is None


def test_duplicate_active_analysis_job_is_deduplicated(client: TestClient):
    pid = _create_project_with_pref(client)
    created = client.post(
        f"/api/v1/projects/{pid}/listings",
        json={"title": "防重复计费", "text": "整租，月租5000元。"},
    ).json()
    from app.database import SessionLocal
    from app.models import AnalysisJob

    # Seed an active running job directly to simulate in-flight execution
    db = SessionLocal()
    active = AnalysisJob(
        listing_id=created["id"],
        input_revision=1,
        input_hash="abc",
        input_text="整租，月租5000元。",
        status="running",
    )
    db.add(active)
    db.commit()
    active_id = active.id
    db.close()

    res = client.post(f"/api/v1/listings/{created['id']}/analysis-jobs")
    assert res.status_code == 200
    assert res.json()["id"] == active_id


def test_recover_jobs_marks_interrupted_jobs_failed_and_keeps_confirmed_facts(client: TestClient):
    pid = _create_project_with_pref(client)
    created = client.post(
        f"/api/v1/projects/{pid}/listings",
        json={"title": "重启恢复", "text": "整租，月租5000元。", "fields": {"rent": 5400}},
    ).json()
    from app.database import SessionLocal
    from app.models import AnalysisJob
    from app.service import recover_jobs

    db = SessionLocal()
    stuck = AnalysisJob(
        listing_id=created["id"],
        input_revision=1,
        input_hash="abc",
        input_text="整租，月租5000元。",
        status="running",
    )
    db.add(stuck)
    db.commit()
    stuck_id = stuck.id
    recover_jobs(db)
    db.commit()
    db.close()

    job = client.get(f"/api/v1/analysis-jobs/{stuck_id}").json()
    assert job["status"] == "failed"
    assert job["error_code"] == "interrupted"
    detail = client.get(f"/api/v1/listings/{created['id']}").json()
    rent = next(f for f in detail["fields"] if f["field"] == "rent")
    assert rent["value"] == 5400


def test_image_upload_transcodes_png_webp_downscales_strips_exif_and_cleans_disk(client: TestClient):
    pid = _create_project_with_pref(client)
    created = client.post(
        f"/api/v1/projects/{pid}/listings",
        json={"title": "图片安全测试", "text": "整租，月租5000元。"},
    ).json()
    lid = created["id"]

    # Oversized JPEG with EXIF metadata -> downscaled to <=1600 and EXIF stripped
    big_jpg = _make_image_bytes("JPEG", size=(2400, 1800), with_exif=True)
    r1 = client.post(f"/api/v1/listings/{lid}/sources", files={"file": ("big.jpg", big_jpg, "image/jpeg")})
    assert r1.status_code == 200

    # PNG and WEBP accepted and transcoded to JPEG
    r2 = client.post(f"/api/v1/listings/{lid}/sources", files={"file": ("p.png", _make_image_bytes("PNG"), "image/png")})
    r3 = client.post(f"/api/v1/listings/{lid}/sources", files={"file": ("w.webp", _make_image_bytes("WEBP"), "image/webp")})
    assert r2.status_code == 200
    assert r3.status_code == 200

    detail = client.get(f"/api/v1/listings/{lid}").json()
    assert len(detail["images"]) == 3
    img_res = client.get(detail["images"][0]["url"])
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/jpeg"
    served = Image.open(BytesIO(img_res.content))
    assert max(served.size) <= 1600
    assert len(served.getexif()) == 0

    from app.main import app

    upload_dir: Path = app.state.settings.upload_dir
    files_before = list(upload_dir.glob("*.jpg"))
    assert len(files_before) == 3

    del_res = client.delete(f"/api/v1/listings/{lid}")
    assert del_res.status_code == 204
    assert list(upload_dir.glob("*.jpg")) == []


def test_image_upload_rejects_svg_spoofed_text_oversized_and_sixth_image(client: TestClient):
    pid = _create_project_with_pref(client)
    lid = client.post(
        f"/api/v1/projects/{pid}/listings",
        json={"title": "非法文件拦截", "text": "整租，月租5000元。"},
    ).json()["id"]

    svg_res = client.post(
        f"/api/v1/projects/{pid}" if False else f"/api/v1/listings/{lid}/sources",
        files={"file": ("xss.svg", b"<svg><script>alert(1)</script></svg>", "image/svg+xml")},
    )
    assert svg_res.status_code == 400

    spoof_res = client.post(
        f"/api/v1/listings/{lid}/sources",
        files={"file": ("fake.jpg", b"not an image at all", "image/jpeg")},
    )
    assert spoof_res.status_code == 400

    huge_res = client.post(
        f"/api/v1/listings/{lid}/sources",
        files={"file": ("huge.jpg", b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 10), "image/jpeg")},
    )
    assert huge_res.status_code == 400

    jpg = _make_image_bytes("JPEG")
    for idx in range(5):
        ok = client.post(f"/api/v1/listings/{lid}/sources", files={"file": (f"{idx}.jpg", jpg, "image/jpeg")})
        assert ok.status_code == 200
    sixth = client.post(f"/api/v1/listings/{lid}/sources", files={"file": ("6.jpg", jpg, "image/jpeg")})
    assert sixth.status_code == 400


def test_comparison_and_report_validation_and_cross_project_isolation(client: TestClient):
    p1 = _create_project_with_pref(client)
    p2 = _create_project_with_pref(client)
    ids_p1 = [
        client.post(f"/api/v1/projects/{p1}/listings", json={"title": f"房{i}", "text": "月租5000元"}).json()["id"]
        for i in range(6)
    ]
    l_p2 = client.post(f"/api/v1/projects/{p2}/listings", json={"title": "别项目房", "text": "月租5000元"}).json()["id"]

    assert client.post(f"/api/v1/projects/{p1}/comparisons", json={"listing_ids": []}).status_code == 400
    assert client.post(f"/api/v1/projects/{p1}/comparisons", json={"listing_ids": ids_p1}).status_code == 400
    assert client.post(f"/api/v1/projects/{p1}/comparisons", json={"listing_ids": [ids_p1[0], l_p2]}).status_code == 400
    assert client.post(f"/api/v1/projects/{p1}/reports", json={"listing_ids": [l_p2]}).status_code == 400


def test_invalid_preferences_checklist_and_error_envelope(client: TestClient):
    pid = client.post("/api/v1/projects", json={"name": "校验", "city": "上海"}).json()["id"]
    bad_prefs = [
        {"budget": 0, "commute_limit_minutes": 40},
        {"budget": 8000, "commute_limit_minutes": -5},
        {"budget": 8000, "commute_limit_minutes": 40, "weights": {"cost": -0.1, "commute": 1, "living": 0, "amenities": 0}},
        {"budget": 8000, "commute_limit_minutes": 40, "weights": {"cost": 0, "commute": 0, "living": 0, "amenities": 0}},
        {"budget": 8000, "commute_limit_minutes": 40, "lease_type": "villa"},
    ]
    for payload in bad_prefs:
        res = client.put(f"/api/v1/projects/{pid}/preferences", json=payload)
        assert res.status_code == 400
        body = res.json()
        assert {"code", "message", "request_id"} <= set(body.keys())
        assert "X-Request-Id" in res.headers

    # 404 & 422 envelope
    r404 = client.get("/api/v1/listings/nonexistent-id")
    assert r404.status_code == 404
    assert r404.json()["request_id"]
    r422 = client.post("/api/v1/projects", json={"city": "上海"})
    assert r422.status_code == 422
    assert r422.json()["code"] == "validation"

    # Checklist status validation & checked_at toggling
    lid = client.post(f"/api/v1/projects/{pid}/listings", json={"title": "清单", "text": "月租5000"}).json()["id"]
    checks = client.get(f"/api/v1/listings/{lid}/checklist").json()["items"]
    cid = checks[0]["id"]
    assert client.patch(f"/api/v1/checklist-items/{cid}", json={"result_status": "bogus", "note": ""}).status_code == 400
    done = client.patch(f"/api/v1/checklist-items/{cid}", json={"result_status": "confirmed", "note": "已核对"}).json()
    assert done["checked_at"] is not None
    reset = client.patch(f"/api/v1/checklist-items/{cid}", json={"result_status": "pending", "note": ""}).json()
    assert reset["checked_at"] is None


def test_sample_project_never_calls_external_llm_even_in_live_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "live_iso_data"))
    monkeypatch.setenv("AI_MODE", "live")
    monkeypatch.setenv("AI_API_KEY", "sk-should-never-be-used")

    from app import analyzer

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("sample-project must stay 0-Token and never call external API")

    monkeypatch.setattr(analyzer.httpx, "post", fail_if_called)

    from app.main import app

    with TestClient(app) as live_client:
        res = live_client.post("/api/v1/sample-project")
        assert res.status_code == 200
        tel = live_client.get(f"/api/v1/projects/{res.json()['id']}/telemetry").json()
        assert tel["jobs"]["sample"] == 4
        assert tel["jobs"]["live"] == 0
        assert tel["tokens"]["total_tokens"] == 0
