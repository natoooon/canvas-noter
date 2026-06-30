"""Local web dashboard for Canvas Noter.

Runs a small website on your own computer (nothing is uploaded anywhere).
Open it in your browser to download course content and transcribe videos
with buttons and live progress, instead of the black terminal windows.
"""
import os
import re
import threading
import webbrowser
from pathlib import Path

from flask import Flask, request, jsonify, render_template, send_file, abort

import auth
from canvas_client import CanvasSession
import organizer
import config as cfg
from main import process_item
from fetchers.video_fetcher import _transcribe
from transcribe_videos import find_videos, DROP_FOLDER

app = Flask(__name__)

OUT = Path(cfg.OUTPUT_DIR).resolve()


def _safe_path(rel: str) -> Path:
    """Resolve a path inside the notes folder, blocking directory traversal."""
    p = (OUT / rel).resolve()
    if not str(p).startswith(str(OUT)):
        abort(403)
    return p

# ── shared job state (one job at a time) ──────────────────────────────────
JOB = {
    "type": None,        # "download" | "transcribe"
    "phase": "idle",     # idle, awaiting_login, choosing_courses, running, done, error
    "logs": [],
    "courses": [],
    "profile": None,
    "error": None,
}
_events = {"login": threading.Event(), "courses": threading.Event()}
_selected = {"ids": []}
_lock = threading.Lock()

_TAG = re.compile(r"\[/?[a-z0-9 #_]+\]", re.IGNORECASE)


def log(msg: str):
    clean = _TAG.sub("", str(msg)).rstrip()
    if clean:
        with _lock:
            JOB["logs"].append(clean)
            if len(JOB["logs"]) > 400:
                JOB["logs"] = JOB["logs"][-400:]


class WebConsole:
    """Stand-in for rich.Console so existing code can log into the web UI."""
    def print(self, *args, **kwargs):
        log(" ".join(str(a) for a in args))


def _reset():
    JOB.update(type=None, phase="idle", logs=[], courses=[], profile=None, error=None)
    _events["login"].clear()
    _events["courses"].clear()
    _selected["ids"] = []


# ── download worker ───────────────────────────────────────────────────────
def _wait_login():
    JOB["phase"] = "awaiting_login"
    _events["login"].wait()


def _crawl(client, ytdlp_args, course, ctx):
    course_id = course["id"]
    log(f"=== {course.get('name', course_id)} ===")
    modules = client.modules(course_id)
    if not modules:
        log("  No modules found.")
        return
    course_path = organizer.course_folder(course)
    for idx, module in enumerate(modules, start=1):
        week_path = organizer.week_folder(course_path, module, idx)
        items = [i for i in client.module_items(course_id, module.get("id"))
                 if i.get("type") not in ("SubHeader",)]
        if not items:
            continue
        log(f"  {week_path.name} — {len(items)} items")
        for item in items:
            title = item.get("title", "?")
            try:
                process_item(client, ytdlp_args, course_id, item, week_path, False, ctx)
            except Exception as e:
                log(f"    error on '{title}': {e}")
    log(f"  Saved -> {course_path}")


def _try_saved_login():
    """Reuse the cookies.txt session if it's still valid — no browser popup.
    Returns (client, ytdlp_args) or (None, None)."""
    from config import COOKIES_FILE
    if not Path(COOKIES_FILE).exists():
        return None, None
    try:
        session, ytdlp_args = auth._session_from_cookies_txt(COOKIES_FILE)
        client = CanvasSession(session)
        client.verify()  # raises if expired
        return client, ytdlp_args
    except Exception:
        return None, None


