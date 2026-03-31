#!/usr/bin/env bash
# Sao lưu nhanh thư mục data/ (SQLite + Chroma + uploads)
# Chạy: bash scripts/backup_rag_data.sh
# Chi tiết: docs/08-trien-khai-san-xuat.md

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="${ROOT}/backups/rag-data-${STAMP}.tar.gz"
mkdir -p "${ROOT}/backups"
tar -czf "$OUT" -C "$ROOT" data
echo "Đã tạo: $OUT"
