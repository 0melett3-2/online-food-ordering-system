#!/usr/bin/env bash
# Tạo service mới từ services/_template. Dùng: scripts/clone_template.sh restaurant order payment delivery
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "$#" -eq 0 ]; then
  echo "Dùng: $0 <tên-service>..." >&2
  exit 1
fi

for name in "$@"; do
  if [ -e "services/$name" ]; then
    echo "Bỏ qua $name (đã tồn tại)"
    continue
  fi
  cp -r services/_template "services/$name"
  find "services/$name" -name '__pycache__' -type d -prune -exec rm -rf {} +
  rm -rf "services/$name/.pytest_cache"
  echo "Đã tạo services/$name"
done