def _download_worker():
    ctx = browser = pw = None
    try:
        # 1. Try the saved login first (fast, no popup)
        client, ytdlp_args = _try_saved_login()
        if client is not None:
            profile = client.verify()
            log(f"Using your saved Canvas login — welcome back, {profile.get('name', 'you')}.")
        else:
            # 2. Saved login missing/expired -> open the login window
            log("Opening the login browser window...")
            session, ytdlp_args, ctx, browser, pw = auth.via_playwright(
                console=WebConsole(), confirm_login=_wait_login)
            client = CanvasSession(session)
            profile = client.verify()
            log(f"Logged in as {profile.get('name', 'you')}")
        JOB["profile"] = profile

        courses = client.courses()
        JOB["courses"] = [
            {"id": c["id"], "code": c.get("course_code", ""), "name": c.get("name", "")}
            for c in courses
        ]
        JOB["phase"] = "choosing_courses"
        log("Choose which courses to download in the page above.")
        _events["courses"].wait()

        # Canvas returns IDs as strings (canvas-string-ids header); compare as
        # strings so a numeric id from the browser still matches.
        wanted = {str(i) for i in _selected["ids"]}
        chosen = [c for c in courses if str(c["id"]) in wanted]
        JOB["phase"] = "running"
        log(f"Downloading {len(chosen)} course(s)...")
        for c in chosen:
            _crawl(client, ytdlp_args, c, ctx)
        JOB["phase"] = "done"
        log("All done! Your files are in the notes folder.")
    except auth.AuthError as e:
        JOB["phase"] = "error"; JOB["error"] = str(e); log(f"Login error: {e}")
    except Exception as e:
        JOB["phase"] = "error"; JOB["error"] = str(e); log(f"ERROR: {e}")
    finally:
        for closer in (getattr(ctx, "close", None), getattr(browser, "close", None),
                       getattr(pw, "stop", None)):
            if closer:
                try:
                    closer()
                except Exception:
                    pass


# ── transcribe worker ─────────────────────────────────────────────────────
def _transcribe_worker(model: str):
    try:
        videos = find_videos()
        if not videos:
            log("No new video/audio files found to transcribe.")
            JOB["phase"] = "done"
            return
        log(f"Found {len(videos)} file(s). Using the {model} model.")
        for i, video in enumerate(videos, start=1):
            log(f"({i}/{len(videos)}) {video.name}")
            log("  transcribing — a long lecture can take several minutes...")
            try:
                transcript = _transcribe(video, model=model)
            except Exception as e:
                log(f"  failed: {e}")
                continue
            out = video.with_name(video.stem + "_transcript.md")
            out.write_text(f"# {video.stem} — transcript\n\n{transcript}\n", encoding="utf-8")
            log(f"  Saved -> {out.name}")
        JOB["phase"] = "done"
        log("All done! Transcripts are saved next to each video.")
    except Exception as e:
        JOB["phase"] = "error"; JOB["error"] = str(e); log(f"ERROR: {e}")


# ── routes ────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html", canvas_url=cfg.CANVAS_URL)


@app.route("/api/status")
def status():
    with _lock:
        return jsonify(dict(JOB))


@app.route("/api/reset", methods=["POST"])
def reset():
    if JOB["phase"] in ("running", "awaiting_login", "choosing_courses"):
        return jsonify({"ok": False, "error": "A job is still running."}), 409
    _reset()
    return jsonify({"ok": True})


_BUSY = ("running", "awaiting_login", "choosing_courses")


@app.route("/api/download/start", methods=["POST"])
def download_start():
    if JOB["phase"] in _BUSY:
        return jsonify({"ok": False, "error": "A job is already running."}), 409
    _reset()
    JOB["type"] = "download"
    JOB["phase"] = "running"
    log("Starting download...")
    threading.Thread(target=_download_worker, daemon=True).start()
    return jsonify({"ok": True})


@app.route("/api/download/login-done", methods=["POST"])
def login_done():
    _events["login"].set()
    return jsonify({"ok": True})


@app.route("/api/download/courses", methods=["POST"])
def choose_courses():
    ids = request.json.get("ids", []) if request.is_json else []
    _selected["ids"] = ids
    _events["courses"].set()
    return jsonify({"ok": True})


@app.route("/api/transcribe/start", methods=["POST"])
def transcribe_start():
    if JOB["phase"] in _BUSY:
        return jsonify({"ok": False, "error": "A job is already running."}), 409
    DROP_FOLDER.mkdir(exist_ok=True)
    # Save any uploaded files into the drop folder
    saved = 0
    for f in request.files.getlist("videos"):
        if f and f.filename:
            dest = DROP_FOLDER / Path(f.filename).name
            f.save(str(dest))
            saved += 1
    model = request.form.get("model", "small")
    if model not in ("small", "medium"):
        model = "small"
    _reset()
    JOB["type"] = "transcribe"
    JOB["phase"] = "running"
    if saved:
        log(f"Uploaded {saved} file(s).")
    threading.Thread(target=_transcribe_worker, args=(model,), daemon=True).start()
    return jsonify({"ok": True})


