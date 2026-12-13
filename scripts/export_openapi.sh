#!/usr/bin/env bash
# Xuất openapi.json của từng service vào docs/api/ (cần hệ thống đang chạy: docker compose up -d).
# Mỗi service publish cổng 127.0.0.1:800x trên máy host.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p docs/api
for pair in auth:8001 restaurant:8002 order:8003 payment:8004 delivery:8005; do
  name="${pair%%:*}"; port="${pair##*:}"
  curl -fsS "http://127.0.0.1:${port}/openapi.json" -o "docs/api/${name}.openapi.json"
  echo "docs/api/${name}.openapi.json"
done
