
$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

Write-Host "Инициализация Node.js..."

$fnm = Get-Command fnm -ErrorAction SilentlyContinue

if (-not $fnm) {
	Write-Host "fnm не найден!"
	exit 1
}

fnm env --use-on-cd --shell powershell | Out-String | Invoke-Expression

Write-Host "Подготовка CUDA..."

$env:PATH = "$PSScriptRoot\cuda-libs;$env:PATH"

Write-Host "Запуск бота..."

python main.py
