$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $Root 'backend')
if (-not (Test-Path '.venv\Scripts\python.exe')) { py -m venv .venv; & .\.venv\Scripts\python.exe -m pip install -r requirements.txt }
if (-not (Test-Path '.venv\Lib\site-packages\bentoml')) { Write-Error 'Backend dependencies are missing. Run the manual install commands in README.md first.'; exit 1 }
& .\.venv\Scripts\python.exe -m bentoml serve app:MvpModelService --port 3001

