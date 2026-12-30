$ErrorActionPreference = "Stop"

$Script:ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$Script:ApiServerDir = Join-Path $Script:ProjectRoot "apps\api-server"
$Script:AdminWebDir = Join-Path $Script:ProjectRoot "apps\admin-web"

function Add-PathPrefix {
  param(
    [Parameter(Mandatory = $true)]
    [string] $Path
  )

  if (Test-Path -LiteralPath $Path) {
    $env:Path = "$Path;$env:Path"
  }
}

function Test-JavaMavenHome {
  param(
    [string] $HomePath,
    [string] $Executable
  )

  if ([string]::IsNullOrWhiteSpace($HomePath)) {
    return $false
  }

  return Test-Path -LiteralPath ([System.IO.Path]::Combine($HomePath, "bin", $Executable))
}

function Initialize-JavaMavenEnv {
  $javaHomeInvalid = -not (Test-JavaMavenHome $env:JAVA_HOME "java.exe")
  if ($javaHomeInvalid) {
    $javaCandidates = @([Environment]::GetEnvironmentVariable('JAVA_HOME', 'User'))
    $javacCommand = Get-Command javac.exe -ErrorAction SilentlyContinue
    if ($javacCommand -and $javacCommand.Source) {
      $javaCandidates += Split-Path (Split-Path $javacCommand.Source -Parent) -Parent
    }
    $javaCandidates += @("E:\Java\jdk-17", "C:\Program Files\Java\jdk-17", "C:\Program Files\Java\latest")
    foreach ($candidateJavaHome in $javaCandidates) {
      if (Test-JavaMavenHome $candidateJavaHome "javac.exe") {
        $env:JAVA_HOME = $candidateJavaHome
        break
      }
    }
  }

  $mavenHomeInvalid = -not (Test-JavaMavenHome $env:MAVEN_HOME "mvn.cmd")
  if ($mavenHomeInvalid) {
    $mavenCandidates = @([Environment]::GetEnvironmentVariable('MAVEN_HOME', 'User'))
    $mavenCommand = Get-Command mvn.cmd -ErrorAction SilentlyContinue
    if ($mavenCommand -and $mavenCommand.Source) {
      $mavenCandidates += Split-Path (Split-Path $mavenCommand.Source -Parent) -Parent
    }
    $mavenCandidates += "E:\maven\apache-maven-3.9.16"
    foreach ($candidateMavenHome in $mavenCandidates) {
      if (Test-JavaMavenHome $candidateMavenHome "mvn.cmd") {
        $env:MAVEN_HOME = $candidateMavenHome
        break
      }
    }
  }

  if ($env:MAVEN_HOME) {
    Add-PathPrefix -Path ([System.IO.Path]::Combine($env:MAVEN_HOME, "bin"))
  }

  if ($env:JAVA_HOME) {
    Add-PathPrefix -Path ([System.IO.Path]::Combine($env:JAVA_HOME, "bin"))
  }

  $mavenRepo = [System.IO.Path]::Combine($env:USERPROFILE, ".m2", "repository")
  if ($env:MAVEN_OPTS -notmatch "-Dmaven\.repo\.local=") {
    $env:MAVEN_OPTS = (($env:MAVEN_OPTS, "-Dmaven.repo.local=$mavenRepo") -join " ").Trim()
  }
}

function Get-MavenCommand {
  if ($env:MAVEN_HOME) {
    $mvnCmd = [System.IO.Path]::Combine($env:MAVEN_HOME, "bin", "mvn.cmd")
    if (Test-Path -LiteralPath $mvnCmd) {
      return $mvnCmd
    }
  }

  return "mvn"
}

