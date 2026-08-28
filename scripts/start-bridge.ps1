$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw '还没有安装运行时。先运行 .\scripts\setup-offline.ps1 -InstallModels。'
}
$env:ARGOS_PACKAGE_DIR = Join-Path $root 'models'
$env:ARGOS_DEVICE_TYPE = 'cpu'
& $python (Join-Path $root 'offline-bridge\server.py')