def _classify(name: str, suffix: str) -> str:
    if name.endswith("_transcript.md"):
        return "Transcripts"
    if name.endswith("_notes.md"):
        return "Notes"
    if suffix == ".pdf":
        return "Readings"
    if name.startswith("page_") and suffix == ".md":
        return "Pages"
    if suffix in (".md", ".txt"):
        return "Pages"
    return "Files"


@app.route("/api/library")
def library():
    courses = []
    if OUT.exists():
        for course_dir in sorted(OUT.iterdir()):
            if not course_dir.is_dir():
                continue
            weeks, total = [], 0
            for week_dir in sorted(course_dir.iterdir()):
                if not week_dir.is_dir():
                    continue
                files = [f for f in week_dir.iterdir()
                         if f.is_file() and f.name != "HOW TO GET NOTES.txt"]
                total += len(files)
                weeks.append({
                    "name": week_dir.name,
                    "count": len(files),
                    "rel": week_dir.relative_to(OUT).as_posix(),
                })
            courses.append({
                "name": course_dir.name,
                "weeks": weeks,
                "week_count": len(weeks),
                "file_count": total,
                "rel": course_dir.relative_to(OUT).as_posix(),
            })
    return jsonify({"courses": courses, "root_exists": OUT.exists()})


@app.route("/api/week")
def week_files():
    wd = _safe_path(request.args.get("path", ""))
    order = ["Pages", "Readings", "Transcripts", "Notes", "Files"]
    groups = {k: [] for k in order}
    if wd.is_dir():
        for f in sorted(wd.iterdir()):
            if not f.is_file() or f.name == "HOW TO GET NOTES.txt":
                continue
            cat = _classify(f.name, f.suffix.lower())
            groups[cat].append({
                "name": f.name,
                "rel": f.relative_to(OUT).as_posix(),
                "ext": f.suffix.lower(),
                "kb": max(1, round(f.stat().st_size / 1024)),
            })
    groups = {k: v for k, v in groups.items() if v}
    return jsonify({"groups": groups})


@app.route("/api/search")
def search():
    import search_index
    q = request.args.get("q", "")
    return jsonify({"results": search_index.search(q), "query": q})


@app.route("/api/file")
def file_content():
    p = _safe_path(request.args.get("path", ""))
    if not p.is_file():
        abort(404)
    if p.suffix.lower() in (".md", ".txt"):
        return jsonify({"type": "text", "name": p.name,
                        "content": p.read_text(encoding="utf-8", errors="replace")})
    return jsonify({"type": "binary", "name": p.name,
                    "url": f"/api/raw?path={request.args.get('path', '')}"})


@app.route("/api/raw")
def raw_file():
    p = _safe_path(request.args.get("path", ""))
    if not p.is_file():
        abort(404)
    return send_file(str(p))


@app.route("/api/upload/options")
def upload_options():
    import uploads
    courses = uploads.list_courses()
    return jsonify({
        "courses": [{"name": c, "weeks": uploads.list_weeks(c)} for c in courses]
    })


@app.route("/api/upload", methods=["POST"])
def upload_files():
    import uploads
    course = request.form.get("course", "").strip()
    week = request.form.get("week", "").strip()
    if not course or not week:
        return jsonify({"ok": False, "error": "Please choose a class and a week."}), 400
    files = request.files.getlist("files")
    if not files:
        return jsonify({"ok": False, "error": "No files were selected."}), 400
    results = []
    for f in files:
        if f and f.filename:
            results.append(uploads.save_upload(course, week, f.filename, f.read()))
    return jsonify({"ok": True, "saved": results})


import socket
import sys
import time

URL = "http://127.0.0.1:5000"


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _open_when_ready():
    # Wait until the server is actually accepting connections, then open the
    # browser — avoids the race where the tab loads before the server is up.
    for _ in range(60):
        if _port_open(5000):
            webbrowser.open(URL)
            return
        time.sleep(0.25)


if __name__ == "__main__":
    # If a previous Noter is already running, just open the browser to it.
    if _port_open(5000):
        print("Noter is already open — bringing it up in your browser.")
        webbrowser.open(URL)
        sys.exit(0)

    print("Opening Noter in your browser...")
    threading.Thread(target=_open_when_ready, daemon=True).start()
    try:
        app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
    except OSError as e:
        print(f"Could not start Noter: {e}")
        webbrowser.open(URL)
        input("Press Enter to close...")
