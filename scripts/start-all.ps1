param(
  [switch] $WithoutQwen,
  [switch] $NoBrowser
)

. "$PSScriptRoot\_common.ps1"

function Test-LocalPort {
  param([int] $Port)
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $result = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
    if (-not $result.AsyncWaitHandle.WaitOne(1000)) { return $false }
    $client.EndConnect($result)
    return $true
  } catch {
    return $false
  } finally {
    $client.Dispose()
  }
}

function Test-HttpReady {
  param([string] $Url, [string] $ServiceName)
  try {
    $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
    if ($response.StatusCode -ne 200) { return $false }
    if ($ServiceName) {
      $schema = $response.Content | ConvertFrom-Json
      return $schema.name -eq $ServiceName
    }
    return $true
  } catch {
    return $false
  }
}

function Wait-HttpReady {
  param([string] $Name, [string] $Url, [string] $ServiceName, [int] $TimeoutSeconds,
        [System.Diagnostics.Process] $StartedProcess, [string] $LogName)
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  do {
    if (Test-HttpReady -Url $Url -ServiceName $ServiceName) {
      Write-Host "[PASS] $Name is ready: $Url"
      return
    }
    if ($StartedProcess.HasExited) {
      $errorLog = Join-Path $logDir "$LogName-error.log"
      $outputLog = Join-Path $logDir "$LogName.log"
      $diagnostic = @((Get-Content -LiteralPath $errorLog -Tail 8 -ErrorAction SilentlyContinue),
        (Get-Content -LiteralPath $outputLog -Tail 8 -ErrorAction SilentlyContinue)) -join "`n"
      throw "$Name stopped during startup. $diagnostic"
    }
    Start-Sleep -Seconds 2
  } while ((Get-Date) -lt $deadline)
  throw "$Name did not become ready at $Url. See .runtime-logs for the startup error."
}

