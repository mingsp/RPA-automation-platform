# Setup And Operations

This document is the operator-facing setup guide for `codewith1024/RPA-automation-platform` and the sibling script repository `codewith1024/RPA-playwright-automations`.

The current production workflow is `finance-weekly-export`: every Monday it exports the previous Monday-to-Sunday finance files from Taobao Flash, JD Seconds, and Douyin Laike, then pushes the final files through DingTalk when delivery credentials are configured.

## 1. Prerequisites

- Windows 10 or Windows 11.
- Git.
- GitHub access to the `codewith1024` organization.
- Anaconda or Miniconda.
- Google Chrome.
- DingTalk internal app credentials if file push is enabled.
- Merchant backend accounts already logged in inside the Chrome profile used by automation.

The current shared Python environment is:

```powershell
conda activate qnh-playwright
```

## 2. Clone Repositories

Use the same parent directory for both repositories:

```powershell
$env:SPANAI_HOME = "<spanai-automation-workspace>"
New-Item -ItemType Directory -Force $env:SPANAI_HOME
Set-Location $env:SPANAI_HOME

gh repo clone codewith1024/RPA-automation-platform automation-platform
gh repo clone codewith1024/RPA-playwright-automations playwright-automations
```

If GitHub CLI is not available, clone with HTTPS:

```powershell
git clone https://github.com/codewith1024/RPA-automation-platform.git automation-platform
git clone https://github.com/codewith1024/RPA-playwright-automations.git playwright-automations
```

## 3. Install Dependencies

Activate the conda environment:

```powershell
conda activate qnh-playwright
```

Install platform dependencies:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "automation-platform")
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Install finance automation dependencies:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "playwright-automations\packages\finance-processing")
python -m pip install -r requirements.txt
```

Install T-1 automation dependencies when running QNH absence range exports:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "playwright-automations\packages\t1-processing")
python -m pip install -r requirements.txt
```

## 4. Configure Local Environment

Create a local file that is not committed to Git:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "automation-platform")
Copy-Item .\env.example.ps1 .\.env.local.ps1
```

Edit `.env.local.ps1`:

```powershell
$env:SPANAI_PYTHON = "<absolute-path-to-qnh-playwright-python.exe>"
$env:SPANAI_SCRIPT_REPO = Join-Path $env:SPANAI_HOME "playwright-automations"
$env:SPANAI_FINANCE_OUTPUT_DIR = Join-Path $env:SPANAI_HOME "finance-outputs"
$env:SPANAI_CDP_ENDPOINT = "http://127.0.0.1:9224"
$env:SPANAI_MAX_PARALLEL_RUNS = "2"
$env:SPANAI_START_SCHEDULER = "0"
$env:SPANAI_DOUYIN_GROUP_ID = "<douyin-laike-group-id>"

$env:SPANAI_DINGTALK_ENABLED = "1"
$env:SPANAI_DINGTALK_CLIENT_ID = "<dingtalk-client-id>"
$env:SPANAI_DINGTALK_CLIENT_SECRET = "<dingtalk-client-secret>"
$env:SPANAI_DINGTALK_CHAT_ID = "<target-group-chat-id>"
```

Keep DingTalk secrets and group identifiers only in `.env.local.ps1` or machine-level environment variables. Do not commit them.

For `t1-qnh-absence-history-export`, configure the QNH token skill and absence import database through local environment variables only:

```powershell
$env:QNH_ET_DB_HOST = "<qnh-cookie-db-host>"
$env:QNH_ET_DB_USER = "<qnh-cookie-db-user>"
$env:QNH_ET_DB_PASSWORD = "<qnh-cookie-db-password>"
$env:QNH_ET_DB_NAME = "<qnh-cookie-db-name>"
$env:QNH_ET_PLATFORM = "牵牛花"
$env:QNH_ET_ACCOUNT = "<qnh-account>"
$env:QNH_ET_TOKEN_SKILL_PATH = "<spanai-automation-workspace>\playwright-automations\skills\qnh-et-token"

$env:QNH_ABSENCE_DB_HOST = "<qnh-business-db-host>"
$env:QNH_ABSENCE_DB_USER = "<qnh-business-db-user>"
$env:QNH_ABSENCE_DB_PASSWORD = "<qnh-business-db-password>"
$env:QNH_ABSENCE_DB_NAME = "<qnh-business-db-name>"
$env:QNH_ABSENCE_DOWNLOAD_DIR = "<qnh-absence-download-directory>"
$env:QNH_MTGSIG_URL = "<qnh-mtgsig-url>"
```

To find the Python path for the conda environment:

```powershell
conda run -n qnh-playwright python -c "import sys; print(sys.executable)"
```

## 5. Browser Login Environment

Finance automation uses a dedicated logged-in Chrome profile. When a task starts, the finance runner checks the browser automation endpoint first. If it is not available, it starts Chrome automatically with the dedicated automation profile and then continues the collection.

For script debugging, you can still start a reusable automation profile manually:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "playwright-automations\packages\finance-processing")
.\scripts\launch_chrome_cdp.ps1
```

