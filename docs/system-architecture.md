# SpanAI Automation Platform Architecture

## Goal

Build a local-first automation operations platform for SpanAI scripts. The platform should make Playwright automations visible, runnable, schedulable, auditable, and portable before they are moved to a shared server.

The first production workflow is `finance-weekly-export`. The same platform must later host finance, realtime, T-1, and other non-Playwright automation jobs.

Detailed enterprise requirements and phased rollout are tracked in `docs/enterprise-platform-blueprint.md`. Open-source reference notes are tracked in `docs/reference-architecture.md`.

## Repository Boundaries

- `automation-platform`: owns the web UI, scheduler, run history, logs, artifacts, environment checks, and execution orchestration.
- `playwright-automations`: owns Playwright business scripts and YAML job registry files.
- Machine-specific paths are never committed. Use environment variables such as `SPANAI_FINANCE_OUTPUT_DIR`, `SPANAI_PYTHON`, `SPANAI_SCRIPT_REPO`, and `SPANAI_PLATFORM_DATA_DIR`.

## System Modules

```mermaid
flowchart LR
  user["业务同事"] --> web["Automation Platform UI"]
  web --> registry["Job Registry YAML"]
  web --> control["Control Plane View Models"]
  web --> scheduler["Scheduler"]
  web --> runner["Runner"]
  control --> store
  scheduler --> runner
  runner --> scripts["Automation Packages"]
  scripts --> browser["Chrome CDP Session"]
  scripts --> artifacts["Local Artifact Directory"]
  runner --> store["SQLite Run Store"]
  runner --> logs["Run Logs"]
  runner --> dingtalk["DingTalk File Delivery"]
  web --> store
  web --> logs
  web --> artifacts
```

## Job Lifecycle

1. Register a script in `playwright-automations/registry/**/*.yaml`; the recommended layout is `registry/<domain>/<folder>/<task-id>.yaml`.
2. Platform loads metadata: name, category, owner, runtime, command, schedule, retry, artifact root, and resource locks.
3. User clicks run, or scheduler triggers the job.
4. Queue accepts the run if worker capacity and resource locks allow it.
5. Runner starts the job with the declared runtime.
6. Script writes a manifest containing status, week range, platform-level results, raw files, final files, validation summaries, and error details.
7. Platform uploads successful artifacts to DingTalk when the delivery channel is configured. The local test group currently uses `chatId + media_id`; enterprise robot `sampleFile` is also supported once the application robot is installed in the target group.
8. Platform records status, phase, return code, manifest path, artifacts, and logs. Delivery failure marks the run failed.
9. UI exposes run detail, log download, manifest download, artifact download, and retry/cancel actions.

## Parallel Execution

The platform must support multiple scripts running on one machine. Parallelism should be explicit and controlled:

- `SPANAI_MAX_PARALLEL_RUNS` controls total worker slots.
- Each job declares resource locks such as browser profile, platform account, output directory, or exclusive system resource.
- The queue runs jobs in parallel only when their locks do not conflict.
- UI shows worker usage, queued jobs, resource locks, and artifacts.

## Async Download Principle

Browser export and file retrieval are separate phases. Scripts should click export, capture task IDs or export-record API URLs, move on, and poll for completion later. Waiting for a browser download event is acceptable only as a short final retrieval step, not as the whole job's control flow.

## Script Migration Levels

### Level 1: Yingdao Flow Replay

Use when Yingdao already has a stable workflow. Preferred source material:

- Yingdao project/application export package or full script file.
- Operation video as secondary reference.
- Account, role, and page URL mapping.
- Exported sample files and expected sheet/file rules.

This is the fastest path because it exposes exact selectors, waits, branch conditions, pop-up handling, and retry decisions.

### Level 2: Video-Guided Migration

Use when only the operation video exists. It is workable, but each hidden state must be rediscovered in Playwright:

- Date picker binding behavior.
- Async export record API behavior.
- Download URL source.
- Pop-up timing.
- Table refresh behavior.
- Browser download event reliability.

### Level 3: New Automation Development

Use when Yingdao has no existing flow. The requester must provide a precise process spec:

- Entry URL and logged-in account scope.
- Business date range rule.
- Every click/input/filter in order.
- Expected pop-ups and when they appear.
- Success/failure signals.
- Download file naming and post-processing rules.
- Retry and timeout expectations.
- Final local output contract.

## Platform Roadmap

### Phase 1: Local Operations Console

- Job list grouped by category.
- Job detail page with schedule, runtime, command, and recent runs.
- Manual run button.
- Run detail page with live-ish log, manifest, and artifacts.
- CDP environment check.
- Local SQLite run history.

### Phase 2: Production-Ready Local Platform

- Job enable/disable controls.
- Configurable schedules from UI.
- Per-job concurrency lock.
- Retry queue and cancellation.
- Standard artifact browser.
- Standard secret/config validation before run.
- Health checklist for Chrome login, CDP, conda env, and output directory permissions.

### Phase 3: Shared Server Migration

- Service deployment with a persistent worker.
- Role-based access control.
- Server-side browser/session strategy.
- Centralized artifact storage.
- DingTalk notification and file push with retention policy.
- Audit log and retention policy.

## Coding Contract For Business Scripts

Every automation package should expose:

- A command-line entrypoint.
- A JSON manifest with consistent `status`, `output_dir`, and `platforms`.
- Deterministic output directory controlled by env or CLI argument.
- Focused tests for date logic, manifest logic, file post-processing, and platform-specific export record parsing.
- No hardcoded local user paths.

Business scripts should follow the script repository architecture in `RPA-playwright-automations/docs/repository-architecture.md`. In short, code is grouped by business domain package, task code lives under `tasks/<task_name>`, and registry files are grouped by business domain and platform folder.

Registry files may also be grouped by deeper business directories, such as `registry/t1/attendance/*.yaml`. Jobs that declare `runtime.type: python` run with `SPANAI_PYTHON`; if the registry command starts with `python`, the platform replaces that executable with `SPANAI_PYTHON`.

## Current Finance Contract

`finance-weekly-export` exports the previous Monday-to-Sunday window from:

- Taobao Flash: final workbook keeps exactly five finance-required sheets.
- JD Seconds: final workbook is extracted from the downloaded zip.
- Douyin Laike: final workbook is downloaded from the export record file URL.

The current local output is controlled by `SPANAI_FINANCE_OUTPUT_DIR`. When DingTalk delivery credentials are present, the three final workbooks are pushed to the configured test group after the run succeeds.
