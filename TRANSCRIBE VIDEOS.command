#!/bin/bash
# Transcribe Videos (macOS)
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8

echo "============================================"
echo "       VIDEO TRANSCRIBER"
echo "============================================"
echo
echo "Put lecture videos into the 'VIDEOS TO TRANSCRIBE' folder, then run this."
echo

if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi

$PY -c "import importlib.util as u,sys; m=['faster_whisper','rich','dotenv']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "First-time setup - installing required components. Please wait..."
    echo
    $PY -m pip install -r requirements.txt || $PY -m pip install --user -r requirements.txt
    echo
fi

echo "Starting..."
echo
$PY transcribe_videos.py
echo
echo "Done. Transcripts are saved next to each video."
