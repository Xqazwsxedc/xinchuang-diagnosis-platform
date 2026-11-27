@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "START_FLAGS="
if /I "%~1"=="--without-qwen" set "START_FLAGS=%START_FLAGS% -WithoutQwen"
if /I "%~2"=="--without-qwen" set "START_FLAGS=%START_FLAGS% -WithoutQwen"
if /I "%~1"=="--no-browser" set "START_FLAGS=%START_FLAGS% -NoBrowser"
if /I "%~2"=="--no-browser" set "START_FLAGS=%START_FLAGS% -NoBrowser"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-all.ps1" %START_FLAGS%

if errorlevel 1 (
  echo.
  echo [ERROR] Startup failed. Check the message above and .runtime-logs.
  pause
  exit /b 1
)

echo.
echo [PASS] Platform is ready.
pause
