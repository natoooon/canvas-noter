#!/bin/bash
# Reading Download Diagnostic (macOS)
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8

if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi

$PY -c "import importlib.util as u,sys; m=['playwright','requests','fitz','dotenv']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "Installing required components, please wait..."
    $PY -m pip install -r requirements.txt || $PY -m pip install --user -r requirements.txt
    $PY -m playwright install chromium
fi

$PY diagnose_readings.py
