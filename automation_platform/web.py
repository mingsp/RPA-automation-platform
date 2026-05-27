from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .control_plane import (
    build_automation_cards,
    build_file_delivery_items,
    build_platform_overview,
    build_run_items,
    category_label,
    delivery_label,
    run_timeline,
    schedule_label,
    status_label,
)
from .delivery import DingtalkFileDelivery, DingtalkRunDelivery
from .dispatcher import RunDispatcher
from .environment import check_cdp_endpoint
from .registry import AutomationJob, load_registry
from .runner import JobRunner
from .scheduler import configure_scheduler
from .settings import Settings
from .store import RunRecord, RunStore


TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(settings: Settings | None = None, runner: Any | None = None, dispatcher: Any | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    jobs = load_registry(settings.script_repo)
    jobs_by_id = {job.id: job for job in jobs}
    store = RunStore(settings.database_path)
    delivery = _build_delivery(settings)
    runner = runner or JobRunner(
        script_repo=settings.script_repo,
        store=store,
        log_dir=settings.log_dir,
        conda_executable=settings.conda_executable,
        delivery=delivery,
    )
    dispatcher = dispatcher or RunDispatcher(store=store, runner=runner, max_workers=settings.max_parallel_runs)
    scheduler = configure_scheduler(jobs, dispatcher, settings.timezone) if settings.start_scheduler else None

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if scheduler:
            scheduler.start()
        try:
            yield
        finally:
            if scheduler:
                scheduler.shutdown(wait=False)
            dispatcher.shutdown()

    app = FastAPI(title="SpanAI Automation Platform", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    templates = Jinja2Templates(directory=TEMPLATE_DIR)
    templates.env.filters["basename"] = lambda value: Path(str(value)).name
    app.state.settings = settings
    app.state.jobs = jobs
    app.state.jobs_by_id = jobs_by_id
    app.state.store = store
    app.state.runner = runner
    app.state.dispatcher = dispatcher

    if scheduler:
        app.state.scheduler = scheduler

    @app.get("/", include_in_schema=False)
    def index() -> RedirectResponse:
        return RedirectResponse(url="/dashboard")

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard_page(request: Request) -> HTMLResponse:
        runs = store.list_runs()
        artifacts = store.list_artifacts()
        overview = build_platform_overview(jobs, runs, artifacts, settings)
        category_counts: dict[str, int] = {}
        for job in jobs:
            category_counts[job.category] = category_counts.get(job.category, 0) + 1
        latest_runs = runs[:8]
        latest_run_items = build_run_items(latest_runs, jobs_by_id, settings)
        latest_file_items = build_file_delivery_items(artifacts[:5], {run.id: run for run in runs}, jobs_by_id, settings)
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "stats": overview.metrics,
                "headline_metrics": overview.headline_metrics,
                "planes": overview.planes,
                "business_areas": overview.business_areas,
                "business_domains": overview.business_domains,
                "integrations": overview.integration_channels,
                "category_counts": category_counts,
                "latest_runs": latest_runs,
                "latest_run_items": latest_run_items,
                "latest_artifacts": artifacts[:5],
                "latest_file_items": latest_file_items,
                "jobs_by_id": jobs_by_id,
                "resource_names": overview.resource_names,
            },
        )

    @app.get("/jobs", response_class=HTMLResponse)
    def jobs_page(request: Request) -> HTMLResponse:
        latest_runs = {
            job.id: (store.list_runs_for_job(job.id, limit=1)[0] if store.list_runs_for_job(job.id, limit=1) else None)
            for job in jobs
        }
        automation_cards = build_automation_cards(jobs, latest_runs, settings)
        return templates.TemplateResponse(
            request,
            "jobs.html",
            {"jobs": jobs, "latest_runs": latest_runs, "automation_cards": automation_cards},
        )

    @app.get("/jobs/{job_id}", response_class=HTMLResponse)
    def job_detail(request: Request, job_id: str) -> HTMLResponse:
        job = _job_or_404(jobs_by_id, job_id)
        latest = store.list_runs_for_job(job.id, limit=1)
        automation = build_automation_cards(jobs=[job], latest_runs={job.id: latest[0] if latest else None}, settings=settings)[0]
        return templates.TemplateResponse(
            request,
            "job_detail.html",
            {
                "job": job,
                "automation": automation,
                "runs": build_run_items(store.list_runs_for_job(job.id), jobs_by_id, settings),
                "schedule_label": schedule_label(job),
                "domain_label": category_label(job.category),
            },
        )

    @app.get("/runs", response_class=HTMLResponse)
    def runs_page(request: Request) -> HTMLResponse:
        runs = store.list_runs()
        return templates.TemplateResponse(
            request,
            "runs.html",
            {"runs": runs, "run_items": build_run_items(runs, jobs_by_id, settings), "jobs_by_id": jobs_by_id},
        )

    @app.get("/artifacts", response_class=HTMLResponse)
    def artifacts_page(request: Request) -> HTMLResponse:
        runs = store.list_runs()
        artifacts = store.list_artifacts()
        return templates.TemplateResponse(
            request,
            "artifacts.html",
            {
                "artifacts": artifacts,
                "file_items": build_file_delivery_items(artifacts, {run.id: run for run in runs}, jobs_by_id, settings),
                "jobs_by_id": jobs_by_id,
            },
        )

    @app.get("/integrations", response_class=HTMLResponse)
    def integrations_page(request: Request) -> HTMLResponse:
        overview = build_platform_overview(jobs, store.list_runs(), store.list_artifacts(), settings)
        return templates.TemplateResponse(
            request,
            "integrations.html",
            {"integrations": overview.integration_channels},
        )

    @app.get("/environment", response_class=HTMLResponse)
    def environment_page(request: Request) -> HTMLResponse:
        browser_environment = check_cdp_endpoint(settings.cdp_endpoint)
        return templates.TemplateResponse(
            request,
            "environment.html",
            {"browser_environment": browser_environment},
        )

    @app.post("/jobs/{job_id}/run")
    def run_job_from_page(job_id: str) -> RedirectResponse:
        run = _queue_run(jobs_by_id, dispatcher, job_id)
        return RedirectResponse(url=f"/runs/{run.id}", status_code=303)

    @app.get("/runs/{run_id}", response_class=HTMLResponse)
    def run_detail(request: Request, run_id: int) -> HTMLResponse:
        run = _run_or_404(store, run_id)
        log_text = _read_log(run.log_file)
        run_item = build_run_items([run], jobs_by_id, settings)[0]
        return templates.TemplateResponse(
            request,
            "run_detail.html",
            {
                "run": run,
                "run_item": run_item,
                "job": jobs_by_id.get(run.job_id),
                "timeline": run_timeline(run),
                "log_text": log_text,
                "status_label": status_label(run.status),
                "delivery_label": delivery_label(settings),
            },
        )

    @app.get("/runs/{run_id}/artifacts/{artifact_index}/download")
    def download_artifact(run_id: int, artifact_index: int) -> FileResponse:
        run = _run_or_404(store, run_id)
        artifacts = run.artifacts or []
        if artifact_index < 0 or artifact_index >= len(artifacts):
            raise HTTPException(status_code=404, detail="Artifact not found")
        return _file_response(artifacts[artifact_index])

    @app.get("/runs/{run_id}/manifest/download")
    def download_manifest(run_id: int) -> FileResponse:
        run = _run_or_404(store, run_id)
        if not run.manifest_path:
            raise HTTPException(status_code=404, detail="Manifest not recorded")
        return _file_response(run.manifest_path)

    @app.get("/runs/{run_id}/log/download")
    def download_log(run_id: int) -> FileResponse:
        run = _run_or_404(store, run_id)
        if not run.log_file:
            raise HTTPException(status_code=404, detail="Log not recorded")
        return _file_response(run.log_file)

    @app.get("/api/jobs")
    def api_jobs() -> dict[str, Any]:
        return {"jobs": [_job_to_dict(job) for job in jobs]}

    @app.get("/api/overview")
    def api_overview() -> dict[str, Any]:
        return build_platform_overview(jobs, store.list_runs(), store.list_artifacts(), settings).to_dict()

    @app.post("/api/jobs/{job_id}/run")
    def api_run_job(job_id: str) -> dict[str, Any]:
        run = _queue_run(jobs_by_id, dispatcher, job_id)
        return {"run_id": run.id, "job_id": run.job_id, "status": run.status}

    @app.get("/api/runs")
    def api_runs() -> dict[str, Any]:
        return {"runs": [_run_to_dict(run) for run in store.list_runs()]}

    @app.get("/api/runs/{run_id}")
    def api_run_detail(run_id: int) -> dict[str, Any]:
        return {"run": _run_to_dict(_run_or_404(store, run_id))}

    return app


