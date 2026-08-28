param(
    [switch]$InstallModels
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root 'venv'

if (Get-Command py -ErrorAction SilentlyContinue) {
    $pythonLauncher = 'py'
    $pythonArgs = @('-3')
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonLauncher = 'python'
    $pythonArgs = @()
} else {
    throw '未找到 Python 3。请先安装 Python 3.10 或更高版本，并勾选 Add Python to PATH。'
}

if (-not (Test-Path -LiteralPath (Join-Path $venv 'Scripts\python.exe'))) {
    & $pythonLauncher @pythonArgs -m venv $venv
}

$python = Join-Path $venv 'Scripts\python.exe'
& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $root 'offline-bridge\requirements.txt')

if ($InstallModels) {
    & (Join-Path $PSScriptRoot 'download-models.ps1')
} else {
    Write-Host '运行时已准备好。需要离线翻译模型时，请再次执行：'
    Write-Host '.\scripts\setup-offline.ps1 -InstallModels'
}
