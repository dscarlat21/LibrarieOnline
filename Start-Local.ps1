$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$runtimeFile = Join-Path $PSScriptRoot '.local/runtime.json'
if (Test-Path -LiteralPath $runtimeFile) {
    $runtime = Get-Content -LiteralPath $runtimeFile -Raw | ConvertFrom-Json
    $projectPython = $runtime.python
} else {
    $projectPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
}
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'Python nu este configurat. Urmeaza instructiunile din README.md.'
}
$localPackages = Join-Path $PSScriptRoot '.local-packages'
if (Test-Path -LiteralPath $localPackages) {
    $env:PYTHONPATH = $localPackages
}
Remove-Item Env:USE_SQLITE_FOR_TESTS -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.local/pgsql/bin/pg_ctl.exe')) {
    & $projectPython scripts/setup_local.py
    if ($LASTEXITCODE -ne 0) { throw 'Configurarea PostgreSQL a esuat.' }
}
& $projectPython manage.py runserver 127.0.0.1:8000 --noreload
