$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')
$LocalEnv = Join-Path $RepoRoot '.env.local.ps1'
if (Test-Path -LiteralPath $LocalEnv) {
    . $LocalEnv
}

function Resolve-PlatformPython {
    if ($env:SPANAI_PYTHON) {
        return $env:SPANAI_PYTHON
    }

    $Conda = if ($env:SPANAI_CONDA_EXE) { $env:SPANAI_CONDA_EXE } else { 'conda' }
    try {
        $Detected = & $Conda run -n qnh-playwright python -c "import sys; print(sys.executable)" 2>$null
        $Detected = ($Detected | Where-Object { $_ } | Select-Object -Last 1).Trim()
        if ($Detected -and (Test-Path -LiteralPath $Detected)) {
            return $Detected
        }
    }
    catch {
        # Fall back to PATH python below.
    }

    return 'python'
}

$Python = Resolve-PlatformPython

if (-not $env:SPANAI_SCRIPT_REPO) {
    $SiblingScriptRepo = Join-Path $RepoRoot '..\playwright-automations'
    $env:SPANAI_SCRIPT_REPO = (Resolve-Path -LiteralPath $SiblingScriptRepo).Path
}

if (-not $env:SPANAI_PLATFORM_DATA_DIR) {
    $env:SPANAI_PLATFORM_DATA_DIR = Join-Path $RepoRoot 'data'
}

& $Python -m uvicorn automation_platform.web:create_app --factory --host 127.0.0.1 --port 8000
