param(
  [switch] $WithoutQwen,
  [switch] $NoBrowser
)

. "$PSScriptRoot\_common.ps1"

function Test-TcpPort {
  param([int] $Port, [string] $Address = '127.0.0.1')
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $result = $client.BeginConnect($Address, $Port, $null, $null)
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
  if (Test-TcpPort -Port $Port) {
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

Import-LocalRuntimeEnvironment -Names @('DB_HOST', 'DB_PORT', 'LOCAL_MARIADB_HOME')
$dbAddress = '127.0.0.1'
if ($env:DB_HOST) { $dbAddress = $env:DB_HOST }
$dbPort = 3306
if ($env:DB_PORT -and (-not [int]::TryParse($env:DB_PORT, [ref] $dbPort) -or $dbPort -lt 1 -or $dbPort -gt 65535)) {
  throw 'DB_PORT must be a port number between 1 and 65535.'
}

$dbEndpoint = '{0}:{1}' -f $dbAddress, $dbPort
if (-not (Test-TcpPort -Address $dbAddress -Port $dbPort)) {
  if ($dbAddress -notin @('127.0.0.1', 'localhost') -or -not $env:LOCAL_MARIADB_HOME) {
    throw "Cannot reach the configured MySQL/MariaDB database at $dbEndpoint. Start it and check DB_HOST and DB_PORT in deploy\windows\.env."
  }

  $mariaExe = Join-Path $env:LOCAL_MARIADB_HOME 'bin\mariadbd.exe'
  $mariaConfig = Join-Path $env:LOCAL_MARIADB_HOME 'data\my.ini'
  if (-not (Test-Path -LiteralPath $mariaExe -PathType Leaf) -or
      -not (Test-Path -LiteralPath $mariaConfig -PathType Leaf)) {
    throw 'LOCAL_MARIADB_HOME must point to an existing MariaDB installation with bin\mariadbd.exe and data\my.ini.'
  }

  $mariaLog = Join-Path $logDir 'mariadb-error.log'
  $mariaArgs = '--defaults-file="{0}" --bind-address=127.0.0.1 --port={1} --log-error="{2}"' -f $mariaConfig, $dbPort, $mariaLog
  Write-Host "[INFO] Starting local MariaDB at $dbEndpoint..."
  $maria = Start-Process -FilePath $mariaExe -ArgumentList $mariaArgs -WorkingDirectory $env:LOCAL_MARIADB_HOME -WindowStyle Hidden -PassThru
  $deadline = (Get-Date).AddSeconds(30)
  while (-not (Test-TcpPort -Address $dbAddress -Port $dbPort)) {
    if ($maria.HasExited -or (Get-Date) -ge $deadline) {
      throw "MariaDB did not start at $dbEndpoint. See $mariaLog."
    }
    Start-Sleep -Milliseconds 500
  }
}
Write-Host "[PASS] MySQL/MariaDB is reachable at $dbEndpoint."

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

# Serve BentoML's ASGI app in one process to avoid stalled Circus workers on Windows.
if (-not $WithoutQwen) {
  Import-LocalRuntimeEnvironment
  if ($env:AI_ENGINE_SQL_OPTIMIZATION_ENABLED -eq 'true') {
    $env:SQL_ENGINE_USE_LOCAL_MODEL = '1'
    $env:SQL_ENGINE_DISABLE_TORCHVISION = '1'
  }
  Start-MissingService -Name 'Z-Score / SQL model' -Port 3000 -Url 'http://127.0.0.1:3000/schema.json' `
    -ServiceName 'time-series-anomaly-verification' -Executable $modelPython `
    -Arguments '-m uvicorn service:TimeSeriesAnomalyService.to_asgi --factory --host 127.0.0.1 --port 3000' `
    -WorkingDirectory $modelDir -LogName 'zscore' -TimeoutSeconds 90
}

$atCheckpoint = $env:AT_CHECKPOINT_PATH
if (-not $atCheckpoint) { $atCheckpoint = 'checkpoints/SMD_checkpoint.pth' }
if (-not [System.IO.Path]::IsPathRooted($atCheckpoint)) {
  $atCheckpoint = Join-Path $modelDir $atCheckpoint
}
$atUrl = 'http://127.0.0.1:3001/schema.json'
$atService = 'anomaly-transformer-anomaly'
if ((Test-Path -LiteralPath $atCheckpoint -PathType Leaf) -or
    (Test-HttpReady -Url $atUrl -ServiceName $atService)) {
  Start-MissingService -Name 'AT model' -Port 3001 -Url $atUrl `
    -ServiceName $atService -Executable $modelPython `
    -Arguments '-m uvicorn anomaly_transformer_service:AnomalyTransformerAnomalyService.to_asgi --factory --host 127.0.0.1 --port 3001' `
    -WorkingDirectory $modelDir -LogName 'at' -TimeoutSeconds 90
} else {
  Write-Warning "AT model skipped because the checkpoint is missing: $atCheckpoint"
}

Write-Host '[PASS] Platform startup completed: http://127.0.0.1:5173/'
if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173/' }