If this opens a new Chrome profile, log in once to:

- Taobao Flash merchant backend.
- JD Seconds merchant backend.
- Douyin Laike merchant backend.

The login state remains in that local Chrome profile unless the profile is deleted or the platform forces a logout.

If a Chrome window is already using the same automation profile and the automation endpoint cannot be opened, close that Chrome window and run the task again.

Optional local overrides can be placed in `.env.local.ps1`:

```powershell
$env:SPANAI_CHROME_EXECUTABLE = "<path-to-chrome.exe>"
$env:SPANAI_CHROME_USER_DATA_DIR = "<dedicated-automation-chrome-profile-dir>"
```

## 6. Start The Platform

In a new PowerShell session:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "automation-platform")
. .\.env.local.ps1
.\scripts\run_server.ps1
```

Open:

```text
http://127.0.0.1:8000/dashboard
```

Useful pages:

- `/dashboard`: operational overview.
- `/jobs`: job catalog.
- `/runs`: run history.
- `/environment`: Chrome CDP, conda, output path, and worker checks.
- `/artifacts`: generated files and delivery outputs.

## 7. Run Finance Export

From the web UI:

1. Open `/jobs`.
2. Open `finance-weekly-export`.
3. Click the run action.
4. Watch the run in `/runs`.

From PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/jobs/finance-weekly-export/run
```

The script always uses the previous complete Monday-to-Sunday week unless an explicit `--week-start` is passed to the finance script. For example, a manual run on Wednesday 2026-05-27 still exports 2026-05-18 to 2026-05-24.

Final files are generated under:

```text
%SPANAI_FINANCE_OUTPUT_DIR%\exports\<week-start>_<week-end>
```

When DingTalk is configured, the platform pushes the three final files to the configured group after the run succeeds. The current verified file-delivery path is `SPANAI_DINGTALK_CHAT_ID` plus DingTalk media upload. The enterprise robot path should be enabled only after the application robot code and target group binding are verified.

## 8. Enable Monday Schedule

The finance job registry is in:

```text
..\playwright-automations\registry\finance\weekly-billing\finance-weekly-export.yaml
```

The QNH absence range export registry is nested by business directory:

```text
..\playwright-automations\registry\t1\attendance\t1-qnh-absence-history-export.yaml
```

Current schedule:

```yaml
schedule:
  type: weekly
  day_of_week: monday
  time: "09:00"
```

To enable scheduler startup:

```powershell
$env:SPANAI_START_SCHEDULER = "1"
.\scripts\run_server.ps1
```

The platform timezone defaults to `Asia/Shanghai`.

## 9. Run Tests

Platform tests:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "automation-platform")
. .\.env.local.ps1
.\scripts\run_tests.ps1
```

Finance package tests:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "playwright-automations\packages\finance-processing")
conda activate qnh-playwright
python -m pytest -q
```

## 10. Update Code

Pull both repositories before operating:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "automation-platform")
git pull

Set-Location (Join-Path $env:SPANAI_HOME "playwright-automations")
git pull
```

Reinstall dependencies after `requirements.txt` changes:

```powershell
Set-Location (Join-Path $env:SPANAI_HOME "automation-platform")
python -m pip install -r requirements.txt

Set-Location (Join-Path $env:SPANAI_HOME "playwright-automations\packages\finance-processing")
python -m pip install -r requirements.txt
```

## 11. Troubleshooting

- Browser connection fails: close Chrome windows that use the same automation profile, then rerun the task.
- Merchant page asks for login: open the automation Chrome profile and log in again.
- DingTalk push fails: verify `SPANAI_DINGTALK_CLIENT_ID`, `SPANAI_DINGTALK_CLIENT_SECRET`, and `SPANAI_DINGTALK_CHAT_ID` first. If the robot API reports `invalid.openConversationId` or `robot 不存在`, switch to the tested `chatId` path or re-check the application robot binding before retrying.
- Douyin says too many pending files: the script now clears old export records before exporting; rerun after the cleanup step finishes.
- Parallel jobs block each other: check resource locks in each registry YAML. Jobs sharing the same Chrome profile or account intentionally run one at a time.
- Output directory permission fails: create the directory manually and confirm the current Windows user can write to it.