function Import-LocalRuntimeEnvironment {
  param([string[]] $Names)

  $envFile = Join-Path $Script:ProjectRoot "deploy\windows\.env"
  if (-not (Test-Path -LiteralPath $envFile)) {
    return
  }

  $allowedNames = @(
    "DB_HOST", "DB_PORT", "DB_NAME", "DB_USERNAME", "DB_PASSWORD",
    "JWT_SECRET", "JWT_EXPIRE_SECONDS", "KNOWLEDGE_STORAGE_ROOT",
    "BOOTSTRAP_ADMIN_ENABLED", "BOOTSTRAP_ADMIN_USERNAME", "BOOTSTRAP_ADMIN_PASSWORD",
    "MONITORING_PROMETHEUS_BASE_URL", "MONITORING_PROMETHEUS_CONNECT_TIMEOUT",
    "MONITORING_PROMETHEUS_READ_TIMEOUT", "MONITORING_PROMETHEUS_ALLOWED_HOSTS",
    "MONITORING_PROMETHEUS_ALLOWED_CIDRS", "MONITORING_TARGETS_NODE_INSTANCE",
    "MONITORING_TARGETS_MYSQL_INSTANCE",
    "AI_ENGINE_SQL_OPTIMIZATION_ENABLED", "AI_ENGINE_SQL_OPTIMIZATION_BASE_URL",
    "AI_ENGINE_SQL_OPTIMIZATION_CONNECT_TIMEOUT", "AI_ENGINE_SQL_OPTIMIZATION_READ_TIMEOUT",
    "AI_ENGINE_SQL_OPTIMIZATION_MODEL_CODE", "SQL_ENGINE_OPTIMIZE_MODEL_PATH",
    "AI_ENGINE_BENTOML_BASE_URL", "AI_ENGINE_BENTOML_CONNECT_TIMEOUT", "AI_ENGINE_BENTOML_READ_TIMEOUT",
    "AI_ENGINE_AT_BASE_URL", "AI_ENGINE_AT_READ_TIMEOUT",
    "AI_ENGINE_PENDING_SCAN_INITIAL_DELAY_MS", "AI_ENGINE_PENDING_SCAN_DELAY_MS",
    "NODE_HOME", "LOCAL_MARIADB_HOME"
  )
  if ($Names) {
    $allowedNames = $allowedNames | Where-Object { $_ -in $Names }
  }
  foreach ($line in Get-Content -LiteralPath $envFile) {
    if ($line -match '^\s*#' -or [string]::IsNullOrWhiteSpace($line)) {
      continue
    }
    if ($line -notmatch '^([A-Z0-9_]+)=(.*)$') {
      continue
    }
    $name = $matches[1]
    $value = $matches[2]
    if ($allowedNames -contains $name -and -not [string]::IsNullOrWhiteSpace($value) -and -not $value.StartsWith('REPLACE_')) {
      [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
  }
}

function Initialize-NodePnpmEnv {
  $env:COREPACK_ENABLE_PROJECT_SPEC = "0"
  $env:npm_config_manage_package_manager_versions = "false"

  Import-LocalRuntimeEnvironment -Names 'NODE_HOME'
  if ($env:NODE_HOME -and (Test-Path -LiteralPath (Join-Path $env:NODE_HOME 'node.exe') -PathType Leaf)) {
    Add-PathPrefix -Path $env:NODE_HOME
    return
  }

  $bundledNode = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin"
  Add-PathPrefix -Path $bundledNode
}

function Get-PnpmCommand {
  if ($env:NODE_HOME) {
    $localPnpm = Join-Path $env:NODE_HOME 'pnpm.cmd'
    if (Test-Path -LiteralPath $localPnpm -PathType Leaf) {
      return $localPnpm
    }
  }

  $bundledPnpm = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\bin\pnpm.cmd"
  $fallbackPnpm = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\bin\fallback\pnpm.cmd"

  if (Test-Path -LiteralPath $bundledPnpm) {
    return $bundledPnpm
  }

  if (Test-Path -LiteralPath $fallbackPnpm) {
    return $fallbackPnpm
  }

  return "pnpm"
}

function Invoke-Checked {
  param(
    [Parameter(Mandatory = $true)]
    [string] $Command,

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Arguments
  )

  & $Command @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "Command failed with exit code $LASTEXITCODE`: $Command $($Arguments -join ' ')"
  }
}
