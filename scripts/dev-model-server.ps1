param(
  [ValidateSet('zscore', 'at')]
  [string] $Service = 'zscore',
  [switch] $SkipInstall
)

$ErrorActionPreference = "Stop"

$modelServerDir = Join-Path $PSScriptRoot "..\apps\model-server"
$python = Join-Path $modelServerDir ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
  $bootstrap = Get-Command py.exe -ErrorAction SilentlyContinue
  if (-not $bootstrap) { $bootstrap = Get-Command python.exe -ErrorAction SilentlyContinue }
  if (-not $bootstrap) { throw 'Python 3 is required to create apps/model-server/.venv' }
  & $bootstrap.Source -m venv (Join-Path $modelServerDir ".venv")
  if ($LASTEXITCODE -ne 0) { throw 'Could not create model virtual environment' }
}

if (-not $SkipInstall) {
  & $python -m pip install -r (Join-Path $modelServerDir "requirements.txt")
  if ($LASTEXITCODE -ne 0) { throw 'Model dependencies failed to install' }
}

if ($Service -eq 'at') {
  $target = 'anomaly_transformer_service:AnomalyTransformerAnomalyService'
  $port = 3001
} else {
  $target = 'service:TimeSeriesAnomalyService'
  $port = 3000
}

Set-Location -LiteralPath $modelServerDir
& $python -m bentoml serve $target --host 127.0.0.1 --port $port --timeout 300
