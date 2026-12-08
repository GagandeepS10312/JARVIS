#!/bin/bash
# Double-click to start J.A.R.V.I.S. in Terminal (also used by JARVIS.app as a fallback
# when macOS hasn't yet allowed the app to read the Desktop folder).
cd "$(dirname "$0")/.." || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
OLD_PID=$(lsof -ti tcp:8000 -sTCP:LISTEN 2>/dev/null)
if [ -n "$OLD_PID" ] && ps -p "$OLD_PID" -o command= | grep -q "run.py"; then kill "$OLD_PID"; sleep 1; fi
echo "=== JARVIS start $(date) (Terminal) ===" > docs/jarvis_app.log
.venv/bin/python run.py 2>&1 | tee -a docs/jarvis_app.log
