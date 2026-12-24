#!/usr/bin/env bash
set -euo pipefail

if [ ! -x ".venv/bin/python" ]; then
  ./install.sh
fi

echo "กำลังเปิด HumanSim Studio ที่ http://127.0.0.1:8765 (กด Ctrl+C เพื่อหยุด)"
(sleep 2 && (open "http://127.0.0.1:8765" 2>/dev/null || xdg-open "http://127.0.0.1:8765" 2>/dev/null || true)) &
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
