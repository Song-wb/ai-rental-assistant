import hashlib
from datetime import datetime, timezone
from io import BytesIO
from typing import Dict, Iterable, List, Optional

from PIL import Image, ImageDraw

from app.analyzer import analyze_snapshot
from app.config import RULE_VERSION
from app.models import (
    AnalysisJob,
    AnalysisResult,
    ChecklistItem,
    Fact,
    Finding,
    Listing,
    Preference,
    Report,
    ScoreSnapshot,
    SearchProject,
    Source,
    new_id,
    utcnow,
)
from app.reporting import render_report
from app.sample_data import LISTINGS, SAMPLE_PREFERENCE
from app.scoring import FIELD_LABELS, active_weights, coerce_field, normalize_weights, score_listing

BASE_ACTIONS = [
    "核对月租、押金和付款周期是否与合同一致",
    "确认物业、水电、网费是否另计，以及每月金额",
    "白天查看窗户大小、朝向和遮挡",
    "检查墙面和天花板是否有水渍或霉点",
    "在打算出门的时段走一遍通勤",
    "试用描述里提到的洗衣机、空调等家电",
]

FIELD_ORDER = [
    "rent",
    "monthly_fees",
    "deposit",
    "payment",
    "location",
    "layout",
    "rooms",
    "area",
    "floor",
    "orientation",
    "elevator",
    "lease_type",
    "pets",
    "commute_minutes",
    "commute_mode",
    "amenities",
]


class AppError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def recover_jobs(db) -> None:
    jobs = db.query(AnalysisJob).filter(AnalysisJob.status.in_(("queued", "running"))).all()
    for job in jobs:
        job.status = "failed"
        job.error_code = "interrupted"
        job.error_message = "上次分析没有完成，可以重新发起。"
        job.finished_at = utcnow()


def _project(db, project_id: str) -> SearchProject:
    project = db.get(SearchProject, project_id)
    if project is None:
        raise AppError("找不到这个选房项目", 404)
    return project


def _listing(db, listing_id: str) -> Listing:
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise AppError("找不到这套房源", 404)
    return listing


def _preference(db, project_id: str) -> Optional[Preference]:
    return (
        db.query(Preference)
        .filter(Preference.project_id == project_id)
        .order_by(Preference.version.desc())
        .first()
    )


def clean_preference(payload: dict) -> dict:
    try:
        budget = float(payload.get("budget"))
        limit = float(payload.get("commute_limit_minutes"))
    except (TypeError, ValueError):
        raise AppError("预算和通勤上限需要是数字")
    if budget <= 0 or limit <= 0:
        raise AppError("预算和通勤上限都要大于 0")
    try:
        weights = normalize_weights(payload.get("weights"))
    except ValueError as exc:
        raise AppError(str(exc))
    lease = payload.get("lease_type") or "either"
    if lease not in ("whole", "shared", "either"):
        raise AppError("租赁方式无效")
    min_rooms = payload.get("min_rooms") or None
    min_area = payload.get("min_area") or None
    if min_rooms is not None and int(min_rooms) <= 0:
        raise AppError("房间数需要大于 0")
    if min_area is not None and float(min_area) <= 0:
        raise AppError("面积需要大于 0")
    amenities = []
    for item in payload.get("amenities") or []:
        text = str(item).strip()
        if text and text not in amenities:
            amenities.append(text)
    return {
        "budget": budget,
        "commute_limit_minutes": limit,
        "lease_type": lease,
        "lease_hard": bool(payload.get("lease_hard")),
        "min_rooms": int(min_rooms) if min_rooms else None,
        "min_area": float(min_area) if min_area else None,
        "elevator_preferred": bool(payload.get("elevator_preferred")),
        "pets_required": bool(payload.get("pets_required")),
        "pets_hard": bool(payload.get("pets_hard")),
        "amenities": amenities,
        "weights": weights,
    }


