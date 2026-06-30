#!/bin/bash
# Canvas Noter - Website (macOS)
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8

echo "============================================"
echo "       CANVAS NOTER - WEBSITE"
echo "============================================"
echo

# Pick a Python (python.org / Homebrew both provide python3)
if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi

# Self-healing: make sure every required package is installed
$PY -c "import importlib.util as u,sys; m=['flask','playwright','faster_whisper','yt_dlp','fitz','markdownify','rich','click','requests','bs4','dotenv','browser_cookie3','docx2txt']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "First-time setup - installing required components."
    echo "This can take a few minutes. Please wait..."
    echo
    $PY -m pip install -r requirements.txt || $PY -m pip install --user -r requirements.txt
    $PY -m playwright install chromium
    echo
fi

# Create .env if missing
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

# Free port 5000 from any leftover run
lsof -ti:5000 2>/dev/null | xargs kill -9 2>/dev/null

echo "Opening the website in your browser..."
echo
echo "KEEP THIS WINDOW OPEN while you use the website."
echo "When you're finished, close this window to shut the website down."
echo

$PY web_app.py
