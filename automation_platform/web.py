from __future__ import annotations

import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from .control_plane import (
    build_automation_cards,
    build_file_delivery_items,
    build_platform_overview,
    business_steps_for_job,
    build_run_items,
    category_label,
    default_worker,
    delivery_label,
    folder_label,
    latest_runs_by_job,
    job_acceptance_criteria,
    job_business_profile,
    job_documentation_links,
    job_execution_policy,
    job_flow_maintenance,
    job_observability_contract,
    job_process_flow,
    job_production_checklist,
    job_resource_lock_items,
    job_risk_controls,
    platform_modules,
    production_status,
    run_business_steps,
    run_execution_visual,
    run_failure_diagnostic,
    run_timeline,
    schedule_label,
    status_label,
    task_type,
    task_type_label,
)
from .dispatcher import RunDispatcher
from .delivery.routing import RoutedRunDelivery
from .environment import check_cdp_endpoint
from .external_schedule import ExternalScheduleProvider
from .hourly_report import HourlyRunReporter
from .platform_config import PlatformConfigStore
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
    config_store = PlatformConfigStore(settings.data_dir / "platform_config.json")
    schedule_provider = ExternalScheduleProvider(settings.external_schedule_mysql)
    delivery = _build_delivery(settings, config_store)
    runner = runner or JobRunner(
        script_repo=settings.script_repo,
        store=store,
        log_dir=settings.log_dir,
        python_executable=settings.python_executable,
        conda_executable=settings.conda_executable,
        delivery=delivery,
    )
    dispatcher = dispatcher or RunDispatcher(store=store, runner=runner, max_workers=settings.max_parallel_runs)
    scheduler_dispatcher = _build_scheduler_dispatcher(jobs_by_id, store, dispatcher, settings)
    scheduler = configure_scheduler(jobs, scheduler_dispatcher, settings) if settings.start_scheduler else None
    hourly_reporter = HourlyRunReporter(store=store, jobs_by_id=jobs_by_id, settings=settings)
    hourly_report_scheduler = _build_hourly_report_scheduler(hourly_reporter, settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if scheduler:
            scheduler.start()
        if hourly_report_scheduler:
            hourly_report_scheduler.start()
        try:
            yield
        finally:
            if hourly_report_scheduler:
                hourly_report_scheduler.shutdown(wait=False)
            if scheduler:
                scheduler.shutdown(wait=False)
            dispatcher.shutdown()

    app = FastAPI(title="SpanAI Automation Platform", lifespan=lifespan)
    app.state.settings = settings
    app.state.jobs = jobs
    app.state.jobs_by_id = jobs_by_id
    app.state.store = store
    app.state.config_store = config_store
    app.state.schedule_provider = schedule_provider
    app.state.runner = runner
    app.state.dispatcher = dispatcher
    app.state.hourly_reporter = hourly_reporter

    if scheduler:
        app.state.scheduler = scheduler
    if hourly_report_scheduler:
        app.state.hourly_report_scheduler = hourly_report_scheduler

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
        latest_runs = latest_runs_by_job(jobs, store.list_runs())
        cards = {card.id: card for card in build_automation_cards(jobs, latest_runs, settings)}
        return {"jobs": [_job_to_dict(job, cards.get(job.id), config_store, settings) for job in jobs]}

    @app.get("/api/jobs/{job_id}")
    def api_job_detail(job_id: str) -> dict[str, Any]:
        job = _job_or_404(jobs_by_id, job_id)
        latest = store.list_runs_for_job(job.id, limit=1)
        card = build_automation_cards(jobs=[job], latest_runs={job.id: latest[0] if latest else None}, settings=settings)[0]
        runs = store.list_runs_for_job(job.id)
        return {
            "job": _job_to_dict(job, card, config_store, settings),
            "business_steps": list(business_steps_for_job(job)),
            "process_flow": job_process_flow(job),
            "flow_maintenance": job_flow_maintenance(job),
            "business_profile": job_business_profile(job),
            "execution_policy": job_execution_policy(job),
            "observability_contract": list(job_observability_contract(job)),
            "production_checklist": list(job_production_checklist(job, _delivery_target_info(job, config_store, settings)["configured"])),
            "risk_controls": list(job_risk_controls(job)),
            "documentation_links": list(job_documentation_links(job)),
            "acceptance_criteria": list(job_acceptance_criteria(job)),
            "resource_locks": list(job_resource_lock_items(job)),
            "runs": [item.__dict__ for item in build_run_items(runs, jobs_by_id, settings)],
        }

    @app.get("/api/overview")
    def api_overview() -> dict[str, Any]:
        overview = build_platform_overview(jobs, store.list_runs(), store.list_artifacts(), settings).to_dict()
        return _apply_configured_delivery(overview, jobs, config_store, settings)

    @app.get("/api/modules")
    def api_modules() -> dict[str, Any]:
        return {"modules": list(platform_modules())}

    @app.post("/api/jobs/{job_id}/run")
    def api_run_job(job_id: str) -> dict[str, Any]:
        run = _queue_hybrid_run(jobs_by_id, store, dispatcher, settings, job_id)
        return {"run_id": run.id, "job_id": run.job_id, "status": run.status}

    @app.post("/api/worker/tasks/claim")
    async def api_worker_claim(request: Request) -> dict[str, Any]:
        _require_worker_token(request, settings)
        payload = await request.json()
        worker_id = _required_text(payload.get("worker_id"), "worker_id")
        requested_job_ids = _string_list(payload.get("job_ids"))
        enabled_job_ids = {job.id for job in jobs if job.enabled}
        allowed_job_ids = [job_id for job_id in (requested_job_ids or sorted(enabled_job_ids)) if job_id in enabled_job_ids]
        run = store.claim_next_run(worker_id, settings.log_dir, allowed_job_ids)
        if run is None:
            return {"task": None}
        job = jobs_by_id[run.job_id]
        return {"task": {"run_id": run.id, "job": _worker_job_to_dict(job), "business_steps": list(business_steps_for_job(job))}}

    @app.post("/api/worker/runs/{run_id}/heartbeat")
    async def api_worker_heartbeat(run_id: int, request: Request) -> dict[str, Any]:
        _require_worker_token(request, settings)
        payload = await request.json()
        worker_id = _required_text(payload.get("worker_id"), "worker_id")
        _assert_worker_owns_run(store, run_id, worker_id)
        run = store.heartbeat_run(run_id, worker_id)
        return {"run": _run_to_dict(run)}

    @app.post("/api/worker/runs/{run_id}/steps")
    async def api_worker_run_step(run_id: int, request: Request) -> dict[str, Any]:
        _require_worker_token(request, settings)
        payload = await request.json()
        worker_id = _required_text(payload.get("worker_id"), "worker_id")
        _assert_worker_owns_run(store, run_id, worker_id)
        step = store.upsert_run_step(
            run_id=run_id,
            step_key=_required_text(payload.get("step_key"), "step_key"),
            step_name=_required_text(payload.get("step_name"), "step_name"),
            status=_required_text(payload.get("status"), "status"),
            started_at=payload.get("started_at"),
            ended_at=payload.get("ended_at"),
            duration_ms=payload.get("duration_ms"),
            business_summary=payload.get("business_summary"),
            evidence=payload.get("evidence") if isinstance(payload.get("evidence"), dict) else {},
            error=payload.get("error"),
        )
        return {"step": step.__dict__}

    @app.post("/api/worker/runs/{run_id}/upload")
    async def api_worker_upload(run_id: int, request: Request) -> dict[str, Any]:
        _require_worker_token(request, settings)
        worker_id = _required_text(request.query_params.get("worker_id"), "worker_id")
        kind = _required_text(request.query_params.get("kind"), "kind")
        filename = _safe_filename(_required_text(request.query_params.get("filename"), "filename"))
        _assert_worker_owns_run(store, run_id, worker_id)
        if kind not in {"artifact", "manifest", "log", "screenshot"}:
            raise HTTPException(status_code=400, detail=f"Unsupported worker upload kind: {kind}")
        content = await request.body()
        path = _worker_upload_path(settings, store.get_run(run_id), kind, filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return {"file": {"kind": kind, "name": path.name, "path": str(path), "size_bytes": path.stat().st_size}}

    @app.post("/api/worker/runs/{run_id}/finish")
    async def api_worker_finish(run_id: int, request: Request) -> dict[str, Any]:
        _require_worker_token(request, settings)
        payload = await request.json()
        worker_id = _required_text(payload.get("worker_id"), "worker_id")
        _assert_worker_owns_run(store, run_id, worker_id)
        status = str(payload.get("status", "")).strip()
        if status not in {"success", "failed"}:
            raise HTTPException(status_code=400, detail=f"Unsupported worker finish status: {status}")
        manifest_path = _optional_data_path(payload.get("manifest_path"), settings)
        artifacts = [_required_data_path(path, settings) for path in _string_list(payload.get("artifacts"))]
        run = store.finish_run(
            run_id,
            status=status,
            return_code=payload.get("return_code"),
            manifest_path=manifest_path,
            artifacts=[str(path) for path in artifacts],
            error=payload.get("error"),
        )
        return {"run": _run_to_dict(run)}

    @app.get("/api/runs")
    def api_runs() -> dict[str, Any]:
        runs = store.list_runs()
        return {
            "runs": [_run_to_dict(run) for run in runs],
            "items": [item.__dict__ for item in build_run_items(runs, jobs_by_id, settings)],
        }

    @app.get("/api/runs/{run_id}")
    def api_run_detail(run_id: int) -> dict[str, Any]:
        run = _run_or_404(store, run_id)
        run_item = build_run_items([run], jobs_by_id, settings)[0]
        job = _job_or_404(jobs_by_id, run.job_id)
        recorded_steps = store.list_run_steps(run.id)
        return {
            "run": _run_to_dict(run),
            "item": run_item.__dict__,
            "timeline": [step.__dict__ for step in run_timeline(run)],
            "business_steps": list(run_business_steps(job, recorded_steps, run)),
            "execution_visual": run_execution_visual(run, job, recorded_steps),
            "flow_maintenance": job_flow_maintenance(job),
            "failure_diagnostic": run_failure_diagnostic(run, job, recorded_steps),
            "artifacts": [
                {
                    "index": index,
                    "name": Path(artifact).name,
                    "download_url": f"/runs/{run.id}/artifacts/{index}/download",
                }
                for index, artifact in enumerate(run.artifacts or [])
            ],
            "log_download_url": f"/runs/{run.id}/log/download" if run.log_file else None,
            "log_preview": _read_log(run.log_file),
            "manifest_download_url": f"/runs/{run.id}/manifest/download" if run.manifest_path else None,
        }

    @app.get("/api/artifacts")
    def api_artifacts() -> dict[str, Any]:
        runs = store.list_runs()
        artifacts = store.list_artifacts()
        return {
            "artifacts": [item.__dict__ for item in build_file_delivery_items(artifacts, {run.id: run for run in runs}, jobs_by_id, settings)]
        }

    @app.get("/api/evidence")
    def api_evidence() -> dict[str, Any]:
        runs = store.list_runs()
        artifacts = store.list_artifacts()
        artifact_items = [item.__dict__ for item in build_file_delivery_items(artifacts, {run.id: run for run in runs}, jobs_by_id, settings)]
        return {
            "summary": {
                "artifact_count": len(artifacts),
                "manifest_count": sum(1 for run in runs if run.manifest_path),
                "log_count": sum(1 for run in runs if run.log_file),
                "failed_runs": sum(1 for run in runs if run.status == "failed"),
            },
            "requirements": _evidence_requirements(jobs),
            "artifacts": artifact_items,
        }

    @app.get("/api/reports/hourly")
    def api_hourly_report_preview() -> dict[str, Any]:
        report = hourly_reporter.build_report()
        return report.to_dict()

    @app.post("/api/reports/hourly/send")
    async def api_hourly_report_send(request: Request) -> dict[str, Any]:
        payload = await _optional_json(request)
        report = hourly_reporter.send_report(include_empty=bool(payload.get("include_empty")))
        return report.to_dict()

    @app.get("/api/integrations")
    def api_integrations() -> dict[str, Any]:
        overview = build_platform_overview(jobs, store.list_runs(), store.list_artifacts(), settings).to_dict()
        overview = _apply_configured_delivery(overview, jobs, config_store, settings)
        return {"integrations": overview["integrations"]}

    @app.get("/api/environment")
    def api_environment() -> dict[str, Any]:
        browser_environment = check_cdp_endpoint(settings.cdp_endpoint)
        return {"browser": browser_environment.__dict__}

    @app.get("/api/workers")
    def api_workers() -> dict[str, Any]:
        worker_ids = sorted({default_worker(job) for job in jobs})
        runs = store.list_runs()
        workers = [_worker_summary(worker_id, jobs, runs, store) for worker_id in worker_ids]
        return {
            "workers": workers,
            "summary": {
                "worker_count": len(workers),
                "ready_count": sum(1 for worker in workers if worker["status"] == "ready"),
                "running_count": sum(worker["running_count"] for worker in workers),
                "task_count": sum(worker["task_count"] for worker in workers),
            },
        }

    @app.get("/api/external-schedules")
    def api_external_schedules() -> dict[str, Any]:
        matches = [
            schedule_provider.match_job(job, schedule_label(job)).to_dict()
            for job in jobs
        ]
        return {
            "source": "mysql",
            "status": schedule_provider.status(),
            "summary": {
                "total": len(matches),
                "matched": sum(1 for item in matches if item["status"] == "matched"),
                "different": sum(1 for item in matches if item["status"] == "different"),
                "unmatched": sum(1 for item in matches if item["status"] == "unmatched"),
            },
            "matches": matches,
        }

    @app.get("/api/settings")
    def api_settings() -> dict[str, Any]:
        return config_store.public_settings(jobs, settings)

    @app.post("/api/settings/delivery-targets")
    async def api_save_delivery_target(request: Request) -> dict[str, Any]:
        payload = await request.json()
        try:
            target = config_store.upsert_delivery_target(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"target": target.public_dict()}

    @app.post("/api/settings/job-delivery")
    async def api_set_job_delivery(request: Request) -> dict[str, Any]:
        payload = await request.json()
        job_id = str(payload.get("job_id", ""))
        target_id = payload.get("target_id")
        _job_or_404(jobs_by_id, job_id)
        config_store.set_job_delivery_target(job_id, str(target_id) if target_id else None)
        return {"job_id": job_id, "target_id": target_id}

    @app.post("/api/settings/browser-profile")
    async def api_set_browser_profile(request: Request) -> dict[str, Any]:
        payload = await request.json()
        mode = str(payload.get("mode", "automation"))
        config_store.set_browser_profile_mode(mode)
        return {"browser_profile_mode": "automation"}

    @app.post("/api/settings/clear-runs")
    def api_clear_runs() -> dict[str, Any]:
        cleared = store.clear_runs()
        return {"cleared": cleared}

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
        file_path = dist_dir / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)

        index_path = dist_dir / "index.html"
        if index_path.exists():
            return FileResponse(index_path)

        raise HTTPException(status_code=404, detail="Not Found")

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


def _queue_hybrid_run(
    jobs_by_id: dict[str, AutomationJob],
    store: RunStore,
    dispatcher: Any,
    settings: Settings,
    job_id: str,
) -> RunRecord:
    job = _job_or_404(jobs_by_id, job_id)
    if not job.enabled:
        raise HTTPException(status_code=400, detail=f"Job is disabled: {job_id}")
    if settings.control_only and _job_requires_worker(job):
        return store.create_run(job.id)
    return dispatcher.queue(job)


def _queue_worker_run(
    jobs_by_id: dict[str, AutomationJob],
    store: RunStore,
    job_id: str,
) -> RunRecord:
    job = _job_or_404(jobs_by_id, job_id)
    if not job.enabled:
        raise HTTPException(status_code=400, detail=f"Job is disabled: {job_id}")
    return store.create_run(job.id)


class _HybridSchedulerDispatcher:
    def __init__(self, store: RunStore, dispatcher: Any, control_only: bool) -> None:
        self.store = store
        self.dispatcher = dispatcher
        self.control_only = control_only

    def queue(self, job: AutomationJob) -> RunRecord:
        if self.control_only and _job_requires_worker(job):
            return self.store.create_run(job.id)
        return self.dispatcher.queue(job)


def _build_scheduler_dispatcher(
    jobs_by_id: dict[str, AutomationJob],
    store: RunStore,
    dispatcher: Any,
    settings: Settings,
) -> _HybridSchedulerDispatcher | Any:
    if not settings.control_only:
        return dispatcher
    return _HybridSchedulerDispatcher(store, dispatcher, control_only=True)


def _build_hourly_report_scheduler(hourly_reporter: HourlyRunReporter, settings: Settings):
    if not settings.hourly_report_enabled:
        return None
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger

    minute = max(0, min(59, settings.hourly_report_minute))
    scheduler = BackgroundScheduler(timezone=settings.timezone)
    scheduler.add_job(
        hourly_reporter.send_report,
        trigger=CronTrigger(minute=minute, timezone=settings.timezone),
        id="hourly_run_report",
        replace_existing=True,
        misfire_grace_time=300,
    )
    return scheduler


def _job_requires_worker(job: AutomationJob) -> bool:
    if any(resource.startswith("chrome-profile:") for resource in job.resources):
        return True
    if (job.task_type or "").strip().lower() == "playwright":
        return True
    return False


def _build_delivery(settings: Settings, config_store: PlatformConfigStore) -> RoutedRunDelivery | None:
    return RoutedRunDelivery(config_store, settings)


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


def _job_to_dict(
    job: AutomationJob,
    card: Any | None = None,
    config_store: PlatformConfigStore | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    target_info = _delivery_target_info(job, config_store, settings)
    control_only = bool(settings and settings.control_only)
    return {
        "id": job.id,
        "name": job.name,
        "category": job.category,
        "domain": category_label(job.category),
        "folder": job.folder,
        "folder_label": folder_label(job.category, job.folder),
        "description": job.description,
        "delivery_target": job.delivery_target,
        "delivery_target_id": target_info["target_id"],
        "delivery_target_name": target_info["target_name"],
        "delivery_target_configured": target_info["configured"],
        "owner": job.owner,
        "enabled": job.enabled,
        "control_only": control_only,
        "runnable": job.enabled,
        "schedule": {
            "type": job.schedule.type,
            "day_of_week": job.schedule.day_of_week,
            "day_of_month": job.schedule.day_of_month,
            "time": job.schedule.time,
            "cron": job.schedule.cron,
        },
        "schedule_label": schedule_label(job),
        "runtime": {"type": job.runtime.type, "env": job.runtime.env},
        "task_type": task_type(job),
        "task_type_label": task_type_label(job),
        "default_worker": default_worker(job),
        "maintainer": job.maintainer or job.owner,
        "production_status": production_status(job),
        "production_status_label": status_label(production_status(job)),
        "external_schedule": ExternalScheduleProvider(settings.external_schedule_mysql).match_job(job, schedule_label(job)).to_dict() if settings else None,
        "working_directory": str(job.working_directory),
        "command": list(job.command),
        "artifact_root": str(job.outputs.artifact_root),
        "resources": list(job.resources),
        "latest_status": card.latest_status if card else "none",
        "latest_status_label": card.latest_status_label if card else "暂无记录",
        "delivery": card.delivery if card else "未记录",
    }


def _delivery_target_info(
    job: AutomationJob,
    config_store: PlatformConfigStore | None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    if _job_writes_database(job):
        return {
            "target_id": job.delivery_target,
            "target_name": _delivery_target_display_name(job.delivery_target),
            "configured": True,
        }
    settings_info = _settings_delivery_target_info(job, settings)
    if not config_store:
        return settings_info
    config = config_store.load()
    target_id = config.job_delivery_targets.get(job.id) or job.delivery_target
    target = next((item for item in config.delivery_targets if item.id == target_id), None)
    if target:
        return {
            "target_id": target_id,
            "target_name": target.name,
            "configured": target.is_configured,
        }
    if not target and settings_info["configured"]:
        return settings_info
    return {
        "target_id": target_id,
        "target_name": _delivery_target_display_name(target_id),
        "configured": _declared_delivery_target_ready(job, target_id),
    }


def _settings_delivery_target_info(job: AutomationJob, settings: Settings | None) -> dict[str, Any]:
    if _job_writes_database(job):
        return {
            "target_id": job.delivery_target,
            "target_name": _delivery_target_display_name(job.delivery_target),
            "configured": True,
        }
    configured = bool(settings and settings.dingtalk.is_configured)
    return {
        "target_id": job.delivery_target,
        "target_name": _delivery_target_display_name(job.delivery_target) if job.delivery_target else ("钉钉文件推送" if configured else ""),
        "configured": configured or _declared_delivery_target_ready(job, job.delivery_target),
    }


def _worker_job_to_dict(job: AutomationJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "name": job.name,
        "category": job.category,
        "folder": job.folder,
        "description": job.description,
        "delivery_target": job.delivery_target,
        "owner": job.owner,
        "runtime": {"type": job.runtime.type, "env": job.runtime.env},
        "task_type": task_type(job),
        "default_worker": default_worker(job),
        "production_status": production_status(job),
        "working_directory": str(job.working_directory),
        "command": list(job.command),
        "resources": list(job.resources),
    }


def _require_worker_token(request: Request, settings: Settings) -> None:
    if not settings.worker_token:
        return
    token = request.headers.get("X-SpanAI-Worker-Token", "")
    if not secrets.compare_digest(token, settings.worker_token):
        raise HTTPException(status_code=401, detail="Invalid worker token")


def _assert_worker_owns_run(store: RunStore, run_id: int, worker_id: str) -> None:
    try:
        assigned_worker = store.worker_for_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if assigned_worker != worker_id:
        raise HTTPException(status_code=409, detail=f"Run {run_id} is not assigned to worker {worker_id}")


def _required_text(value: Any, field_name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail=f"{field_name} is required")
    return text


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise HTTPException(status_code=400, detail="Expected a list")
    return [str(item).strip() for item in value if str(item).strip()]


async def _optional_json(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _safe_filename(value: str) -> str:
    name = Path(value).name
    if not name or name in {".", ".."}:
        raise HTTPException(status_code=400, detail="filename is invalid")
    return name


def _worker_upload_path(settings: Settings, run: RunRecord, kind: str, filename: str) -> Path:
    if kind == "log":
        return Path(run.log_file) if run.log_file else settings.log_dir / f"run_{run.id}_{run.job_id}.worker.log"
    if kind == "manifest":
        return settings.data_dir / "worker-files" / f"run_{run.id}" / "manifest" / filename
    if kind == "screenshot":
        return settings.data_dir / "worker-files" / f"run_{run.id}" / "screenshots" / filename
    return settings.data_dir / "worker-files" / f"run_{run.id}" / "artifacts" / filename


def _optional_data_path(value: Any, settings: Settings) -> Path | None:
    if not value:
        return None
    return _required_data_path(value, settings)


def _required_data_path(value: Any, settings: Settings) -> Path:
    path = Path(str(value))
    try:
        path.resolve().relative_to(settings.data_dir.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Path is outside platform data directory: {path}") from exc
    return path


def _apply_configured_delivery(
    overview: dict[str, Any],
    jobs: list[AutomationJob],
    config_store: PlatformConfigStore,
    settings: Settings,
) -> dict[str, Any]:
    delivery_by_job = {job.id: _delivery_target_info(job, config_store, settings) for job in jobs}
    any_configured = settings.dingtalk.is_configured or any(item["configured"] for item in delivery_by_job.values())
    for directory in overview.get("automation_directories", []):
        for folder in directory.get("folders", []):
            for job_card in folder.get("jobs", []):
                job = next((item for item in jobs if item.id == job_card.get("id")), None)
                info = delivery_by_job.get(job_card.get("id"), {})
                target_name = info.get("target_name")
                job_card["delivery"] = _delivery_summary_for_card(job, info)
                job_card["delivery_target_id"] = info.get("target_id")
                job_card["delivery_target_name"] = target_name
                job_card["delivery_target_configured"] = bool(info.get("configured"))
                job_card["control_only"] = settings.control_only
                job_card["runnable"] = bool(job_card.get("enabled"))
    for plane in overview.get("planes", []):
        if plane.get("key") == "delivery" and any_configured:
            plane["status"] = "ready"
            plane["summary"] = "业务任务已配置文件交付目标"
            plane["primary_metric"] = str(sum(1 for item in delivery_by_job.values() if item.get("configured")))
    if any_configured:
        overview["integrations"] = [
            {
                "key": "dingtalk",
                "name": "钉钉",
                "status": "configured",
                "summary": "已配置业务任务的钉钉文件交付目标",
            }
        ]
    return overview


def _job_writes_database(job: AutomationJob) -> bool:
    if task_type(job) == "api_ingest":
        return True
    if str(job.delivery_target or "").startswith("database:"):
        return True
    return any(resource.startswith("database:") for resource in job.resources) and ("ingest" in job.id or "入库" in job.name)


def _declared_delivery_target_ready(job: AutomationJob, target_id: str | None) -> bool:
    if not target_id:
        return False
    if str(target_id).startswith("database:"):
        return True
    if production_status(job) in {"scheduled", "production_ready", "platform_verified"}:
        return True
    return False


def _delivery_target_display_name(target_id: str | None) -> str:
    names = {
        "finance-production-dingtalk": "生产财务群文件推送",
        "finance-test-dingtalk": "测试群文件推送",
        "finance-delivery-fee-dingtalk": "配送费生产群文件推送",
        "finance-cost-price-dingtalk": "成本价生产群文件推送",
        "finance-invoice-dingtalk": "发票结果交付",
        "database:qnh-profit-loss-by-channel": "数据库入库",
        "database:qnh-profit-loss-all-channel": "数据库入库",
    }
    if not target_id:
        return ""
    if target_id in names:
        return names[target_id]
    if str(target_id).startswith("database:"):
        return "数据库入库"
    if "dingtalk" in str(target_id):
        return "钉钉文件推送"
    return str(target_id)


def _delivery_summary_for_card(job: AutomationJob | None, info: dict[str, Any]) -> str:
    if job and _job_writes_database(job):
        return "数据库入库"
    if job and production_status(job) == "manual_guard":
        return "人工确认后交付"
    target_name = str(info.get("target_name") or "")
    if info.get("configured") and target_name:
        return target_name
    if target_name:
        return f"{target_name}待配置"
    return "待配置交付目标"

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


def _worker_summary(worker_id: str, jobs: list[AutomationJob], runs: list[RunRecord], store: RunStore) -> dict[str, Any]:
    assigned_jobs = [job for job in jobs if default_worker(job) == worker_id]
    running_runs = [
        run
        for run in runs
        if run.status in {"queued", "running"} and store.worker_for_run(run.id) == worker_id
    ]
    claimed_runs = [run for run in runs if store.worker_for_run(run.id) == worker_id]
    success_count = sum(1 for run in claimed_runs if run.status == "success")
    failed_count = sum(1 for run in claimed_runs if run.status == "failed")
    return {
        "id": worker_id,
        "name": worker_id,
        "owner": assigned_jobs[0].owner if assigned_jobs else "待分配",
        "mode": "本地执行电脑",
        "login_environment": "本机 Chrome Profile" if any(task_type(job) == "playwright" for job in assigned_jobs) else "脚本运行环境",
        "parallel_capacity": 1 if any("chrome-profile" in resource for job in assigned_jobs for resource in job.resources) else 2,
        "status": "running" if running_runs else ("ready" if assigned_jobs else "pending"),
        "status_label": "运行中" if running_runs else ("可用" if assigned_jobs else "待分配"),
        "task_count": len(assigned_jobs),
        "running_count": len(running_runs),
        "success_count": success_count,
        "failed_count": failed_count,
        "last_run_id": claimed_runs[0].id if claimed_runs else None,
        "resource_tags": sorted({resource for job in assigned_jobs for resource in job.resources}),
        "jobs": [
            {
                "id": job.id,
                "name": job.name,
                "task_type_label": task_type_label(job),
                "production_status": production_status(job),
                "production_status_label": status_label(production_status(job)),
            }
            for job in assigned_jobs
        ],
    }


def _evidence_requirements(jobs: list[AutomationJob]) -> list[dict[str, Any]]:
    requirements: list[dict[str, Any]] = []
    seen: set[str] = set()
    for job in jobs:
        for requirement in job_observability_contract(job):
            key = requirement["key"]
            if key in seen:
                continue
            seen.add(key)
            requirements.append(
                {
                    **requirement,
                    "coverage": "建设中" if key in {"screenshots", "step_events", "row_count", "idempotency"} else "已接入",
                }
            )
    return requirements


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
