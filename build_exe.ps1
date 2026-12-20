<#
.SYNOPSIS
    Builds GADAgent-Gate Windows desktop executable (--onedir --noconsole) using PyInstaller.
.DESCRIPTION
    - Installs build-only dependencies (pyinstaller, pywebview) into a dedicated .build_venv
      so global Python remains untouched and web mode stays 100% stdlib-only.
    - Bundles sample_billing_repo (including its .git directory) and eval_faz2_report.json.
    - NEVER bundles .env or API keys; verifies zero .env files exist in dist\GADAgentGate.
#>

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$VenvDir = Join-Path $ProjectRoot ".build_venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$DistDir = Join-Path $ProjectRoot "dist\GADAgentGate"
$BuildDir = Join-Path $ProjectRoot "build"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[1/4] Creating dedicated build virtual environment (.build_venv)..."
    python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create .build_venv" }
}

Write-Host "[2/4] Installing build dependencies from requirements-build.txt..."
& $VenvPython -m pip install --upgrade pip --quiet
& $VenvPython -m pip install -r (Join-Path $ProjectRoot "requirements-build.txt") --quiet
if ($LASTEXITCODE -ne 0) { throw "Failed to install requirements-build.txt" }

Write-Host "[3/4] Running PyInstaller (--onedir --noconsole)..."
$PyInstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onedir",
    "--noconsole",
    "--name", "GADAgentGate",
    "--paths", $ProjectRoot,
    "--paths", (Join-Path $ProjectRoot "faz2"),
    "--hidden-import", "hitl_interface",
    "--hidden-import", "repo_preflight_pipeline",
    "--hidden-import", "git_ast_engine",
    "--hidden-import", "patent_scanner",
    "--hidden-import", "jev_harness",
    "--hidden-import", "triz_engine",
    "--add-data", "faz2\sample_billing_repo;sample_billing_repo"
)

$EvalReport = Join-Path $ProjectRoot "faz2\eval_faz2_report.json"
if (Test-Path $EvalReport) {
    $PyInstallerArgs += @("--add-data", "faz2\eval_faz2_report.json;.")
}

$ScenariosDir = Join-Path $ProjectRoot "senaryolar"
if (Test-Path $ScenariosDir) {
    $PyInstallerArgs += @("--add-data", "senaryolar;senaryolar")
}

$PyInstallerArgs += (Join-Path $ProjectRoot "desktop\launcher.py")

& $VenvPython @PyInstallerArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

Write-Host "[4/4] Verifying bundle security (.env exclusion) and sample_billing_repo\.git..."
$LeakedEnv = Get-ChildItem -Path $DistDir -Recurse -Force -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -eq ".env" -or $_.Name -like ".env.*" }
if ($LeakedEnv) {
    $LeakedEnv | Remove-Item -Force
    throw "SECURITY ABORT: .env file detected inside dist bundle and removed!"
}

$BundledGitHead = Join-Path $DistDir "_internal\sample_billing_repo\.git\HEAD"
if (-not (Test-Path $BundledGitHead)) {
    throw "BUILD WARNING: Bundled sample_billing_repo\.git\HEAD not found!"
}

$ExePath = Join-Path $DistDir "GADAgentGate.exe"
if (-not (Test-Path $ExePath)) {
    throw "Expected executable not found at $ExePath"
}

Write-Host "BUILD SUCCESS: $ExePath"
Write-Host "Verified: 0 .env files bundled, sample_billing_repo\.git intact."
