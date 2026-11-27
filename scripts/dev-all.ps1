param(
  [switch] $DryRun,
  [switch] $NoModels
)

. "$PSScriptRoot\_common.ps1"

$apiScript = Join-Path $PSScriptRoot "dev-api.ps1"
$webScript = Join-Path $PSScriptRoot "dev-web.ps1"
$modelScript = Join-Path $PSScriptRoot "dev-model-server.ps1"

if (-not (Test-Path -LiteralPath $apiScript)) {
  throw "API startup script not found: $apiScript"
}

if (-not (Test-Path -LiteralPath $webScript)) {
  throw "Web startup script not found: $webScript"
}

$apiArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$apiScript`""
$webArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$webScript`""

if ($DryRun) {
  Write-Host "[dev-all] Project root: $Script:ProjectRoot"
  Write-Host "[dev-all] API server directory: $Script:ApiServerDir"
  Write-Host "[dev-all] Admin web directory: $Script:AdminWebDir"
  Write-Host "[dev-all] API command: powershell $apiArgs"
  Write-Host "[dev-all] Web command: powershell $webArgs"
  if (-not $NoModels) { Write-Host "[dev-all] Model commands: powershell -File $modelScript -Service zscore/at" }
  Write-Host "[dev-all] Dry run passed."
  return
}

$logDir = Join-Path $Script:ProjectRoot '.runtime-logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

Write-Host "[dev-all] Starting API server..."
Start-Process -FilePath "powershell" -ArgumentList $apiArgs -WorkingDirectory $Script:ProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'api-out.log') -RedirectStandardError (Join-Path $logDir 'api-error.log')

Start-Sleep -Seconds 3

Write-Host "[dev-all] Starting admin web..."
Start-Process -FilePath "powershell" -ArgumentList $webArgs -WorkingDirectory $Script:ProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'web-out.log') -RedirectStandardError (Join-Path $logDir 'web-error.log')

if (-not $NoModels) {
  $modelDir = Join-Path $Script:ProjectRoot 'apps\model-server'
  $python = Join-Path $modelDir '.venv\Scripts\python.exe'
  if (-not (Test-Path -LiteralPath $python)) { throw 'Create the model virtual environment with scripts/dev-model-server.ps1 first.' }
  foreach ($model in @(@{name='zscore';port=3000;target='service:TimeSeriesAnomalyService';serviceName='time-series-anomaly-verification'}, @{name='at';port=3001;target='anomaly_transformer_service:AnomalyTransformerAnomalyService';serviceName='anomaly-transformer-anomaly'})) {
    if (Get-NetTCPConnection -State Listen -LocalPort $model.port -ErrorAction SilentlyContinue) {
      try { $schema = Invoke-RestMethod -Uri "http://127.0.0.1:$($model.port)/schema.json" -TimeoutSec 3 }
      catch { throw "Port $($model.port) is occupied by a service that is not $($model.name)." }
      if ($schema.name -ne $model.serviceName) { throw "Port $($model.port) is occupied by $($schema.name), expected $($model.serviceName)." }
      Write-Host "[dev-all] $($model.name) model service already active on $($model.port)."
      continue
    }
    Start-Process -FilePath $python -ArgumentList @('-m', 'bentoml', 'serve', $model.target, '--host', '127.0.0.1', '--port', "$($model.port)", '--timeout', '300') -WorkingDirectory $modelDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "$($model.name).log") -RedirectStandardError (Join-Path $logDir "$($model.name)-error.log")
    Write-Host "[dev-all] Started $($model.name) model service on $($model.port)."
  }
}

Write-Host "[dev-all] Services launched. Logs: $logDir"
Write-Host "[dev-all] API health: http://localhost:8080/api/health"
Write-Host "[dev-all] Admin web: http://localhost:5173"