def create_project(db, name: str, city: str) -> dict:
    name = name.strip()
    if not name:
        raise AppError("项目名称不能为空")
    project = SearchProject(name=name[:200], city=city.strip()[:80])
    db.add(project)
    db.flush()
    return project_summary(db, project)


def project_summary(db, project: SearchProject) -> dict:
    preference = _preference(db, project.id)
    count = db.query(Listing).filter(Listing.project_id == project.id).count()
    return {
        "id": project.id,
        "name": project.name,
        "city": project.city,
        "created_at": iso(project.created_at),
        "listing_count": count,
        "preference_version": preference.version if preference else None,
    }


def list_projects(db) -> List[dict]:
    projects = db.query(SearchProject).order_by(SearchProject.created_at.desc()).all()
    return [project_summary(db, project) for project in projects]


def save_preference(db, project_id: str, payload: dict) -> dict:
    project = _project(db, project_id)
    current = _preference(db, project.id)
    cleaned = clean_preference(payload)
    version = 1 if current is None else current.version + 1
    row = Preference(project_id=project.id, version=version, payload=cleaned)
    db.add(row)
    db.flush()
    return preference_public(row)


def preference_public(row: Preference) -> dict:
    return {"id": row.id, "version": row.version, "created_at": iso(row.created_at), **row.payload}


def _add_base_checklist(db, listing_id: str) -> None:
    for action in BASE_ACTIONS:
        db.add(ChecklistItem(listing_id=listing_id, action=action, result_status="pending"))


def _touch_text_source(db, listing: Listing) -> None:
    digest = hashlib.sha256(listing.text.encode("utf-8")).hexdigest()
    source = db.query(Source).filter(Source.listing_id == listing.id, Source.type == "text").first()
    if source is None:
        db.add(Source(listing_id=listing.id, type="text", sha256=digest))
    else:
        source.sha256 = digest


def _confirmed_facts(db, listing: Listing, fields: dict) -> None:
    for field, raw in fields.items():
        try:
            value = coerce_field(field, raw)
        except ValueError as exc:
            raise AppError(str(exc))
        if value is None:
            continue
        db.add(
            Fact(
                listing_id=listing.id,
                field=field,
                value=value,
                status="user_confirmed",
                source_revision=listing.revision,
            )
        )


def create_listing(db, project_id: str, title: str, text: str, source_url: str, fields: dict) -> dict:
    project = _project(db, project_id)
    title = title.strip()
    if not title:
        raise AppError("房源标题不能为空")
    listing = Listing(
        project_id=project.id,
        title=title[:200],
        text=text or "",
        source_url=(source_url or "").strip()[:500],
        revision=1,
    )
    db.add(listing)
    db.flush()
    _touch_text_source(db, listing)
    _confirmed_facts(db, listing, fields or {})
    _add_base_checklist(db, listing.id)
    db.flush()
    return {"id": listing.id, "revision": listing.revision}


def _copy_claims(db, listing: Listing, old_revision: int, skip: Iterable[str]) -> None:
    skipped = set(skip)
    claims = db.query(Fact).filter(
        Fact.listing_id == listing.id,
        Fact.status == "source_claim",
        Fact.source_revision == old_revision,
    ).all()
    for fact in claims:
        if fact.field in skipped:
            continue
        db.add(
            Fact(
                listing_id=listing.id,
                field=fact.field,
                value=fact.value,
                status="source_claim",
                source_revision=listing.revision,
                analysis_id=fact.analysis_id,
                source_id=fact.source_id,
                excerpt=fact.excerpt,
            )
        )


