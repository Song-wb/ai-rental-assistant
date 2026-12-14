import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, Request
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import ROOT, Settings
from app import database
from app.database import get_db, init_db
from app.service import (
    AppError,
    board,
    checklist,
    compare,
    create_listing,
    create_project,
    create_report,
    create_sample_project,
    delete_listing,
    enqueue_analysis,
    get_job,
    get_report,
    list_projects,
    listing_detail,
    patch_checklist,
    patch_listing,
    preview_fees,
    project_telemetry,
    recover_jobs,
    render_checklist_markdown,
    report_public,
    run_analysis_job,
    save_image,
    save_preference,
    source_file,
)

logger = logging.getLogger("rental")


class ProjectIn(BaseModel):
    name: str
    city: str = ""


class NeedIn(BaseModel):
    text: str = Field(min_length=1, max_length=80)
    dimension: str
    hard: bool = False


class PreferenceIn(BaseModel):
    needs: List[NeedIn] = Field(default_factory=list, max_length=20)
    elevator_hard: bool = False
    levels: Optional[Dict[str, int]] = None
    budget: float
    commute_limit_minutes: float
    commute_hard: bool = False
    prefer_savings: bool = False
    lease_type: str = "either"
    lease_hard: bool = False
    min_rooms: Optional[int] = None
    min_area: Optional[float] = None
    elevator_preferred: bool = False
    pets_required: bool = False
    pets_hard: bool = False
    amenities: List[str] = Field(default_factory=list)
    weights: Optional[Dict[str, float]] = None


class ListingIn(BaseModel):
    title: str
    text: str = ""
    source_url: str = ""
    fields: Dict[str, Any] = Field(default_factory=dict)


class ListingPatch(BaseModel):
    expected_revision: int
    title: Optional[str] = None
    text: Optional[str] = None
    source_url: Optional[str] = None
    confirm: Dict[str, Any] = Field(default_factory=dict)


class IdsIn(BaseModel):
    listing_ids: List[str]


class CheckIn(BaseModel):
    result_status: str
    note: str = ""


def error_body(request: Request, message: str, code: str = "error") -> dict:
    request_id = getattr(request.state, "request_id", "")
    return {"code": code, "message": message, "request_id": request_id}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    init_db(settings.database_url)
    app.state.settings = settings
    db = database.SessionLocal()
    try:
        recover_jobs(db)
        db.commit()
    finally:
        db.close()
    yield


app = FastAPI(title="租房调查助理", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex[:12]
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled error")
        return JSONResponse(status_code=500, content=error_body(request, "服务器内部错误", "internal"))
    response.headers["X-Request-Id"] = request.state.request_id
    return response


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status, content=error_body(request, exc.message))


@app.exception_handler(RequestValidationError)
async def handle_validation(request: Request, exc: RequestValidationError):
    message = "输入不合法"
    errors = exc.errors()
    if errors:
        loc = ".".join(str(part) for part in errors[0].get("loc", []) if part != "body")
        message = "输入不合法（%s）" % (loc or "body")
    return JSONResponse(status_code=422, content=error_body(request, message, "validation"))


def current_settings(request: Request) -> Settings:
    return request.app.state.settings


@app.get("/api/v1/health")
def health(settings: Settings = Depends(current_settings)):
    return {"ok": True, "ai": settings.ai_public}


@app.get("/api/v1/projects")
def get_projects(db: Session = Depends(get_db)):
    return {"items": list_projects(db)}


@app.post("/api/v1/projects")
def post_project(body: ProjectIn, db: Session = Depends(get_db)):
    return create_project(db, body.name, body.city)


@app.post("/api/v1/sample-project")
def post_sample(request: Request, db: Session = Depends(get_db)):
    return create_sample_project(db, current_settings(request))


@app.get("/api/v1/projects/{project_id}")
def get_project(project_id: str, request: Request, db: Session = Depends(get_db)):
    return board(db, project_id, current_settings(request))


@app.get("/api/v1/projects/{project_id}/telemetry")
def get_telemetry(project_id: str, request: Request, db: Session = Depends(get_db)):
    return project_telemetry(db, project_id, current_settings(request))


@app.put("/api/v1/projects/{project_id}/preferences")
def put_preference(project_id: str, body: PreferenceIn, db: Session = Depends(get_db)):
    return save_preference(db, project_id, body.model_dump())


@app.post("/api/v1/projects/{project_id}/listings")
def post_listing(project_id: str, body: ListingIn, db: Session = Depends(get_db)):
    return create_listing(db, project_id, body.title, body.text, body.source_url, body.fields)


