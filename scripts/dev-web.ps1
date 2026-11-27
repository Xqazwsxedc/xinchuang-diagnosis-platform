. "$PSScriptRoot\_common.ps1"

Initialize-NodePnpmEnv
Set-Location -LiteralPath $Script:AdminWebDir
$vite = Join-Path $Script:AdminWebDir 'node_modules\vite\bin\vite.js'
if (Test-Path -LiteralPath $vite) {
  Invoke-Checked 'node.exe' $vite '--host' '0.0.0.0'
} else {
  $pnpm = Get-PnpmCommand
  Invoke-Checked $pnpm 'dev'
}
