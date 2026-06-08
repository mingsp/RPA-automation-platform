# SpanAI Automation Platform

Local-first automation management platform for SpanAI business scripts.

The first managed job is `finance-weekly-export` from the sibling repository `playwright-automations`.

Core platform docs:

- `DESIGN.md`: enterprise UI and product design source of truth.
- `docs/system-architecture.md`: current architecture overview.
- `docs/setup-and-operations.md`: detailed installation, dependency, startup, Chrome CDP, DingTalk, schedule, and troubleshooting guide.
- `docs/application-development-mechanism.md`: standard lifecycle for adding new automation applications, from Yingdao flow analysis to platform acceptance.
- `docs/yingdao-app-migration-development-guide.md`: 面向开发同事的影刀应用迁移操作机制，覆盖 Codex 协作、目录隔离、平台接入、验收和 GitHub 提交指令。
- `docs/automation-platform-v2-observability-design.md`: 自动化平台 V2 开发设计，重点解决 Playwright/Python 任务的流程可见、执行进度、截图证据、Worker 归属和长期维护问题。
- `docs/server-control-local-worker-deployment.md`: 服务器控制端 + 本机 Worker 两层部署说明，覆盖 release 升级、control-only、Worker 配置和验收标准。
- `docs/windows-exe-packaging.md`: Windows Worker/launcher packaging path for turning local executors into installable `.exe` or setup packages.
- `docs/git-github-manual.md`: Git 与 GitHub 手动操作完整手册，覆盖分支、拉取、PR、冲突和代码检查。
- `docs/enterprise-platform-blueprint.md`: target enterprise architecture, parallel execution, and async export roadmap.
- `docs/reference-architecture.md`: notes from Airflow, Temporal, Kestra, and n8n that inform the platform split.

## Local Layout

Recommended local workspace:

```text
<spanai-automation-workspace>\
  automation-platform\
  playwright-automations\
```

## Runtime

The platform supports two runtime modes:

- Local mode: the web platform and Playwright execution both run on the same Windows machine.
- Control-plane mode: the server hosts the management console, while a trusted Windows worker polls tasks and runs Playwright with its local logged-in Chrome profile.

Create local machine settings in your terminal before starting the platform:

```powershell
$env:SPANAI_PYTHON = "<path-to-qnh-playwright-python>"
$env:SPANAI_FINANCE_OUTPUT_DIR = "<finance-output-directory>"
```

Install platform-only dependencies:

```powershell
$env:SPANAI_PYTHON -m pip install -r requirements.txt
```

Install and build the React frontend:

```powershell
Set-Location frontend
npm install
npm run build
Set-Location ..
```

Start the local web app:

```powershell
.\scripts\run_server.ps1
```

Open:

```text
http://127.0.0.1:8000/
```

## Server Control Plane And Local Worker

On the server, set `SPANAI_CONTROL_ONLY=1`. In this mode, clicking run creates a queued task for workers and never launches Playwright on the server.

On a trusted Windows executor, configure the server URL and worker token in `.env.local.ps1`, then start the worker:

```powershell
$env:SPANAI_WORKER_SERVER_URL = "<automation-platform-server-url>"
$env:SPANAI_WORKER_ID = "<stable-worker-name>"
$env:SPANAI_WORKER_TOKEN = "<worker-token>"
.\scripts\run_worker.ps1
```

For a one-task smoke test:

```powershell
.\scripts\run_worker.ps1 -Once
```

The worker claims one queued task, runs it with the local registry and local Chrome login state, uploads logs/manifests/artifacts back to the server, and marks the server run as success or failed.

## Platform Surfaces

- `/`: React operations overview for automation count, running jobs, business directories, recent runs, and files.
- `/apps`: business automation catalog grouped as business directory, task group, and task. New finance, realtime, T-1, or non-Playwright automations appear here after adding a registry YAML file under `registry/**/*.yaml` in the script repository.
- `/runs`: execution history with status, timestamps, business period, logs, manifest, and artifacts.
- `/artifacts`: artifact center for generated files and DingTalk delivery outputs.
- `/settings`: delivery channels, browser login environment, and platform operating status.

## Automation Directory

Each registered automation should declare a business `category`, optional `folder`, and business-facing `description`. The platform turns these fields into the directory view, so future migrations can be added by extending the registry instead of redesigning the pages.

The platform recursively loads registry files from:

```text
registry/<domain>/<folder>/<task-id>.yaml
```

Current reserved directories:

- `finance`: finance bills, reconciliation, settlement, and file delivery.
- `realtime`: real-time operations data.
- `t1`: previous-business-day reports and review data.

## Delivery Routing

The platform supports task-level delivery routing. Each automation can declare a non-secret `delivery_target` id, while the real DingTalk app credentials and group identifiers live only in ignored local configuration:

```text
data/platform_config.json
.env.local.ps1
```

Use `/settings` to add or update delivery targets, bind a task to a target, save the dedicated automation browser environment, and clear local execution records.

## Environment Variables