def _queue_run(
    jobs_by_id: dict[str, AutomationJob],
    dispatcher: Any,
    job_id: str,
) -> RunRecord:
    job = _job_or_404(jobs_by_id, job_id)
    if not job.enabled:
        raise HTTPException(status_code=400, detail=f"Job is disabled: {job_id}")
    return dispatcher.queue(job)


def _build_delivery(settings: Settings) -> DingtalkRunDelivery | None:
    if not settings.dingtalk.is_configured:
        return None
    return DingtalkRunDelivery(DingtalkFileDelivery(settings.dingtalk))


def _job_or_404(jobs_by_id: dict[str, AutomationJob], job_id: str) -> AutomationJob:
    job = jobs_by_id.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return job


def _run_or_404(store: RunStore, run_id: int) -> RunRecord:
    try:
        return store.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _job_to_dict(job: AutomationJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "name": job.name,
        "category": job.category,
        "owner": job.owner,
        "enabled": job.enabled,
        "schedule": {
            "type": job.schedule.type,
            "day_of_week": job.schedule.day_of_week,
            "time": job.schedule.time,
        },
        "runtime": {"type": job.runtime.type, "env": job.runtime.env},
        "working_directory": str(job.working_directory),
        "command": list(job.command),
        "artifact_root": str(job.outputs.artifact_root),
        "resources": list(job.resources),
    }

def _run_to_dict(run: RunRecord) -> dict[str, Any]:
    return {
        "id": run.id,
        "job_id": run.job_id,
        "status": run.status,
        "created_at": run.created_at,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "return_code": run.return_code,
        "log_file": run.log_file,
        "manifest_path": run.manifest_path,
        "artifacts": run.artifacts or [],
        "error": run.error,
    }


def _read_log(log_file: str | None) -> str:
    if not log_file:
        return ""
    path = Path(log_file)
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    return text[-20000:]


def _file_response(path_value: str) -> FileResponse:
    path = Path(path_value)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {path}")
    return FileResponse(path=path, filename=path.name)