@app.post("/api/v1/projects/{project_id}/comparisons")
def post_compare(project_id: str, body: IdsIn, db: Session = Depends(get_db)):
    return compare(db, project_id, body.listing_ids)


@app.post("/api/v1/projects/{project_id}/reports")
def post_report(project_id: str, body: IdsIn, request: Request, db: Session = Depends(get_db)):
    return create_report(db, project_id, body.listing_ids, current_settings(request))


@app.get("/api/v1/listings/{listing_id}")
def get_listing(listing_id: str, request: Request, db: Session = Depends(get_db)):
    return listing_detail(db, listing_id, current_settings(request))


@app.get("/api/v1/listings/{listing_id}/fee-preview")
def get_fee_preview(listing_id: str, monthly_fees: float, db: Session = Depends(get_db)):
    return preview_fees(db, listing_id, monthly_fees)


@app.patch("/api/v1/listings/{listing_id}")
def update_listing(listing_id: str, body: ListingPatch, db: Session = Depends(get_db)):
    return patch_listing(
        db,
        listing_id,
        body.expected_revision,
        body.title,
        body.text,
        body.source_url,
        body.confirm,
    )


@app.delete("/api/v1/listings/{listing_id}")
def remove_listing(listing_id: str, request: Request, db: Session = Depends(get_db)):
    delete_listing(db, listing_id, current_settings(request))
    return Response(status_code=204)


@app.post("/api/v1/listings/{listing_id}/sources")
async def post_image(listing_id: str, request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        raise AppError("请选择图片文件")
    data = await upload.read()
    return save_image(db, listing_id, data, current_settings(request))


@app.post("/api/v1/listings/{listing_id}/analysis-jobs")
def post_analysis(listing_id: str, background: BackgroundTasks, db: Session = Depends(get_db)):
    queued = enqueue_analysis(db, listing_id)
    db.commit()
    if queued["created"]:
        background.add_task(run_analysis_job, queued["job"]["id"])
    status = 202 if queued["created"] else 200
    return JSONResponse(status_code=status, content=queued["job"])


@app.get("/api/v1/listings/{listing_id}/checklist")
def get_checklist(listing_id: str, db: Session = Depends(get_db)):
    return {"items": checklist(db, listing_id)}


@app.get("/api/v1/listings/{listing_id}/checklist/export")
def export_checklist(listing_id: str, db: Session = Depends(get_db)):
    content = render_checklist_markdown(db, listing_id)
    return PlainTextResponse(
        content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=checklist.md"},
    )


@app.patch("/api/v1/checklist-items/{item_id}")
def update_check(item_id: str, body: CheckIn, db: Session = Depends(get_db)):
    return patch_checklist(db, item_id, body.result_status, body.note)


@app.get("/api/v1/analysis-jobs/{job_id}")
def read_job(job_id: str, db: Session = Depends(get_db)):
    return get_job(db, job_id)


@app.get("/api/v1/reports/{report_id}")
def read_report(report_id: str, db: Session = Depends(get_db)):
    return report_public(get_report(db, report_id))


@app.get("/api/v1/reports/{report_id}/export")
def export_report(report_id: str, db: Session = Depends(get_db)):
    report = get_report(db, report_id)
    return PlainTextResponse(
        report.content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=report.md"},
    )


@app.get("/api/v1/sources/{source_id}/file")
def read_source(source_id: str, request: Request, db: Session = Depends(get_db)):
    path = source_file(db, source_id, current_settings(request))
    return FileResponse(path, media_type="image/jpeg")


@app.get("/slides")
def serve_slides():
    slides_path = ROOT / "docs" / "presentation" / "index.html"
    if not slides_path.exists():
        raise AppError("找不到汇报幻灯片文件", 404)
    return FileResponse(slides_path, media_type="text/html; charset=utf-8")


# placeholder removed
def _mount_frontend() -> None:
    dist = ROOT / "frontend" / "dist"
    if not dist.exists():
        return

    class Spa(StaticFiles):
        async def get_response(self, path: str, scope):
            try:
                response = await super().get_response(path, scope)
            except StarletteHTTPException as exc:
                if exc.status_code != 404:
                    raise
                return await super().get_response("index.html", scope)
            if response.status_code == 404:
                return await super().get_response("index.html", scope)
            return response

    app.mount("/", Spa(directory=str(dist), html=True), name="frontend")


_mount_frontend()
