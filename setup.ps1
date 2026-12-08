# setup.ps1 — разворачивает каркас памяти в выбранной папке.
# Запуск:  powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Target "C:\путь\к\рабочей папке"
[CmdletBinding()]
param(
    [string]$Target = (Get-Location).Path,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $here 'skeleton'

if (-not (Test-Path -LiteralPath $src)) { throw "нет папки skeleton рядом со скриптом: $src" }
if (-not (Test-Path -LiteralPath $Target)) {
    New-Item -ItemType Directory -Path $Target -Force | Out-Null
}

$lib = Join-Path $Target 'Библиотека'
if ((Test-Path -LiteralPath $lib) -and -not $Force) {
    throw "в папке уже есть 'Библиотека': $lib`n  перезапись существующих файлов: -Force"
}

Copy-Item -Path (Join-Path $src '*') -Destination $Target -Recurse -Force
New-Item -ItemType Directory -Force -Path (Join-Path $Target '.memory') | Out-Null

# в каркасе схема лежит под техническим именем, чтобы не спорить с рабочей копией;
# при развёртывании возвращаем рабочее имя
$schemaSrc = Join-Path $Target 'Библиотека\Система\schema.md'
if (Test-Path -LiteralPath $schemaSrc) {
    Move-Item -LiteralPath $schemaSrc -Destination (Join-Path $Target 'Библиотека\Система\схема-памяти.md') -Force
}

Write-Host "Готово: каркас памяти развёрнут в $Target"
Write-Host ""
Write-Host "Дальше:"
Write-Host "  1. Obsidian: 'Открыть папку как хранилище' -> $Target"
Write-Host "  2. Сторонние плагины -> MCP Server (zhuwenq), порт 27123,"
Write-Host "     blacklist: _tmp/ node_modules/ __pycache__/ reports/ .memory/"
Write-Host "  3. Профиль DSH: добавить MCP-сервер obsidian (готовый блок в README.md)"
Write-Host "  4. Построить индекс: tools\mem-all.cmd build"
