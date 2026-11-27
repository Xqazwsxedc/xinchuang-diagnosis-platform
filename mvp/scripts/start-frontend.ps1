$Root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $Root 'frontend')
$Npm = Join-Path ${env:ProgramFiles} 'nodejs\npm.cmd'
if (-not (Test-Path $Npm)) { $Npm = 'npm.cmd' }
if (-not (Test-Path 'node_modules')) { & $Npm install }
& $Npm run dev

