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

# Stop running GADAgentGate.exe if open so DLLs in dist\GADAgentGate are unlocked
Stop-Process -Name "GADAgentGate" -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 600
if (Test-Path $DistDir) {
    attrib -R "$DistDir\*" /S /D 2>$null
    Remove-Item -Recurse -Force $DistDir -ErrorAction SilentlyContinue
}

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

$PatentCache = Join-Path $ProjectRoot "faz2\.patent_cache.json"
if (Test-Path $PatentCache) {
    $PyInstallerArgs += @("--add-data", "faz2\.patent_cache.json;faz2")
}

$ScenariosDir = Join-Path $ProjectRoot "senaryolar"
if (Test-Path $ScenariosDir) {
    $PyInstallerArgs += @("--add-data", "senaryolar;senaryolar")
}

$PyInstallerArgs += (Join-Path $ProjectRoot "desktop\launcher.py")

& $VenvPython @PyInstallerArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

$EnvExample = Join-Path $ProjectRoot ".env.example"
if (Test-Path $EnvExample) {
    Copy-Item $EnvExample (Join-Path $DistDir ".env.example") -Force
}

Write-Host "[4/4] Verifying bundle security (.env exclusion) and sample_billing_repo\.git..."
$LeakedEnv = Get-ChildItem -Path $DistDir -Recurse -Force -File -ErrorAction SilentlyContinue |
    Where-Object { ($_.Name -eq ".env" -or $_.Name -like ".env.*") -and ($_.Name -ne ".env.example") }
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

Write-Host "[5/6] Packaging GADAgentGate_Portable.zip (preserving hidden .git directories, 0 .env)..."
$PortableZip = Join-Path $ProjectRoot "dist\GADAgentGate_Portable.zip"
& $VenvPython -c @"
import os, zipfile
from pathlib import Path
src = Path(r'$DistDir')
zout = Path(r'$PortableZip')
if zout.exists():
    zout.unlink()
git_heads = 0
with zipfile.ZipFile(zout, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for root, dirs, files in os.walk(src):
        for fn in files:
            if fn == '.env' or (fn.startswith('.env.') and fn != '.env.example'):
                raise RuntimeError(f'SECURITY ABORT: {fn} found!')
            full = Path(root) / fn
            rel = full.relative_to(src)
            if rel.as_posix().endswith('.git/HEAD'):
                git_heads += 1
            zf.write(full, rel.as_posix())
assert git_heads >= 1, 'No .git/HEAD found in portable zip!'
print(f'PORTABLE_ZIP_OK: {zout} ({zout.stat().st_size / (1024*1024):.1f} MB, git_repos={git_heads})')
"@
if ($LASTEXITCODE -ne 0) { throw "Portable ZIP creation failed" }

Write-Host "[6/6] Building single-file Windows installer GADAgentGate_Setup.exe..."
& $VenvPython -m PyInstaller --noconfirm --clean --onefile --noconsole `
    --name "GADAgentGate_Setup" `
    --add-data "$PortableZip;." `
    (Join-Path $ProjectRoot "desktop\installer_wizard.py")
if ($LASTEXITCODE -ne 0) { throw "Setup EXE build failed" }

if (Test-Path $BuildDir) {
    attrib -R "$BuildDir\*" /S /D 2>$null
    Remove-Item -Recurse -Force $BuildDir -ErrorAction SilentlyContinue
}

$SetupExe = Join-Path $ProjectRoot "dist\GADAgentGate_Setup.exe"
Write-Host "INSTALLER READY: $SetupExe"