def patch_listing(db, listing_id: str, expected_revision: int, title: Optional[str], text: Optional[str], source_url: Optional[str], confirm: dict) -> dict:
    listing = _listing(db, listing_id)
    if listing.revision != expected_revision:
        raise AppError("资料已经被改过，请刷新后再保存", 409)
    if title is not None and title.strip():
        listing.title = title.strip()[:200]
    if source_url is not None:
        listing.source_url = source_url.strip()[:500]
    text_changed = text is not None and text != listing.text
    if text_changed:
        listing.text = text
        listing.revision += 1
        listing.updated_at = utcnow()
        _touch_text_source(db, listing)
    if confirm:
        if not text_changed:
            old = listing.revision
            listing.revision += 1
            listing.updated_at = utcnow()
            _copy_claims(db, listing, old, confirm.keys())
        _confirmed_facts(db, listing, confirm)
    db.flush()
    return {"id": listing.id, "revision": listing.revision}


def save_image(db, listing_id: str, data: bytes, settings) -> dict:
    listing = _listing(db, listing_id)
    if len(data) > 5 * 1024 * 1024:
        raise AppError("单张图片不能超过 5 MB")
    count = db.query(Source).filter(Source.listing_id == listing.id, Source.type == "image").count()
    if count >= 5:
        raise AppError("每套房源最多 5 张图片")
    if not _sniff_image(data):
        raise AppError("只接收 JPG、PNG 或 WEBP 图片")
    Image.MAX_IMAGE_PIXELS = 24_000_000
    try:
        image = Image.open(BytesIO(data))
        image.load()
        image = image.convert("RGB")
    except Exception as exc:
        raise AppError("这张图片无法读取") from exc
    image.thumbnail((1600, 1600))
    filename = new_id() + ".jpg"
    path = settings.upload_dir / filename
    image.save(path, "JPEG", quality=85)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    old_revision = listing.revision
    listing.revision += 1
    listing.updated_at = utcnow()
    _copy_claims(db, listing, old_revision, set())
    db.add(Source(listing_id=listing.id, type="image", path=filename, sha256=digest))
    db.flush()
    return {"id": listing.id, "revision": listing.revision}


def _sniff_image(data: bytes) -> bool:
    if data.startswith(b"\xff\xd8\xff"):
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return True
    return False


def make_sample_image() -> bytes:
    image = Image.new("RGB", (640, 480), (232, 224, 210))
    draw = ImageDraw.Draw(image)
    draw.rectangle((36, 36, 604, 444), fill=(246, 241, 232))
    draw.rectangle((470, 78, 560, 168), fill=(186, 214, 216), outline=(92, 74, 56), width=4)
    draw.rectangle((78, 300, 250, 360), fill=(214, 206, 196))
    draw.text((48, 400), "synthetic course sample", fill=(120, 104, 88))
    buffer = BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def _sources(db, listing_id: str) -> List[Source]:
    return db.query(Source).filter(Source.listing_id == listing_id).order_by(Source.created_at).all()


def _input_hash(text: str, sources: List[Source]) -> str:
    digest = hashlib.sha256()
    digest.update(text.encode("utf-8"))
    for source in sources:
        digest.update(source.id.encode())
        digest.update((source.sha256 or "").encode())
    return digest.hexdigest()


def enqueue_analysis(db, listing_id: str) -> dict:
    listing = _listing(db, listing_id)
    existing = (
        db.query(AnalysisJob)
        .filter(
            AnalysisJob.listing_id == listing.id,
            AnalysisJob.input_revision == listing.revision,
            AnalysisJob.status.in_(("queued", "running")),
        )
        .first()
    )
    if existing:
        return {"job": job_public(db, existing), "created": False}
    sources = _sources(db, listing.id)
    job = AnalysisJob(
        listing_id=listing.id,
        input_revision=listing.revision,
        input_hash=_input_hash(listing.text, sources),
        input_text=listing.text,
        status="queued",
    )
    db.add(job)
    db.flush()
    return {"job": job_public(db, job), "created": True}


