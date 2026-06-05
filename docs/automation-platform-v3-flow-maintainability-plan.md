# Automation Platform V3 Flow Maintainability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an enterprise-grade flow observability layer so Playwright and pure-script migrations remain understandable, maintainable, and easy to troubleshoot after replacing Yingdao RPA.

**Architecture:** The platform presents every task through four stable layers: blueprint, runtime progress, evidence, and failure replay. Scripts report business step events, the backend normalizes them into business-facing view models, and the frontend renders maintainable process cards instead of raw logs or technical fields.

**Tech Stack:** FastAPI, SQLite run store, Python task runner, React/Vite frontend, YAML registry, Playwright/pure Python automation tasks.

---

## Target Four-Layer Model

### Layer 1: Flow Blueprint

Purpose: make every migrated task readable before it runs.

Concrete capabilities:

- A task must show its business objective, owner, execution machine, schedule, delivery target, and production state.
- A task must show the gold-standard business steps extracted from Yingdao flow or Python code.
- Each step must have a human-readable action name, lane, stage, expected output, evidence expectation, and guardrail.
- The blueprint must be useful even when there are no run records.

First implementation:

- Keep registry/Yingdao-derived step definitions as the source.
- Normalize step lanes into business words: page operation, wait/download, get data, organize data, write result, deliver result.
- Add a “flow maintainability” view model to the backend so the frontend can render this layer consistently.

### Layer 2: Runtime Progress

Purpose: tell maintainers where a task is right now.

Concrete capabilities:

- A run must show percent complete, current focus step, completed/running/failed/pending counts.
- A run must collapse stale running steps when the whole run has already succeeded.
- A run must show business summaries rather than raw technical keys.
- Long-running exports and API ingests must show step-level progress, not only global run status.

First implementation:

- Continue using `SPANAI_STEP_EVENT` for dynamic steps.
- Normalize evidence into summaries such as date range, row counts, file names, screenshots.
- Keep raw logs visible, but do not force business users to read logs first.

### Layer 3: Evidence

Purpose: replace Yingdao’s visual execution comfort with durable proof.

Concrete capabilities:

- Playwright tasks: screenshots, page state, URL, download records, pushed files.
- Pure script tasks: original print logs, output file, manifest, DingTalk receipt.
- Ingest tasks: date range, target table, read rows, overwritten rows, inserted rows, manifest.
- Evidence must be attached to steps where possible.

First implementation:

- Show evidence summary on each run step.
- Keep the run log panel and full log download.
- Show evidence readiness in the run detail.

### Layer 4: Failure Replay

Purpose: make failures actionable without rereading all code.

Concrete capabilities:

- Identify failed step and last successful step.
- Show business error, raw error, and latest log context.
- Suggest safe next action: retry, check login, check database, check delivery config, or manual confirmation.
- Warn when retrying can duplicate export,入库,推送, or开票.

First implementation:

- Add backend failure diagnostic model.
- Add frontend failure replay card.
- Use task type and step lane to generate recovery guidance.

---

## Implementation Tasks

### Task 1: Backend Flow Maintainability View Model

**Files:**

- Modify: `automation_platform/control_plane.py`
- Modify: `automation_platform/web.py`
- Test: `tests/test_web.py`

- [ ] Add `job_flow_maintenance(job)` with four layer summaries.
- [ ] Add `run_failure_diagnostic(run, job, recorded_steps)` with failed step, last success step, retry risk, and suggested action.
- [ ] Return these models from `/api/jobs/{job_id}` and `/api/runs/{run_id}`.
- [ ] Add tests for four-layer payload and failure diagnostic payload.

### Task 2: Frontend Flow Maintainability Panels

**Files:**

- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/index.css`

- [ ] Add a compact four-layer “流程维护视图” panel to job detail and run detail.
- [ ] Add failure replay panel only when a run fails or has a failed step.
- [ ] Keep cards business-facing and remove selector, field-key, or local-path language.
- [ ] Run `npm run build`.

### Task 3: Evidence Summary Contract

**Files:**

- Modify: `automation_platform/control_plane.py`
- Modify: `frontend/src/App.jsx`
- Test: `tests/test_web.py`

- [ ] Keep raw evidence in API but show `evidence_summary` in UI.
- [ ] Prefer date range, date, read rows, overwrite rows, inserted rows, file name, screenshot state.
- [ ] Do not expose internal field names as primary card text.

### Task 4: T-1 Task Reclassification

**Files:**

- Move:
  - `registry/finance/settlement/finance-profit-loss-by-channel-ingest.yaml`
  - `registry/finance/settlement/finance-profit-loss-all-channel-ingest.yaml`
- Create:
  - `registry/t1/profit-loss/finance-profit-loss-by-channel-ingest.yaml`
  - `registry/t1/profit-loss/finance-profit-loss-all-channel-ingest.yaml`
- Modify: `automation_platform/control_plane.py`
- Test: platform registry and web tests.

- [ ] Change category from `finance` to `t1`.
- [ ] Change folder from `settlement` to `profit-loss`.
- [ ] Add T-1 folder metadata “盈亏分析入库”.
- [ ] Keep task IDs stable so historical run records remain resolvable.

### Task 5: Deployment and Verification

**Files:**

- No source file changes beyond Tasks 1-4.

- [ ] Run platform tests.
- [ ] Run finance-processing profit-loss tests.
- [ ] Build frontend.
- [ ] Deploy to server release.
- [ ] Verify `/api/jobs`, `/api/runs/{id}`, and T-1 directory display.

### Task 6: Hourly Run Report Reuse

**Reference package:**

- Read-only reference: `自动化调度系统/yingdaorpa_dispatchsystem`
- Reference data: `自动化调度系统/task_queue.csv`

Reusable business rule:

- Every hour, read tasks updated in the latest hour.
- Only report completed and failed runs.
- The report must include task name, status, planned time, retry count or output count, and execution account/worker when available.
- Failed runs must include the most useful failure log excerpt, so the receiver can decide whether to retry or ask for manual support without opening the platform first.

Platform implementation choice:

- Do not copy the old package's hardcoded DingTalk credentials or task table connection.
- Use SpanAI platform run records as the source of truth.
- Keep hourly reporting separate from task execution, so report failure does not affect business task execution.
- Use private server settings to enable the report schedule and DingTalk target.

- [x] Add `/api/reports/hourly` preview endpoint.
- [x] Add `/api/reports/hourly/send` manual send endpoint.
- [x] Add optional hourly scheduler controlled by private environment settings.
- [x] Extract failure log summary from recent error lines.
- [x] Keep daily schedules disabled by default until hourly reporting is stable.

---

## Acceptance Criteria

- Run detail can be understood without opening code.
- Failed run explains failed step, last success step, and safe next action.
- Evidence is shown as business summaries, not raw JSON keys.
- Two profit-loss ingest tasks appear under T-1 数据 / 盈亏分析入库.
- Existing run history still resolves by unchanged task IDs.
- Tests pass and frontend builds.
