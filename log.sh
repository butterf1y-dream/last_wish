#!/usr/bin/env bash
# wifi_mapper 로거 실행 도우미
# 사용: ./log.sh [포트]   (기본 /dev/ttyACM0)
set -euo pipefail

PORT="${1:-/dev/ttyACM0}"
cd "$(dirname "$0")"
mkdir -p data

exec .venv/bin/python host/logger.py \
    --port "$PORT" \
    --out data/points.csv \
    --aps data/aps.csv \
    --raw data/raw.log
