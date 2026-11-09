@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"
set "FAILED=0"

echo ================================================
echo Xinchuang SQL Optimization Verification
echo Project: %CD%
echo ================================================
echo.

if not exist "apps\api-server\pom.xml" (
  echo [ERROR] apps\api-server\pom.xml not found.
  exit /b 1
)
if not exist "apps\admin-web\package.json" (
  echo [ERROR] apps\admin-web\package.json not found.
  exit /b 1
)
if not exist "apps\model-server\service.py" (
  echo [ERROR] apps\model-server\service.py not found.
  exit /b 1
)

call :run_backend
call :run_frontend
call :run_model_server
call :run_git_check

echo.
echo ================================================
if "%FAILED%"=="0" (
  echo [PASS] All verification steps passed.
  echo You can now send the result to Codex for final Git push.
  exit /b 0
) else (
  echo [FAIL] One or more verification steps failed.
  echo Review the output above and send it to Codex.
  exit /b 1
)

:run_backend
echo [1/4] Running backend Maven verification...
pushd "apps\api-server"
call mvn -q verify
if errorlevel 1 (
  echo [FAIL] Backend Maven verification failed.
  set "FAILED=1"
) else (
  echo [PASS] Backend Maven verification passed.
)
popd
echo.
exit /b 0

:run_frontend
echo [2/4] Running frontend production build...
pushd "apps\admin-web"
if not exist "node_modules" (
  echo [WARN] node_modules is missing. Run npm install first, then rerun this file.
  echo [FAIL] Frontend build skipped.
  set "FAILED=1"
) else (
  call npm run build
  if errorlevel 1 (
    echo [FAIL] Frontend build failed.
    set "FAILED=1"
  ) else (
    echo [PASS] Frontend build passed.
  )
)
popd
echo.
exit /b 0

:run_model_server
echo [3/4] Running Python model-server tests...
pushd "apps\model-server"
python -m unittest discover -s tests -v
if errorlevel 1 (
  echo [FAIL] Python model-server tests failed.
  set "FAILED=1"
) else (
  echo [PASS] Python model-server tests passed.
)
python -c "import service; print(service.TimeSeriesAnomalyService.name)"
if errorlevel 1 (
  echo [FAIL] BentoML service import failed.
  set "FAILED=1"
) else (
  echo [PASS] BentoML service import passed.
)
popd
echo.
exit /b 0

:run_git_check
echo [4/4] Checking Git whitespace errors...
git diff --check
if errorlevel 1 (
  echo [FAIL] Git diff check failed.
  set "FAILED=1"
) else (
  echo [PASS] Git diff check passed.
)
echo.
exit /b 0
