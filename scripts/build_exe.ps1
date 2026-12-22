# Build the one-file Windows executable: dist\HomiTranslate.exe
# Requirements: Python 3.9+ on PATH. Creates an isolated build venv in %TEMP%
# (nothing is installed globally). PyInstaller is a build-time tool only.
# Note: keep "Continue" so stderr output from native commands (for example PyInstaller warnings
# or a broken `py` launcher entry) does not abort the script; exit codes are checked explicitly.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# Find a working Python 3.9+ interpreter. A stale `py` launcher entry can exist even when
# `py -3` fails, so every candidate is actually executed before it is used.
$PyCmd = $null
$PyPre = @()
foreach ($candidate in @(@("py", "-3"), @("python"), @("python3"))) {
    $exe = $candidate[0]
    $pre = @($candidate | Select-Object -Skip 1)
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    & $exe @pre --version *> $null
    if ($LASTEXITCODE -eq 0) { $PyCmd = $exe; $PyPre = $pre; break }
}
if (-not $PyCmd) {
    throw "Python 3.9+ was not found. Install it from https://www.python.org/downloads/windows/ with 'Add python.exe to PATH' checked."
}
Write-Host ("Using Python: {0} {1}" -f $PyCmd, ($PyPre -join " "))

$Venv = Join-Path $env:TEMP "homitranslate-build-venv"
$VenvPython = Join-Path $Venv "Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating build venv at $Venv ..."
    & $PyCmd @PyPre -m venv $Venv
    if (-not (Test-Path $VenvPython)) { throw "Could not create the build venv at $Venv" }
}

Write-Host "Installing/updating PyInstaller in the build venv ..."
& $VenvPython -m pip install --disable-pip-version-check --quiet --upgrade pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller in the build venv (internet access is needed for this build step)." }

Write-Host "Building HomiTranslate.exe ..."
& $VenvPython -m PyInstaller --noconfirm --clean HomiTranslate.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$Exe = Join-Path $Root "dist\HomiTranslate.exe"
if (-not (Test-Path $Exe)) { throw "Build failed: $Exe was not created" }
$Size = [math]::Round((Get-Item $Exe).Length / 1MB, 1)
Write-Host "Built: $Exe ($Size MB)"
Write-Host "Smoke test: run  $Exe --help"
