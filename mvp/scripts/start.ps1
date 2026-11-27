$ErrorActionPreference = 'Stop'
$MvpRoot = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $MvpRoot 'backend'
$Frontend = Join-Path $MvpRoot 'frontend'
$Npm = Join-Path ${env:ProgramFiles} 'nodejs\npm.cmd'
if (-not (Test-Path $Npm)) { $Npm = 'npm.cmd' }

if (-not (Test-Path (Join-Path $Backend '.venv\Scripts\python.exe'))) {
  Write-Host 'Creating backend virtual environment...'
  py -m venv (Join-Path $Backend '.venv')
  & (Join-Path $Backend '.venv\Scripts\python.exe') -m pip install -r (Join-Path $Backend 'requirements.txt')
}
if (-not (Test-Path (Join-Path $Backend '.venv\Lib\site-packages\bentoml'))) {
  Write-Host 'Backend dependencies are not installed. Run the manual install commands in README.md first.'
  exit 1
}
if (-not (Test-Path (Join-Path $Frontend 'node_modules'))) {
  Write-Host 'Installing frontend dependencies...'
  & $Npm install --prefix $Frontend
}

Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$Backend'; & '.\.venv\Scripts\python.exe' -m bentoml serve app:MvpModelService --port 3001" -WindowStyle Normal
Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$Frontend'; & '$Npm' run dev" -WindowStyle Normal
Write-Host 'BentoML: http://127.0.0.1:3001'
Write-Host 'Frontend: http://127.0.0.1:5173'
Write-Host 'Open http://127.0.0.1:5173 in your browser.'

