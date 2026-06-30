#!/bin/bash
# Canvas Auto-Noter (macOS)
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8

echo "============================================"
echo "       CANVAS AUTO-NOTER"
echo "============================================"
echo

if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi

$PY -c "import importlib.util as u,sys; m=['playwright','faster_whisper','yt_dlp','fitz','markdownify','rich','click','requests','bs4','dotenv','browser_cookie3']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "First-time setup - installing required components. Please wait..."
    echo
    $PY -m pip install -r requirements.txt || $PY -m pip install --user -r requirements.txt
    $PY -m playwright install chromium
    echo
fi

if [ ! -f .env ]; then
cat > .env <<'EOF'
CANVAS_URL=https://canvas.auckland.ac.nz
ANTHROPIC_API_KEY=not_needed
OUTPUT_DIR=./notes
WHISPER_MODEL=small
AUTH_METHOD=playwright
BROWSER=chrome
EOF
fi

echo "--------------------------------------------"
echo "A browser window will open in a moment."
echo "  1. Log into Canvas in that window."
echo "  2. Come back here and press Enter."
echo "--------------------------------------------"
echo
echo "Starting..."
echo

$PY main.py --auth playwright

echo
echo "All done. Your files are in the 'notes' folder."
