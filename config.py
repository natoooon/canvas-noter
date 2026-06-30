from dotenv import load_dotenv
from urllib.parse import urlparse
import os

load_dotenv()

CANVAS_URL = os.getenv("CANVAS_URL", "https://canvas.auckland.ac.nz").rstrip("/")
CANVAS_DOMAIN = urlparse(CANVAS_URL).netloc
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./notes")

# Whisper model for transcription: "small" (faster) or "medium" (more accurate)
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")

# Auth: "cookies" (reuse your browser login) or "playwright" (pop-up login window)
AUTH_METHOD = os.getenv("AUTH_METHOD", "cookies")
BROWSER = os.getenv("BROWSER", "chrome")          # chrome | edge | firefox
COOKIES_FILE = os.getenv("COOKIES_FILE", "./cookies.txt")
STATE_FILE = os.getenv("STATE_FILE", "./auth_state.json")


def validate():
    pass  # no API key required — notes are done in Claude chat instead