def run_analysis_job(job_id: str) -> None:
    from app.config import Settings
    from app.database import SessionLocal

    settings = Settings()
    db = SessionLocal()
    try:
        job = db.get(AnalysisJob, job_id)
        if job is None or job.status != "queued":
            return
        _execute(db, job, settings)
        db.commit()
    except Exception:
        db.rollback()
        rescue = SessionLocal()
        try:
            job = rescue.get(AnalysisJob, job_id)
            if job is not None and job.status in ("queued", "running"):
                job.status = "failed"
                job.error_code = "internal"
                job.error_message = "分析过程中断，房源原文没有被写成分析结果。"
                job.finished_at = utcnow()
                rescue.commit()
        finally:
            rescue.close()
    finally:
        db.close()


def _execute(db, job: AnalysisJob, settings) -> None:
    job.status = "running"
    job.started_at = utcnow()
    job.attempt += 1
    listing = db.get(Listing, job.listing_id)
    images = []
    for source in _sources(db, job.listing_id):
        if source.type == "image" and source.path:
            images.append(settings.upload_dir / source.path)
    try:
        result = analyze_snapshot(job.input_text, images, settings)
    except TimeoutError as exc:
        _fail(job, "timeout", str(exc))
        return
    except ValueError as exc:
        _fail(job, "invalid_output", str(exc))
        return
    except Exception as exc:
        _fail(job, "provider_error", str(exc)[:180])
        return
    saved = AnalysisResult(
        job_id=job.id,
        provider=result["provider"],
        model=result["model"],
        prompt_version=result["prompt_version"],
        schema_version=result["schema_version"],
        sample=bool(result["sample"]),
        output=result["output"],
        usage=result.get("usage"),
    )
    db.add(saved)
    db.flush()
    job.finished_at = utcnow()
    if listing is None or listing.revision != job.input_revision:
        job.status = "stale"
        job.error_code = "stale"
        job.error_message = "分析期间资料有改动，结果没有覆盖新版本。"
        return
    job.status = "completed"
    _apply_output(db, listing, saved.id, result["output"])


def _fail(job: AnalysisJob, code: str, message: str) -> None:
    job.status = "failed"
    job.error_code = code
    job.error_message = message
    job.finished_at = utcnow()


def _apply_output(db, listing: Listing, analysis_id: str, output: dict) -> None:
    confirmed = {
        fact.field
        for fact in db.query(Fact).filter(Fact.listing_id == listing.id, Fact.status == "user_confirmed")
    }
    for item in output.get("facts") or []:
        if item["field"] in confirmed:
            continue
        db.add(
            Fact(
                listing_id=listing.id,
                field=item["field"],
                value=item["value"],
                status="source_claim",
                source_revision=listing.revision,
                analysis_id=analysis_id,
                excerpt=item.get("excerpt") or "",
            )
        )
    for item in output.get("observations") or []:
        finding = Finding(
            listing_id=listing.id,
            analysis_id=analysis_id,
            category=item.get("category") or "general",
            severity=item.get("severity") or "medium",
            observation=item.get("observation") or "",
            limitation=item.get("limitation") or "",
            question=item.get("question") or "",
            action=item.get("action") or "",
        )
        db.add(finding)
        db.flush()
        if finding.action:
            exists = db.query(ChecklistItem).filter(
                ChecklistItem.listing_id == listing.id,
                ChecklistItem.action == finding.action,
            ).first()
            if exists is None:
                db.add(ChecklistItem(listing_id=listing.id, finding_id=finding.id, action=finding.action))


def job_public(db, job: AnalysisJob) -> dict:
    result = db.query(AnalysisResult).filter(AnalysisResult.job_id == job.id).first()
    return {
        "id": job.id,
        "listing_id": job.listing_id,
        "status": job.status,
        "input_revision": job.input_revision,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "sample": bool(result.sample) if result else None,
        "provider": result.provider if result else "",
        "model": result.model if result else "",
        "started_at": iso(job.started_at),
        "finished_at": iso(job.finished_at),
    }


