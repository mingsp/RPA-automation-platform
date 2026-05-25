# SpanAI Automation Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the `SpanAI-Automation` two-repository structure, migrate the weekly finance Playwright scripts, and build a local web platform that can list, run, schedule, and inspect automation jobs.

**Architecture:** `playwright-automations` stores business automation packages and registry YAML files. `automation-platform` reads those registries, records runs in SQLite, executes commands through the configured runtime, and exposes a lightweight FastAPI web UI. The first version runs locally on Windows and keeps future server migration paths explicit.

**Tech Stack:** Python, Playwright, FastAPI, SQLite, PyYAML, APScheduler, pytest, GitHub CLI.

---

### Task 1: Create Official Repositories And Local Workspace

**Files:**
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations`
- Create GitHub repos: `SpanAI-Automation/automation-platform`, `SpanAI-Automation/playwright-automations`

- [ ] **Step 1: Verify organization access**

Run: `gh api orgs/SpanAI-Automation --jq .login`

Expected: `SpanAI-Automation`

- [ ] **Step 2: Create private repos if missing**

Run:

```powershell
gh repo view SpanAI-Automation/automation-platform 2>$null
if ($LASTEXITCODE -ne 0) { gh repo create SpanAI-Automation/automation-platform --private --description "Local-first automation management platform for SpanAI scripts" }

gh repo view SpanAI-Automation/playwright-automations 2>$null
if ($LASTEXITCODE -ne 0) { gh repo create SpanAI-Automation/playwright-automations --private --description "Playwright business automation scripts for SpanAI" }
```

Expected: both repos exist and are private.

- [ ] **Step 3: Clone both repos under the organization workspace**

Run:

```powershell
New-Item -ItemType Directory -Force -Path 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation' | Out-Null
gh repo clone SpanAI-Automation/automation-platform 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform'
gh repo clone SpanAI-Automation/playwright-automations 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations'
```

Expected: both local directories contain `.git`.

### Task 2: Migrate Finance Playwright Automation

**Files:**
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\finance-processing\...`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\registry\finance-weekly-export.yaml`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\README.md`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\realtime-processing\README.md`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\t1-processing\README.md`

- [ ] **Step 1: Copy existing finance package from the temporary repo**

Copy `F:\work\SpanAI-work\WorkSpace\span-business-automation\playwright\finance-processing` to `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\finance-processing`.

Expected: source package code, scripts, config, and tests are present.

- [ ] **Step 2: Add root documentation and placeholders**

Create root README that explains `packages/finance-processing`, `packages/realtime-processing`, `packages/t1-processing`, and `registry`.

Expected: users can tell finance is active and realtime/T-1 are reserved.

- [ ] **Step 3: Add finance registry YAML**

Create `registry/finance-weekly-export.yaml` with:

```yaml
id: finance-weekly-export
name: 财务周数据导出
category: finance
owner: 财务自动化
enabled: true
schedule:
  type: weekly
  day_of_week: monday
  time: "09:00"
runtime:
  type: conda
  env: qnh-playwright
working_directory: packages/finance-processing
command:
  - python
  - scripts/run_weekly_finance_exports.py
outputs:
  artifact_root: F:\work\SpanAI-work\WorkSpace\playwright\business-data-processing\finance-processing
retry:
  max_attempts: 1
  retry_interval_seconds: 300
```

Expected: platform can load this file as the first managed job.

- [ ] **Step 4: Run migrated finance tests**

Run:

```powershell
Set-Location 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\finance-processing'
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q
```

Expected: all existing finance tests pass.

- [ ] **Step 5: Commit and push migrated script repo**

Run:

```powershell
git add .
git commit -m "feat: migrate finance playwright automations"
git push -u origin main
```

Expected: `SpanAI-Automation/playwright-automations` contains the migrated finance package.

### Task 3: Build Automation Platform Core With Tests

