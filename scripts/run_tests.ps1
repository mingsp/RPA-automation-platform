$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')
$DefaultPython = 'python'
$Python = if ($env:SPANAI_PYTHON) { $env:SPANAI_PYTHON } else { $DefaultPython }

Set-Location $RepoRoot
& $Python -m pytest -q
