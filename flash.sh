#!/usr/bin/env bash
# ESP32-C6 플래시 도우미
# 사용: ./flash.sh [포트]   (기본 /dev/ttyACM0)
set -euo pipefail

PORT="${1:-/dev/ttyACM0}"

if [ ! -e "$PORT" ]; then
    echo "포트 없음: $PORT"
    echo "C6를 USB로 연결하고 다시 실행해."
    exit 1
fi

source "$HOME/esp/esp-idf/export.sh" >/dev/null
cd "$(dirname "$0")/firmware"
idf.py -p "$PORT" flash
