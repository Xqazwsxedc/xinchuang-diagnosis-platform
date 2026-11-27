# Build the API first with Maven verify. Keeps the 3000 service and Vite running.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\_common.ps1"
Import-LocalRuntimeEnvironment
Initialize-JavaMavenEnv
$modelRoot = Join-Path $Script:ProjectRoot 'apps\model-server'
$python = Join-Path $modelRoot '.venv\Scripts\python.exe'
$jar = Join-Path $Script:ApiServerDir 'target\diagnosis-platform-0.0.1-SNAPSHOT.jar'
$logRoot = Join-Path $Script:ProjectRoot '.runtime-logs'
if (-not (Test-Path -LiteralPath $jar)) { throw 'Run Maven verify before restarting.' }
& $python (Join-Path $PSScriptRoot 'verify_at_assets.py')
if ($LASTEXITCODE -ne 0) { throw 'AT delivery asset verification failed.' }

$apiListener = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($apiListener) {
    $apiProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($apiListener.OwningProcess)"
    if ($apiProcess.Name -ne 'java.exe' -or $apiProcess.CommandLine -notmatch 'DiagnosisPlatformApplication|diagnosis-platform.*\.jar') {
        throw 'Port 8080 belongs to an unrelated process; nothing was stopped.'
    }
}
$atProcesses = @(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq 'python.exe' -and $_.CommandLine -match 'anomaly_transformer_service:AnomalyTransformerAnomalyService'
})
$atListener = Get-NetTCPConnection -LocalPort 3001 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($atListener -and $atListener.OwningProcess -notin $atProcesses.ProcessId) {
    throw 'Port 3001 belongs to an unrelated process; nothing was stopped.'
}
if ($apiListener) { Stop-Process -Id $apiListener.OwningProcess -Force }
if ($atProcesses.Count) { Stop-Process -Id $atProcesses.ProcessId -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$env:SERVER_PORT = '8080'
$env:BOOTSTRAP_ADMIN_ENABLED = 'false'
$api = Start-Process -FilePath (Join-Path $env:JAVA_HOME 'bin\java.exe') -ArgumentList @('-jar', ('"{0}"' -f $jar)) -WorkingDirectory $Script:ApiServerDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logRoot "at-api-$stamp.log") -RedirectStandardError (Join-Path $logRoot "at-api-$stamp-error.log") -PassThru
$at = Start-Process -FilePath $python -ArgumentList @('-m','bentoml','serve','anomaly_transformer_service:AnomalyTransformerAnomalyService','--host','127.0.0.1','--port','3001','--timeout','300') -WorkingDirectory $modelRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logRoot "at-model-$stamp.log") -RedirectStandardError (Join-Path $logRoot "at-model-$stamp-error.log") -PassThru
Write-Host "API process=$($api.Id); AT supervisor=$($at.Id). Logs: $logRoot"
