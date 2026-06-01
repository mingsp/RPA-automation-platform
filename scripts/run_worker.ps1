param(
    [string]$ServerUrl,
    [string]$WorkerId,
    [switch]$Once
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')
$LocalEnv = Join-Path $RepoRoot '.env.local.ps1'
if (Test-Path -LiteralPath $LocalEnv) {
    . $LocalEnv
}

if (-not $ServerUrl) {
    $ServerUrl = $env:SPANAI_WORKER_SERVER_URL
}

if (-not $WorkerId) {
    $WorkerId = $env:SPANAI_WORKER_ID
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

if (-not $ServerUrl) {
    throw 'SPANAI_WORKER_SERVER_URL is required, for example http://192.168.100.200:2810'
}

if (-not $WorkerId) {
    $WorkerId = $env:COMPUTERNAME
}

if (-not $env:SPANAI_SCRIPT_REPO) {
    $SiblingScriptRepo = Join-Path $RepoRoot '..\playwright-automations'
    $env:SPANAI_SCRIPT_REPO = (Resolve-Path -LiteralPath $SiblingScriptRepo).Path
}

if (-not $env:SPANAI_PLATFORM_DATA_DIR) {
    $env:SPANAI_PLATFORM_DATA_DIR = Join-Path $RepoRoot 'data\worker'
}

$Python = Resolve-PlatformPython
$WorkerArgs = @(
    '-m', 'automation_platform.worker',
    '--server-url', $ServerUrl,
    '--worker-id', $WorkerId
)

if ($Once) {
    $WorkerArgs += '--once'
}

& $Python @WorkerArgs
