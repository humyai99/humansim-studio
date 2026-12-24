#!/usr/bin/env bash
set -euo pipefail

echo "========================================================"
echo "  HumanSim Studio Local - macOS / Linux Installer"
echo "========================================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] ไม่พบ python3 กรุณาติดตั้ง Python 3.10+ ก่อน"
  exit 1
fi

python3 --version
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements.txt

echo ""
echo "ติดตั้งเสร็จสมบูรณ์! รัน ./start.sh เพื่อเปิดใช้งาน"
