# Sao lưu nhanh SQLite + thư mục Chroma (Windows PowerShell).
# Chạy từ thư mục gốc repo: .\scripts\backup_rag_data.ps1
# Chi tiết: docs/08-trien-khai-san-xuat.md

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $Root "data"
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Out = Join-Path $Root "backups\rag-data-$Stamp.zip"

New-Item -ItemType Directory -Force -Path (Split-Path $Out) | OutNull
if (-not (Test-Path $Data)) { Write-Error "Không thấy thư mục data/" }

Compress-Archive -Path (Join-Path $Data "*") -DestinationPath $Out -Force
Write-Host "Đã tạo: $Out"