- `SPANAI_PYTHON`: Python executable used by helper scripts. Use the Python inside `qnh-playwright` on local Windows machines.
- `SPANAI_FINANCE_OUTPUT_DIR`: local directory where finance export files should be written. Defaults to `packages\finance-processing\outputs` in `playwright-automations`.
- `SPANAI_SCRIPT_REPO`: path to `playwright-automations`. Defaults to the sibling repo.
- `SPANAI_PLATFORM_DATA_DIR`: platform SQLite and log directory. Defaults to `automation-platform\data`.
- `SPANAI_CONDA_EXE`: conda executable. Defaults to `conda`.
- `SPANAI_MAX_PARALLEL_RUNS`: max local worker slots for running jobs in parallel. Defaults to `2`.
- `SPANAI_START_SCHEDULER`: set to `1` to enable scheduler startup. It is disabled by default while finance scripts are still being verified manually.
- `SPANAI_CONTROL_ONLY`: set to `1` on the server control plane so jobs are dispatched to workers instead of executed on the server.
- `SPANAI_WORKER_SERVER_URL`: server URL used by the local worker.
- `SPANAI_WORKER_ID`: stable name for the local executor machine.
- `SPANAI_WORKER_TOKEN`: shared worker token. Keep this out of Git.
- `SPANAI_TIMEZONE`: defaults to `Asia/Shanghai`.
- `SPANAI_DOUYIN_GROUP_ID`: Douyin Laike merchant group id used by the finance export URL. Keep this out of Git.
- `SPANAI_DINGTALK_ENABLED`: set to `1` to enable DingTalk file delivery when all credentials are present.
- `SPANAI_DINGTALK_CLIENT_ID`: DingTalk internal app Client ID/AppKey.
- `SPANAI_DINGTALK_CLIENT_SECRET`: DingTalk internal app Client Secret/AppSecret. Keep this out of Git.
- `SPANAI_DINGTALK_CHAT_ID`: target group `chatId`. This is the current tested file-delivery mode.
- `SPANAI_DINGTALK_ROBOT_CODE`: enterprise robot code for the newer robot `sampleFile` mode.
- `SPANAI_DINGTALK_OPEN_CONVERSATION_ID`: target group conversation ID for the newer robot `sampleFile` mode.
- `SPANAI_SCHEDULE_MYSQL_ENABLED`: set to `1` to read the legacy Yingdao schedule table as an external schedule source.
- `SPANAI_SCHEDULE_MYSQL_HOST`: MySQL host for the legacy schedule table. Keep this out of Git when it is a real production host.
- `SPANAI_SCHEDULE_MYSQL_PORT`: MySQL port. Defaults to `3306`.
- `SPANAI_SCHEDULE_MYSQL_USER`: MySQL user for read-only schedule access.
- `SPANAI_SCHEDULE_MYSQL_PASSWORD`: MySQL password. Keep this out of Git.
- `SPANAI_SCHEDULE_MYSQL_DATABASE`: MySQL database name that contains the schedule table.
- `SPANAI_SCHEDULE_MYSQL_QUERY`: read-only SQL query that maps the legacy table to platform fields such as `external_task_id`, `task_name`, `schedule_type`, `time`, `enabled`, `owner`, and `machine`.

## DingTalk File Delivery

When DingTalk is configured, successful runs upload every generated artifact with DingTalk media upload and send each file to the target group. The platform supports the tested `chatId + media_id` path and the newer enterprise robot `sampleFile` path. If delivery fails, the run is marked failed so the business handoff does not silently miss a file.

Put real credentials in environment variables or an ignored local file such as `.env.local.ps1`; never commit secrets or group identifiers to GitHub.

## Legacy Schedule Table

V2 can display the original Yingdao schedule time stored in MySQL and compare it with the platform registry schedule. This is a read-only integration first: the platform shows whether a migrated task matches the historical schedule, but it does not automatically take over production timing until an administrator confirms the mapping.

The MySQL query should return stable aliases, for example:

```sql
SELECT
  id AS external_task_id,
  task_name,
  schedule_type,
  run_time AS time,
  enabled,
  owner,
  machine
FROM rpa_schedule_tasks
WHERE deleted = 0;
```

Real connection details belong in `.env.local.ps1`, server environment variables, or `runtime/local/`; do not commit them.

## Current Job

`finance-weekly-export` is registered in:

```text
..\playwright-automations\registry\finance\weekly-billing\finance-weekly-export.yaml
```

Nested business registries are also supported. For example, the QNH absence range export task lives under:

```text
..\playwright-automations\registry\t1\attendance\t1-qnh-absence-history-export.yaml
```

It runs:

```powershell
conda run -n qnh-playwright python scripts/run_weekly_finance_exports.py
```

from:

```text
..\playwright-automations\packages\finance-processing
```

The finance script exports the previous Monday-to-Sunday date range for Taobao Flash, JD Seconds, and Douyin Laike. Local output is controlled by:

```text
${SPANAI_FINANCE_OUTPUT_DIR}
```

The finance job declares resource locks for the shared Chrome profile, the three platform accounts, and the finance output directory. Other jobs can run in parallel on the same computer when their locks do not conflict.

## Tests

Run platform tests:

```powershell
.\scripts\run_tests.ps1
```

Run finance package tests:

```powershell
Set-Location ..\playwright-automations\packages\finance-processing
$env:SPANAI_PYTHON -m pytest -q
```
