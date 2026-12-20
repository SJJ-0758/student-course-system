param(
    [int]$Port = 5055
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

# Prefer the project virtual environment; otherwise fall back to the bundled vendor dependencies.
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$usingVenv = Test-Path $venvPython
if (-not $usingVenv) {
    $pylibCandidates = @(
        (Join-Path $projectRoot "vendor\pylib"),
        (Join-Path (Split-Path -Parent $projectRoot) "work\pylib")
    ) | Where-Object { Test-Path $_ }
    if ($pylibCandidates) {
        $env:PYTHONPATH = (@($pylibCandidates) + @($projectRoot)) -join ";"
    }
}

$candidates = @(
    $env:SCS_PYTHON,
    $(if ($usingVenv) { $venvPython }),
    "C:\Users\26547\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe",
    "D:\pyth\python.exe",
    "python"
) | Where-Object { $_ }

$python = $null
foreach ($candidate in $candidates) {
    $command = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($command) {
        $python = $command.Source
        break
    }
}
if (-not $python) {
    throw "Python not found. Set SCS_PYTHON or install dependencies."
}

$env:SCS_PORT = "$Port"
Set-Location $projectRoot
Write-Output "Using Python: $python"
Write-Output "Starting student course system: http://127.0.0.1:$Port"
& $python run.py
