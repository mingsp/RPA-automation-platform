# Enterprise Automation Platform Blueprint

## Product Goal

SpanAI Automation should become the internal replacement for scattered Yingdao and Playwright scripts: a single place to discover scripts, run them, schedule them, monitor them, inspect logs, download artifacts, and understand failures.

The platform must support many workflows, not only finance:

- Finance weekly exports.
- Realtime business data.
- T-1 business data.
- Future browser automations migrated from Yingdao.
- Future non-browser automations.

## Non-Negotiable Requirements

1. **Correct business dates:** Weekly finance exports always use the previous Monday-to-Sunday business window, no matter which weekday the job is triggered.
2. **Parallel execution:** One machine must be able to run multiple jobs at the same time, limited by configured worker slots and resource locks.
3. **Asynchronous export lifecycle:** Browser scripts should submit export tasks, capture export IDs or record URLs, release the page when possible, and poll for readiness later.
4. **Portable deployment:** No committed local drive letters, usernames, or machine-specific paths.
5. **Enterprise visibility:** Operators need status, schedules, ownership, logs, artifacts, retries, and environment health from the UI.

## Target Architecture

```mermaid
flowchart TB
  UI["Web UI"]
  API["Platform API"]
  Registry["Job Registry"]
  Queue["Run Queue"]
  Workers["Worker Slots"]
  Locks["Resource Locks"]
  BrowserPool["Browser / CDP Pool"]
  Scripts["Automation Packages"]
  Pollers["Export Pollers"]
  ArtifactStore["Artifact Store"]
  RunStore["Run Store"]
  Logs["Log Store"]

  UI --> API
  API --> Registry
  API --> Queue
  Queue --> Workers
  Workers --> Locks
  Workers --> Scripts
  Scripts --> BrowserPool
  Scripts --> Pollers
  Pollers --> ArtifactStore
  Workers --> RunStore
  Workers --> Logs
  UI --> RunStore
  UI --> Logs
  UI --> ArtifactStore
```

## Enterprise Modules

### Control Plane

- Job registry.
- Job catalog and ownership.
- Manual run, retry, cancel, enable, disable.
- Schedule management.
- Run history and audit log.

### Execution Plane

- Run dispatcher.
- Worker pool.
- Resource lock manager.
- Runtime adapters for conda, local Python, and future server workers.
- Phase-aware run state updates.

### Automation SDK

Every automation package should expose the same high-level contract:

```python
submit_export(...) -> PendingExport
PendingExport.collect() -> ExportedFile | None
```

This keeps browser work and polling work separate. Scripts can submit all export tasks first, then poll each task without freezing the whole run.

### Artifact Pipeline

- Raw file staging.
- Final file validation.
- Manifest generation.
- Artifact download from UI.
- Future retention and DingTalk delivery.

### Observability

- Structured run phases.
- Logs per run.
- Manifest per run.
- Validation summaries.
- Environment checks.
- Future alerting and DingTalk notifications.

## Execution Model

### Run Queue

Each run moves through explicit phases:

1. `queued`
2. `starting`
3. `submitting`
4. `polling`
5. `downloading`
6. `validating`
7. `success` or `failed`

The current local prototype has `queued/running/success/failed`; the production model should add phase-level status so operators can see whether a job is waiting for a browser, waiting for a platform export record, downloading a large file, or validating a workbook.

### Parallel Workers

Add a platform setting:

```text
SPANAI_MAX_PARALLEL_RUNS=3
```

The worker pool should run at most that many jobs at the same time. More jobs remain queued.

### Resource Locks

Parallel does not mean every job can share every resource. Jobs declare locks:

```yaml
resources:
  browser_profile: default-chrome-profile
  platforms:
    - taobao
    - jd
    - douyin
```

The platform can then allow safe parallelism:

- Finance export and a non-browser data cleanup job can run together.
- Two jobs needing the same single Chrome profile may need to run one at a time.
- Jobs using separate accounts/profiles can run in parallel.

## Asynchronous Export Lifecycle

Browser download should not be the main synchronization primitive. A more reliable pattern is:

1. Open platform page.
2. Set filters/date range.
3. Click export.
4. Capture export task ID, download record ID, or backend record API URL.
5. Move on to the next platform or next job phase.
6. Poll export record API every N seconds.
7. When ready, download from the signed file URL.
8. Validate the file.
9. Record artifact and manifest.

This avoids blocking the whole job on a large browser download and is also easier to retry.

The finance package now follows this contract at the runner level:

1. Submit Taobao export task.
2. Submit JD export task.
3. Submit Douyin export task.
4. Poll all pending tasks in rounds.
5. Finalize each task when its file is available and validated.

Taobao still uses a browser download for the final file transfer because its export center currently exposes the download action through the page. The script therefore resets Chrome's download directory immediately before clicking Taobao's final download action and then polls the local download directory for a completed file.

## Finance-Specific Date Guard

For Taobao, “订单完成时间” can legitimately cross into Monday after a Sunday night order. The validation rule is therefore:

- Validate `账单日期`, not `订单完成时间`.
- Required Taobao business range for the 2026-05-25 run is `2026-05-18` to `2026-05-24`.
- If any required sheet has `账单日期` outside that window, fail the run.

## Yingdao Migration Workflow

Existing Yingdao scripts should be treated as source-of-truth migration assets:

1. Collect Yingdao export package or script file.
2. Collect operation video as visual reference.
3. Extract selectors, wait conditions, branching, retries, pop-up handling, and file rules.
4. Rebuild as Playwright package.
5. Add tests for date logic, file processing, manifest, and export-record parsing.
6. Register in platform YAML.
7. Run through local platform before scheduling.

If no Yingdao script exists, the requester must provide a precise operation spec with entry URL, account scope, date rules, clicks, pop-ups, success signals, failure signals, output contract, and retry expectations.

## UI Information Architecture

### Control Center

- Worker slot usage.
- Jobs currently running.
- Jobs waiting in queue.
- Recent failures.
- Environment health.
- Latest artifacts.

### Scripts

- Category, owner, schedule, runtime, enabled state.
- Manual run action.
- Last success/failure.
- Resource lock summary.

### Run Detail

- Phase timeline.
- Current phase.
- Full log.
- Manifest.
- Artifact list.
- Retry button.
- Failure summary.

### Artifacts

- File name.
- Job.
- Platform.
- Business date range.
- Validation status.
- Size.
- Created time.
- Download action.

### Environment

- Chrome/CDP status.
- Logged-in profile status when detectable.
- Conda environment status.
- Output directory access.
- Worker slot configuration.

## Implementation Phases

### Phase 1: Harden Local Finance

- Add Taobao bill-date validation.
- Keep machine paths in env variables only.
- Ensure manifest explains business date range and validation result.

### Phase 2: Platform Parallel Runtime

- Add configurable worker pool.
- Add run phases.
- Add resource locks.
- Add cancellation and retry.
- Add queue visibility in UI.

### Phase 3: Async Export Engine

- Refactor all finance scripts into submit/poll/download/validate phases.
- Submit Taobao, JD, and Douyin export tasks before waiting for large downloads.
- Poll export records rather than freezing on browser download events.
- Persist export task IDs in manifest for recovery.

### Phase 4: Enterprise Operations

- Add role-based access.
- Add DingTalk notification and file delivery.
- Add artifact retention policy.
- Add deployment documentation for local machine and server mode.
- Add audit logs for who ran what and when.
