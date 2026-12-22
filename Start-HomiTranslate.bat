@echo off
setlocal
cd /d "%~dp0"
title HomiTranslate Studio

rem Double-click launcher for the source version. Works from any folder.
rem Prefer the standalone dist\HomiTranslate.exe or the Release exe if you do not have Python.

set "PY_CMD="
py -3 --version >nul 2>nul
if not errorlevel 1 set "PY_CMD=py -3"
if not defined PY_CMD (
  python --version >nul 2>nul
  if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
  echo.
  echo ============================================================
  echo  Python 3.9 or newer was not found on this computer.
  echo ============================================================
  echo.
  echo Install Python from:  https://www.python.org/downloads/windows/
  echo IMPORTANT: check "Add python.exe to PATH" during installation.
  echo.
  echo Or download the ready-made HomiTranslate.exe from:
  echo   https://github.com/amir2139/HomiTranslate/releases/latest
  echo.
  echo Full guide (Persian): docs\RUNNING_GUIDE.md
  echo.
  pause
  exit /b 1
)

echo Starting HomiTranslate Studio ...
echo Keep this window open while using the app. Press Ctrl+C or close it to stop.
echo.
%PY_CMD% homitranslate.py serve %*
if errorlevel 1 (
  echo.
  echo The program exited with an error. Read the message above.
  echo See docs\RUNNING_GUIDE.md for common fixes.
  pause
)
endlocal