def get_job(db, job_id: str) -> dict:
    job = db.get(AnalysisJob, job_id)
    if job is None:
        raise AppError("找不到这个分析任务", 404)
    return job_public(db, job)


def _facts(db, listing_id: str) -> List[Fact]:
    return db.query(Fact).filter(Fact.listing_id == listing_id).order_by(Fact.created_at).all()


def effective_facts(db, listing: Listing) -> Dict[str, Fact]:
    chosen: Dict[str, Fact] = {}
    grouped: Dict[str, List[Fact]] = {}
    for fact in _facts(db, listing.id):
        grouped.setdefault(fact.field, []).append(fact)
    for field, items in grouped.items():
        confirmed = [item for item in items if item.status == "user_confirmed"]
        if confirmed:
            chosen[field] = confirmed[-1]
            continue
        claims = [
            item
            for item in items
            if item.status == "source_claim" and item.source_revision == listing.revision
        ]
        values = []
        for item in claims:
            if item.value not in values:
                values.append(item.value)
        if len(values) == 1:
            chosen[field] = claims[-1]
    return chosen


def _score_card(db, listing: Listing, preference: Optional[Preference]) -> dict:
    chosen = effective_facts(db, listing)
    facts = {field: fact.value for field, fact in chosen.items()}
    score = None
    if preference is not None:
        score = score_listing(facts, preference.payload)
    return {
        "id": listing.id,
        "title": listing.title,
        "revision": listing.revision,
        "source_url": listing.source_url,
        "rent": facts.get("rent"),
        "monthly_fees": facts.get("monthly_fees"),
        "commute_minutes": facts.get("commute_minutes"),
        "location": facts.get("location"),
        "score": score,
    }


def _group_cards(cards: List[dict]) -> dict:
    groups = {"pass": [], "review": [], "fail": [], "unscored": []}
    for card in cards:
        if not card["score"]:
            groups["unscored"].append(card)
        else:
            groups[card["score"]["group"]].append(card)
    for key in ("pass", "review", "fail"):
        groups[key].sort(key=lambda card: (-card["score"]["rank_score"], card["id"]))
    return groups


def board(db, project_id: str, settings) -> dict:
    project = _project(db, project_id)
    preference = _preference(db, project.id)
    listings = db.query(Listing).filter(Listing.project_id == project.id).order_by(Listing.created_at).all()
    cards = [_score_card(db, listing, preference) for listing in listings]
    reports = db.query(Report).filter(Report.project_id == project.id).order_by(Report.created_at.desc()).all()
    return {
        "project": project_summary(db, project),
        "preference": preference_public(preference) if preference else None,
        "ai": settings.ai_public,
        "weights_in_use": active_weights(preference.payload) if preference else None,
        "groups": _group_cards(cards),
        "reports": [report_summary(row) for row in reports],
    }


def _current_findings(db, listing: Listing) -> List[Finding]:
    job = (
        db.query(AnalysisJob)
        .filter(
            AnalysisJob.listing_id == listing.id,
            AnalysisJob.input_revision == listing.revision,
            AnalysisJob.status == "completed",
        )
        .order_by(AnalysisJob.finished_at.desc())
        .first()
    )
    if job is None:
        return []
    result = db.query(AnalysisResult).filter(AnalysisResult.job_id == job.id).first()
    if result is None:
        return []
    return db.query(Finding).filter(Finding.analysis_id == result.id).order_by(Finding.created_at).all()


def _field_rows(db, listing: Listing) -> List[dict]:
    facts = _facts(db, listing.id)
    effective = effective_facts(db, listing)
    rows = []
    for field in FIELD_ORDER:
        visible = [
            fact
            for fact in facts
            if fact.field == field
            and (fact.status == "user_confirmed" or fact.source_revision == listing.revision)
        ]
        chosen = effective.get(field)
        rows.append(
            {
                "field": field,
                "label": FIELD_LABELS[field],
                "value": None if chosen is None else chosen.value,
                "status": None if chosen is None else chosen.status,
                "excerpt": "" if chosen is None else chosen.excerpt,
                "claims": [
                    {"value": fact.value, "status": fact.status, "excerpt": fact.excerpt}
                    for fact in visible
                ],
            }
        )
    return rows


