# SpanAI Automation Platform

Local-first automation management platform for SpanAI business scripts.

The first managed job is `finance-weekly-export` from the sibling repository `playwright-automations`.

## Local Layout

Recommended local workspace:

```text
F:\work\SpanAI-work\WorkSpace\SpanAI-Automation\
  automation-platform\
  playwright-automations\
```

## Runtime

The platform currently runs on the local Windows machine and uses the existing `qnh-playwright` conda environment.

Install platform-only dependencies:

```powershell
D:\python\anaconda\envs\qnh-playwright\python.exe -m pip install -r requirements.txt
```

Start the local web app:

```powershell
.\scripts\run_server.ps1
```

Open:

```text
http://127.0.0.1:8000/jobs
```

## Environment Variables

- `SPANAI_SCRIPT_REPO`: path to `playwright-automations`. Defaults to the sibling repo.
- `SPANAI_PLATFORM_DATA_DIR`: platform SQLite and log directory. Defaults to `automation-platform\data`.
- `SPANAI_CONDA_EXE`: conda executable. Defaults to `conda`.
- `SPANAI_START_SCHEDULER`: set to `1` to enable scheduler startup. It is disabled by default while finance scripts are still being verified manually.
- `SPANAI_TIMEZONE`: defaults to `Asia/Shanghai`.

## Current Job

`finance-weekly-export` is registered in:

```text
..\playwright-automations\registry\finance-weekly-export.yaml
```

It runs:

```powershell
conda run -n qnh-playwright --no-capture-output python scripts/run_weekly_finance_exports.py
```

from:

```text
..\playwright-automations\packages\finance-processing
```

The finance script exports the previous Monday-to-Sunday date range for Taobao Flash, JD Seconds, and Douyin Laike. Local output remains under:

```text
F:\work\SpanAI-work\WorkSpace\playwright\business-data-processing\finance-processing
```

## Tests

Run platform tests:

```powershell
.\scripts\run_tests.ps1
```

Run finance package tests:

```powershell
Set-Location ..\playwright-automations\packages\finance-processing
D:\python\anaconda\envs\qnh-playwright\python.exe -m pytest -q
```
