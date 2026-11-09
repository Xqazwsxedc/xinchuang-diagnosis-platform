@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ================================================
echo Xinchuang Diagnosis Platform - Start All
echo ================================================
echo.

set "ENV_READY=0"
if exist "deploy\windows\.env" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$p = Join-Path (Get-Location) 'deploy\windows\.env'; $t = Get-Content -Raw $p; $db = [regex]::Match($t, '(?m)^DB_PASSWORD=(.*)$').Groups[1].Value.Trim(); $jwt = [regex]::Match($t, '(?m)^JWT_SECRET=(.*)$').Groups[1].Value.Trim(); if($db -and $db -notlike 'REPLACE_*' -and $jwt -and $jwt -notlike 'REPLACE_*'){exit 0}else{exit 1}"
  if not errorlevel 1 set "ENV_READY=1"
)

if "%ENV_READY%"=="0" (
  echo [INFO] Creating or repairing deploy\windows\.env...
  if not exist "deploy\windows\.env" copy /Y "deploy\windows\deployment.env.template" "deploy\windows\.env" >nul
  if errorlevel 1 (
    echo [ERROR] Could not create deploy\windows\.env.
    pause
    exit /b 1
  )
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$p = Join-Path (Get-Location) 'deploy\windows\.env'; $t = Get-Content -Raw $p; $db = [regex]::Match($t, '(?m)^DB_PASSWORD=(.*)$').Groups[1].Value.Trim(); if([string]::IsNullOrWhiteSpace($db) -or $db -like 'REPLACE_*'){ $db = Read-Host 'Please enter your MySQL password' }; if([string]::IsNullOrWhiteSpace($db) -or $db -like 'REPLACE_*'){ throw 'DB_PASSWORD cannot be empty' }; $jwt = [Convert]::ToBase64String((1..32 ^| ForEach-Object {[byte](Get-Random -Maximum 256)})); $t = [regex]::Replace($t, '(?m)^DB_PASSWORD=.*$', { 'DB_PASSWORD=' + $db }); $t = [regex]::Replace($t, '(?m)^JWT_SECRET=.*$', { 'JWT_SECRET=' + $jwt }); Set-Content -LiteralPath $p -Value $t -Encoding ascii"
  if errorlevel 1 (
    echo [ERROR] Could not write database configuration.
    pause
    exit /b 1
  )
  echo [PASS] Configuration created or repaired. It is ignored by Git.
  echo.
)

echo [1/3] Checking MySQL on 127.0.0.1:3306...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$client = New-Object System.Net.Sockets.TcpClient; try { $client.Connect('127.0.0.1',3306); exit 0 } catch { exit 1 } finally { $client.Dispose() }"
if errorlevel 1 (
  echo [ERROR] MySQL 127.0.0.1:3306 is unavailable.
  echo Start MySQL and run this file again.
  pause
  exit /b 1
)
echo [PASS] MySQL is reachable.
echo.

echo Creating database if needed...
python "%~dp0scripts\ensure-database.py"
if errorlevel 1 (
  echo [ERROR] Database initialization failed.
  echo Install pymysql with: python -m pip install pymysql
  echo Or create the database manually:
  echo   CREATE DATABASE xc_diagnosis DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  pause
  exit /b 1
)
echo.

echo [2/3] Starting Spring Boot API and Vue frontend...
start "Xinchuang API + Web" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\dev-all.ps1"

echo Waiting for API health endpoint...
set "API_READY=0"
for /L %%I in (1,1,30) do (
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "try { Invoke-WebRequest -UseBasicParsing 'http://localhost:8080/api/health' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
  if not errorlevel 1 (
    set "API_READY=1"
    goto :api_ready
  )
  timeout /t 2 /nobreak >nul
)

:api_ready
if "%API_READY%"=="0" (
  echo [ERROR] API did not become healthy within 60 seconds.
  echo Check the API PowerShell window for the real startup error.
  pause
  exit /b 1
)

echo [PASS] API health check passed.
echo.
echo [3/3] Opening admin web page...
start "" "http://localhost:5173"

if /I not "%~1"=="--without-qwen" (
  echo Starting local Qwen BentoML service...
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "if (Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
  if errorlevel 1 (
    echo Qwen service is already listening on port 3000.
  ) else (
    start "Qwen BentoML" powershell -NoExit -ExecutionPolicy Bypass -Command ^
      "$env:SQL_ENGINE_USE_LOCAL_MODEL='1'; $env:SQL_ENGINE_DISABLE_TORCHVISION='1'; Set-Location -LiteralPath '%~dp0apps\model-server'; python -m bentoml serve service:TimeSeriesAnomalyService --host 127.0.0.1 --port 3000"
  )
)

echo.
echo ================================================
echo [PASS] Platform startup completed.
echo API:  http://localhost:8080/api/health
echo Web:  http://localhost:5173
if /I not "%~1"=="--without-qwen" echo Qwen: http://localhost:3000
echo ================================================
pause