def listing_detail(db, listing_id: str, settings) -> dict:
    listing = _listing(db, listing_id)
    preference = _preference(db, listing.project_id)
    findings = _current_findings(db, listing)
    finding_ids = {item.id for item in findings}
    checklist = db.query(ChecklistItem).filter(ChecklistItem.listing_id == listing.id).all()
    visible_checks = [
        item for item in checklist if not item.finding_id or item.finding_id in finding_ids
    ]
    images = [
        {"id": source.id, "url": "/api/v1/sources/%s/file" % source.id}
        for source in _sources(db, listing.id)
        if source.type == "image"
    ]
    latest = (
        db.query(AnalysisJob)
        .filter(AnalysisJob.listing_id == listing.id)
        .order_by(AnalysisJob.created_at.desc())
        .first()
    )
    return {
        "id": listing.id,
        "project_id": listing.project_id,
        "title": listing.title,
        "text": listing.text,
        "source_url": listing.source_url,
        "revision": listing.revision,
        "images": images,
        "fields": _field_rows(db, listing),
        "findings": [_finding_public(item) for item in findings],
        "checklist": [_check_public(item) for item in visible_checks],
        "score": _score_card(db, listing, preference)["score"],
        "analysis": job_public(db, latest) if latest else None,
        "ai": settings.ai_public,
    }


def _finding_public(item: Finding) -> dict:
    return {
        "id": item.id,
        "category": item.category,
        "severity": item.severity,
        "observation": item.observation,
        "limitation": item.limitation,
        "question": item.question,
        "action": item.action,
    }


def _check_public(item: ChecklistItem) -> dict:
    return {
        "id": item.id,
        "action": item.action,
        "result_status": item.result_status,
        "note": item.note,
        "from_finding": bool(item.finding_id),
        "checked_at": iso(item.checked_at),
    }


def checklist(db, listing_id: str) -> List[dict]:
    listing = _listing(db, listing_id)
    return listing_detail_checklist(db, listing)


def listing_detail_checklist(db, listing: Listing) -> List[dict]:
    findings = _current_findings(db, listing)
    finding_ids = {item.id for item in findings}
    rows = db.query(ChecklistItem).filter(ChecklistItem.listing_id == listing.id).all()
    return [
        _check_public(item)
        for item in rows
        if not item.finding_id or item.finding_id in finding_ids
    ]


def patch_checklist(db, item_id: str, result_status: str, note: str) -> dict:
    if result_status not in ("pending", "confirmed", "unconfirmed", "na"):
        raise AppError("核实状态无效")
    item = db.get(ChecklistItem, item_id)
    if item is None:
        raise AppError("找不到这条检查项", 404)
    item.result_status = result_status
    item.note = (note or "")[:500]
    item.checked_at = None if result_status == "pending" else utcnow()
    db.flush()
    return _check_public(item)


def compare(db, project_id: str, listing_ids: List[str]) -> dict:
    project = _project(db, project_id)
    preference = _preference(db, project.id)
    if preference is None:
        raise AppError("请先保存偏好，再比较房源")
    if not listing_ids or len(listing_ids) > 5:
        raise AppError("请选择 1 到 5 套房源")
    cards = []
    for listing_id in listing_ids:
        listing = _listing(db, listing_id)
        if listing.project_id != project.id:
            raise AppError("房源不属于这个项目", 400)
        cards.append(_score_card(db, listing, preference))
    return {
        "preference_version": preference.version,
        "rule_version": RULE_VERSION,
        "weights_in_use": active_weights(preference.payload),
        "groups": _group_cards(cards),
    }


