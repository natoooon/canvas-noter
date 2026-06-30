"""Video downloader that mirrors what a browser extension does:
- Uses the already-logged-in Playwright browser to open each video page
- Panopto's LTI auth happens automatically (same as when you watch a lecture)
- Intercepts the network request that contains the real video stream URL
- Downloads it with yt-dlp or ffmpeg
- Falls back to yt-dlp with cookies for direct YouTube/Vimeo links
"""
import subprocess
import tempfile
import re
import time
import shutil
import os
import glob
from pathlib import Path
from faster_whisper import WhisperModel
from organizer import safe_filename

_model: WhisperModel | None = None
_ffmpeg_dir: str | None = None


def _find_ffmpeg_dir() -> str | None:
    """Locate the folder containing ffmpeg, even if it isn't on PATH.
    Handles Windows (winget) and macOS (Homebrew), where GUI-launched apps
    often don't inherit the shell's PATH."""
    global _ffmpeg_dir
    if _ffmpeg_dir is not None:
        return _ffmpeg_dir or None

    # 1. Already on PATH?
    found = shutil.which("ffmpeg")
    if found:
        _ffmpeg_dir = str(Path(found).parent)
        return _ffmpeg_dir

    # 2. Search common install locations per platform
    local = os.environ.get("LOCALAPPDATA", "")
    patterns = [
        # Windows (winget / manual)
        os.path.join(local, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", "bin", "ffmpeg.exe"),
        os.path.join(local, "Microsoft", "WinGet", "Links", "ffmpeg.exe"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
        # macOS (Homebrew — Apple Silicon and Intel) + Linux
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/usr/bin/ffmpeg",
    ]
    for pat in patterns:
        matches = glob.glob(pat, recursive=True)
        if matches:
            _ffmpeg_dir = str(Path(matches[0]).parent)
            return _ffmpeg_dir

    _ffmpeg_dir = ""  # cache "not found"
    return None

VIDEO_KEYWORDS = ["panopto", "kaltura", "youtube", "youtu.be", "vimeo",
                  "echo360", "mediasite", "stream.", "/video"]

PANOPTO_STREAM_PATTERNS = [
    r"\.m3u8",
    r"panopto\.com/Panopto/Pages/Viewer",
    r"/Podcast/",
    r"delivery\.panopto",
]


def is_video_url(url: str) -> bool:
    return bool(url) and any(kw in url.lower() for kw in VIDEO_KEYWORDS)


def is_panopto_url(url: str) -> bool:
    return "panopto" in url.lower() or "lti" in url.lower()


def fetch_video(url: str, title: str, week_path: Path,
                ytdlp_cookie_args: list[str], dry_run: bool = False,
                playwright_context=None) -> str | None:

    slug = safe_filename(title, ext="")
    transcript_file = week_path / f"{slug}_transcript.md"

    if transcript_file.exists():
        return transcript_file.read_text(encoding="utf-8")
    if dry_run:
        return f"[dry-run] video: {title} ({url})"

    # For Panopto/LTI: use the logged-in browser to intercept the real stream URL
    if playwright_context and (is_panopto_url(url) or "lti" in url.lower()):
        stream_url = _intercept_video_url(playwright_context, url)
        if stream_url:
            audio_path = _download_stream(stream_url, ytdlp_cookie_args)
            if audio_path:
                return _finish(audio_path, title, url, transcript_file)

    # For YouTube, Vimeo, direct links: use yt-dlp with cookies
    audio_path = _ytdlp_download(url, ytdlp_cookie_args)
    if audio_path:
        return _finish(audio_path, title, url, transcript_file)

    return None


def _intercept_video_url(context, page_url: str) -> str | None:
    """Open the video page in our logged-in browser, watch network traffic,
    and grab the real stream URL — exactly like a browser extension would."""
    captured = []

    page = context.new_page()
    try:
        def on_request(request):
            url = request.url
            # Panopto delivers via HLS (.m3u8) or direct mp4
            if any(re.search(p, url) for p in PANOPTO_STREAM_PATTERNS):
                if url not in captured:
                    captured.append(url)

        page.on("request", on_request)
        page.goto(page_url, wait_until="domcontentloaded", timeout=30000)

        # Wait up to 15s for the video player to load and LTI auth to complete
        for _ in range(30):
            if captured:
                break
            time.sleep(0.5)
            # Also check for iframes (Panopto often loads in an iframe)
            try:
                for frame in page.frames:
                    frame_url = frame.url
                    if "panopto" in frame_url and frame_url not in captured:
                        if any(re.search(p, frame_url) for p in PANOPTO_STREAM_PATTERNS):
                            captured.append(frame_url)
            except Exception:
                pass

        # If we got a viewer URL (not stream yet), try to get the delivery URL
        if captured:
            return captured[0]

        # Last attempt: look for the Panopto embed src in the page HTML
        try:
            html = page.content()
            m = re.search(r'src="(https://[^"]*panopto[^"]*)"', html)
            if m:
                return m.group(1)
        except Exception:
            pass

    except Exception:
        pass
    finally:
        try:
            page.close()
        except Exception:
            pass

    return None


def _ytdlp_download(url: str, cookie_args: list[str]) -> Path | None:
    import sys
    tmp = tempfile.mkdtemp()
    out_tmpl = str(Path(tmp) / "audio.%(ext)s")
    # Call yt-dlp via the Python module so it works without being on PATH.
    cmd = [
        sys.executable, "-m", "yt_dlp", *cookie_args,
        "--extract-audio", "--audio-format", "mp3", "--audio-quality", "5",
        "--no-playlist", "-o", out_tmpl, url,
    ]
    # Tell yt-dlp where ffmpeg is if it isn't on PATH yet
    ff_dir = _find_ffmpeg_dir()
    if ff_dir:
        cmd += ["--ffmpeg-location", ff_dir]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if result.returncode != 0:
            print(f"    [yt-dlp] {result.stderr.strip()[-300:]}")
    except Exception as e:
        print(f"    [yt-dlp error] {e}")
    found = list(Path(tmp).glob("audio.*"))
    return found[0] if found else None


def _download_stream(stream_url: str, cookie_args: list[str]) -> Path | None:
    """Download HLS stream or direct video using yt-dlp."""
    return _ytdlp_download(stream_url, cookie_args)


def _finish(audio_path: Path, title: str, source_url: str,
            transcript_file: Path) -> str:
    transcript = _transcribe(audio_path)
    content = f"# {title} — transcript\n\n> Source: {source_url}\n\n{transcript}"
    transcript_file.write_text(content, encoding="utf-8")
    try:
        audio_path.unlink()
    except Exception:
        pass
    return content


_model_name: str | None = None


def _transcribe(audio_path: Path, model: str | None = None) -> str:
    global _model, _model_name
    if model is None:
        from config import WHISPER_MODEL
        model = WHISPER_MODEL
    # (Re)load if not loaded yet or the requested model changed
    if _model is None or _model_name != model:
        _model = WhisperModel(model, device="cpu", compute_type="int8")
        _model_name = model
    segments, _ = _model.transcribe(str(audio_path), beam_size=5)
    lines = []
    for seg in segments:
        m, s = divmod(int(seg.start), 60)
        lines.append(f"[{m:02d}:{s:02d}] {seg.text.strip()}")
    return "\n".join(lines)
