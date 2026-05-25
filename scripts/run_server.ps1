$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')
$DefaultPython = 'D:\python\anaconda\envs\qnh-playwright\python.exe'
$Python = if ($env:SPANAI_PYTHON) { $env:SPANAI_PYTHON } else { $DefaultPython }

if (-not $env:SPANAI_SCRIPT_REPO) {
    $SiblingScriptRepo = Join-Path $RepoRoot '..\playwright-automations'
    $env:SPANAI_SCRIPT_REPO = (Resolve-Path -LiteralPath $SiblingScriptRepo).Path
}

if (-not $env:SPANAI_PLATFORM_DATA_DIR) {
    $env:SPANAI_PLATFORM_DATA_DIR = Join-Path $RepoRoot 'data'
}

& $Python -m uvicorn automation_platform.web:create_app --factory --host 127.0.0.1 --port 8000

