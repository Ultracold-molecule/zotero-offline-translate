param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$models = Join-Path $root 'models'
New-Item -ItemType Directory -Force -Path $models | Out-Null

$pairs = @(
    @{ Name = 'translate-en_zh-1_9.argosmodel'; Dest = 'en_zh'; Url = 'https://argos-net.com/v1/translate-en_zh-1_9.argosmodel' },
    @{ Name = 'translate-zh_en-1_9.argosmodel'; Dest = 'zh_en'; Url = 'https://argos-net.com/v1/translate-zh_en-1_9.argosmodel' }
)

Add-Type -AssemblyName System.IO.Compression.FileSystem
foreach ($pair in $pairs) {
    $file = Join-Path $models $pair.Name
    if (-not (Test-Path -LiteralPath $file)) {
        Write-Host "Downloading $($pair.Name)..."
        Invoke-WebRequest -Uri $pair.Url -OutFile $file
    }
    $destination = Join-Path $models $pair.Dest
    $installedModel = Get-ChildItem -LiteralPath $destination -Directory -ErrorAction SilentlyContinue |
        Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'model\model.bin') } |
        Select-Object -First 1
    if (-not $installedModel) {
        New-Item -ItemType Directory -Force -Path $destination | Out-Null
        [IO.Compression.ZipFile]::ExtractToDirectory($file, $destination)
    }
}

Write-Host '英↔中模型已安装到项目的 models 目录。'