def _selected_cards(db, project: SearchProject, listing_ids: List[str], preference: Preference) -> List[dict]:
    if not listing_ids or len(listing_ids) > 5:
        raise AppError("报告一次最多纳入 5 套房源")
    cards = []
    for listing_id in listing_ids:
        listing = _listing(db, listing_id)
        if listing.project_id != project.id:
            raise AppError("房源不属于这个项目", 400)
        cards.append(_score_card(db, listing, preference))
    return cards


def create_report(db, project_id: str, listing_ids: List[str], settings) -> dict:
    project = _project(db, project_id)
    preference = _preference(db, project.id)
    if preference is None:
        raise AppError("请先保存偏好")
    cards = _selected_cards(db, project, listing_ids, preference)
    snapshot_ids = []
    for card in cards:
        snapshot = ScoreSnapshot(
            project_id=project.id,
            listing_id=card["id"],
            preference_version=preference.version,
            rule_version=RULE_VERSION,
            payload=card,
        )
        db.add(snapshot)
        db.flush()
        snapshot_ids.append(snapshot.id)
    findings = {}
    for card in cards:
        listing = db.get(Listing, card["id"])
        findings[card["id"]] = _current_findings(db, listing)
    created_at = utcnow()
    content = render_report(project, preference, cards, findings, created_at, settings.ai_mode)
    report = Report(
        project_id=project.id,
        title=project.name,
        content=content,
        snapshot_ids=snapshot_ids,
        preference_version=preference.version,
        rule_version=RULE_VERSION,
        ai_mode=settings.ai_mode,
        created_at=created_at,
    )
    db.add(report)
    db.flush()
    return report_public(report)


def report_summary(report: Report) -> dict:
    return {
        "id": report.id,
        "project_id": report.project_id,
        "title": report.title,
        "created_at": iso(report.created_at),
        "preference_version": report.preference_version,
        "ai_mode": report.ai_mode,
    }


def report_public(report: Report) -> dict:
    data = report_summary(report)
    data["content"] = report.content
    data["rule_version"] = report.rule_version
    return data


def get_report(db, report_id: str) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise AppError("找不到这份报告", 404)
    return report


def delete_listing(db, listing_id: str, settings) -> None:
    listing = _listing(db, listing_id)
    sources = _sources(db, listing.id)
    for source in sources:
        if source.path:
            path = settings.upload_dir / source.path
            if path.exists():
                path.unlink()
        db.delete(source)
    for model in (ChecklistItem, Finding, Fact, ScoreSnapshot):
        db.query(model).filter(model.listing_id == listing.id).delete()
    jobs = db.query(AnalysisJob).filter(AnalysisJob.listing_id == listing.id).all()
    for job in jobs:
        db.query(AnalysisResult).filter(AnalysisResult.job_id == job.id).delete()
        db.delete(job)
    db.delete(listing)


def create_sample_project(db, settings) -> dict:
    project = SearchProject(name="课程样例：预算 8000 的四套对照", city="上海")
    db.add(project)
    db.flush()
    save_preference(db, project.id, SAMPLE_PREFERENCE)
    for spec in LISTINGS:
        created = create_listing(db, project.id, spec["title"], spec["text"], spec["source_url"], {})
        if spec["image"]:
            save_image(db, created["id"], make_sample_image(), settings)
        queued = enqueue_analysis(db, created["id"])
        job = db.get(AnalysisJob, queued["job"]["id"])
        _execute(db, job, settings)
    return project_summary(db, project)


def source_file(db, source_id: str, settings):
    source = db.get(Source, source_id)
    if source is None or source.type != "image" or not source.path:
        raise AppError("找不到这张图片", 404)
    path = (settings.upload_dir / source.path).resolve()
    root = settings.upload_dir.resolve()
    if root not in path.parents or not path.exists():
        raise AppError("找不到这张图片", 404)
    return path