**Files:**
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\registry.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\store.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\runner.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\tests\test_registry.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\tests\test_store.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\tests\test_runner.py`

- [ ] **Step 1: Write failing registry tests**

Test that YAML jobs load, required fields are validated, disabled jobs are preserved but visible, and relative working directories resolve against the script repo.

Run: `D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest tests/test_registry.py -q`

Expected before implementation: import or function failure.

- [ ] **Step 2: Implement registry loader**

Implement dataclasses for `AutomationJob`, `ScheduleConfig`, `RuntimeConfig`, `RetryConfig`, and `OutputConfig`, plus `load_registry(script_repo: Path) -> list[AutomationJob]`.

Expected after implementation: registry tests pass.

- [ ] **Step 3: Write failing store tests**

Test that SQLite schema initializes, runs can be created as `queued`, transitioned to `running`, completed as `success` or `failed`, and listed newest first.

Run: `D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest tests/test_store.py -q`

Expected before implementation: import or method failure.

- [ ] **Step 4: Implement SQLite run store**

Implement `RunStore` with `init_schema`, `create_run`, `mark_running`, `finish_run`, `list_runs`, `get_run`, and `list_runs_for_job`.

Expected after implementation: store tests pass.

- [ ] **Step 5: Write failing runner tests**

Use a temporary script repo with a small Python script that prints a manifest JSON. Test that the runner sets cwd, writes a log file, records status, and parses artifact paths from stdout.

Run: `D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest tests/test_runner.py -q`

Expected before implementation: runner failure.

- [ ] **Step 6: Implement job runner**

Implement `JobRunner.run_job(job: AutomationJob) -> int`. Use direct command execution for `runtime.type: local` in tests and `conda run -n <env> --no-capture-output` for `runtime.type: conda`.

Expected after implementation: runner tests pass.

### Task 4: Build FastAPI Web UI And Scheduler

**Files:**
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\settings.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\scheduler.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\web.py`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\templates\layout.html`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\templates\jobs.html`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\templates\job_detail.html`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\templates\run_detail.html`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\automation_platform\static\app.css`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\tests\test_web.py`

- [ ] **Step 1: Write failing web tests**

Test that `/jobs` lists the finance job, `/api/jobs` returns JSON, and `POST /api/jobs/{id}/run` creates a queued run using a fake runner.

Run: `D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest tests/test_web.py -q`

Expected before implementation: app factory failure.

- [ ] **Step 2: Implement app factory and pages**

Implement `create_app(settings: Settings | None = None, runner: JobRunner | None = None) -> FastAPI`.

Expected after implementation: web tests pass.

- [ ] **Step 3: Implement scheduler wiring**

Implement `configure_scheduler(app, jobs, runner)` with APScheduler weekly schedules. Keep scheduler start optional for tests.

Expected: platform can expose scheduled jobs without running them during unit tests.

### Task 5: Add Startup Scripts, Docs, And Verification

**Files:**
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\README.md`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\requirements.txt`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\scripts\run_server.ps1`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\scripts\run_tests.ps1`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\docs\superpowers\specs\2026-05-25-spanai-automation-platform-design.md`
- Create: `F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\docs\superpowers\plans\2026-05-25-spanai-automation-implementation.md`

- [ ] **Step 1: Add dependencies and scripts**

Add `requirements.txt` with FastAPI, uvicorn, Jinja2, PyYAML, APScheduler, pytest, and httpx.

Expected: a fresh environment can install platform dependencies.

- [ ] **Step 2: Add README**

Document local startup, expected script repo path, environment variables, and manual trigger flow.

Expected: user can start the platform without reading source files.

- [ ] **Step 3: Copy approved spec and implementation plan into platform docs**

Expected: design history is preserved in the official repo.

- [ ] **Step 4: Run all platform tests**

Run:

```powershell
Set-Location 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform'
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q
```

Expected: all platform tests pass.

- [ ] **Step 5: Smoke-test app import**

Run:

```powershell
D:\python\anaconda\envs\qnh-playwright\python.exe -c "from automation_platform.web import create_app; app = create_app(); print(app.title)"
```

Expected: prints the platform title.

- [ ] **Step 6: Commit and push platform repo**

Run:

```powershell
git add .
git commit -m "feat: add local automation platform"
git push -u origin main
```

Expected: `SpanAI-Automation/automation-platform` contains the working local platform.

### Task 6: Final Verification

**Files:**
- Verify GitHub repos and local working trees.

- [ ] **Step 1: Verify repository remotes**

Run:

```powershell
git -C 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations' remote -v
git -C 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform' remote -v
```

Expected: both remotes point to `https://github.com/SpanAI-Automation/...`.

- [ ] **Step 2: Verify both test suites**

Run:

```powershell
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\playwright-automations\packages\finance-processing\tests'
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q 'F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\automation-platform\tests'
```

Expected: both test suites pass.

- [ ] **Step 3: Verify GitHub visibility**

Run:

```powershell
gh repo view SpanAI-Automation/automation-platform --json name,visibility,url
gh repo view SpanAI-Automation/playwright-automations --json name,visibility,url
```

Expected: both repos are private and visible under `SpanAI-Automation`.

