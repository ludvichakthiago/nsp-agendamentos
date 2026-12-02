$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDir
$env:APP_ENV = 'development'
$env:AUTH_MODE = 'demo'
$env:DATABASE_ENGINE = 'sqlite'
$env:ALLOW_EXTERNAL_SEND = 'false'
$env:EMAIL_ENABLED = 'true'
$env:SLACK_ENABLED = 'true'
& .\.venv\Scripts\python.exe manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Falha ao aplicar migrações.' }
& .\.venv\Scripts\python.exe manage.py demo
if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar as contas fictícias.' }
& .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