function Start-MissingService {
  param(
    [string] $Name, [int] $Port, [string] $Url, [string] $ServiceName,
    [string] $Executable, [string] $Arguments, [string] $WorkingDirectory,
    [string] $LogName, [int] $TimeoutSeconds
  )
  if (Test-HttpReady -Url $Url -ServiceName $ServiceName) {
    Write-Host "[PASS] $Name is already running."
    return
  }
  if (Test-LocalPort -Port $Port) {
    throw "Port $Port is occupied, but $Name is not healthy. Check the process using that port."
  }
  Write-Host "[INFO] Starting $Name..."
  $started = Start-Process -FilePath $Executable -ArgumentList $Arguments -WorkingDirectory $WorkingDirectory `
    -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir "$LogName.log") `
    -RedirectStandardError (Join-Path $logDir "$LogName-error.log") -PassThru
  Wait-HttpReady -Name $Name -Url $Url -ServiceName $ServiceName -TimeoutSeconds $TimeoutSeconds `
    -StartedProcess $started -LogName $LogName
}

$logDir = Join-Path $Script:ProjectRoot '.runtime-logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$envFile = Join-Path $Script:ProjectRoot 'deploy\windows\.env'
if (-not (Test-Path -LiteralPath $envFile)) {
  $template = Join-Path $Script:ProjectRoot 'deploy\windows\deployment.env.template'
  Copy-Item -LiteralPath $template -Destination $envFile
  Write-Host '[INFO] Created deploy\windows\.env from the template.'
}
$envText = Get-Content -LiteralPath $envFile -Raw -Encoding UTF8
$envChanged = $false
$dbPassword = [regex]::Match($envText, '(?m)^DB_PASSWORD=(.*)$').Groups[1].Value.Trim()
if (-not $dbPassword -or $dbPassword.StartsWith('REPLACE_')) {
  $dbPassword = Read-Host 'Enter the local MySQL password'
  if (-not $dbPassword -or $dbPassword.StartsWith('REPLACE_')) { throw 'DB_PASSWORD is required in deploy\windows\.env.' }
  $envText = [regex]::Replace($envText, '(?m)^DB_PASSWORD=.*$', { param($match) 'DB_PASSWORD=' + $dbPassword })
  $envChanged = $true
}
$jwt = [regex]::Match($envText, '(?m)^JWT_SECRET=(.*)$').Groups[1].Value.Trim()
if (-not $jwt -or $jwt.StartsWith('REPLACE_')) {
  $bytes = New-Object byte[] 32
  $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $random.GetBytes($bytes) } finally { $random.Dispose() }
  $jwt = [Convert]::ToBase64String($bytes)
  $envText = [regex]::Replace($envText, '(?m)^JWT_SECRET=.*$', { param($match) 'JWT_SECRET=' + $jwt })
  $envChanged = $true
}
if ($envChanged) {
  [System.IO.File]::WriteAllText($envFile, $envText, (New-Object System.Text.UTF8Encoding $false))
}

if (-not (Test-LocalPort -Port 3306)) { throw 'MySQL is not listening on 127.0.0.1:3306. Start MySQL80 first.' }
Write-Host '[PASS] MySQL is reachable.'

$modelDir = Join-Path $Script:ProjectRoot 'apps\model-server'
$modelPython = Join-Path $modelDir '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $modelPython)) {
  throw 'The model virtual environment is missing. Run scripts\dev-model-server.ps1 once to install it.'
}
& $modelPython (Join-Path $PSScriptRoot 'ensure-database.py')
if ($LASTEXITCODE -ne 0) { throw 'Database initialization failed.' }

Initialize-JavaMavenEnv
$maven = Get-MavenCommand
if (-not (Get-Command $maven -ErrorAction SilentlyContinue)) { throw 'Maven is not available.' }
if (-not (Get-Command 'java.exe' -ErrorAction SilentlyContinue)) { throw 'Java 17 is not available.' }
Initialize-NodePnpmEnv
if (-not (Get-Command 'node.exe' -ErrorAction SilentlyContinue)) { throw 'Node.js is not available.' }
$vite = Join-Path $Script:AdminWebDir 'node_modules\vite\bin\vite.js'
if (-not (Test-Path -LiteralPath $vite)) { throw 'Frontend dependencies are missing. Run pnpm install in apps\admin-web.' }

$apiScript = Join-Path $PSScriptRoot 'dev-api.ps1'
$webScript = Join-Path $PSScriptRoot 'dev-web.ps1'
Start-MissingService -Name 'API' -Port 8080 -Url 'http://127.0.0.1:8080/api/health' `
  -Executable 'powershell.exe' -Arguments "-NoProfile -ExecutionPolicy Bypass -File `"$apiScript`"" `
  -WorkingDirectory $Script:ProjectRoot -LogName 'api' -TimeoutSeconds 90
Start-MissingService -Name 'Web' -Port 5173 -Url 'http://127.0.0.1:5173/' `
  -Executable 'powershell.exe' -Arguments "-NoProfile -ExecutionPolicy Bypass -File `"$webScript`"" `
  -WorkingDirectory $Script:ProjectRoot -LogName 'web' -TimeoutSeconds 45

if (-not $WithoutQwen) {
  Start-MissingService -Name 'Z-Score / SQL model' -Port 3000 -Url 'http://127.0.0.1:3000/schema.json' `
    -ServiceName 'time-series-anomaly-verification' -Executable $modelPython `
    -Arguments '-m bentoml serve service:TimeSeriesAnomalyService --host 127.0.0.1 --port 3000 --timeout 300' `
    -WorkingDirectory $modelDir -LogName 'zscore' -TimeoutSeconds 90
}
Start-MissingService -Name 'AT model' -Port 3001 -Url 'http://127.0.0.1:3001/schema.json' `
  -ServiceName 'anomaly-transformer-anomaly' -Executable $modelPython `
  -Arguments '-m bentoml serve anomaly_transformer_service:AnomalyTransformerAnomalyService --host 127.0.0.1 --port 3001 --timeout 300' `
  -WorkingDirectory $modelDir -LogName 'at' -TimeoutSeconds 90

Write-Host '[PASS] Platform startup completed: http://127.0.0.1:5173/'
if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173/' }
