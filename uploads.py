"""Save user-uploaded files into a chosen class/week folder, and make sure
each one is usable in a Claude Project.

- The original file is always kept (PDF, Word, images, etc. drop straight
  into Claude Projects).
- For PDFs and Word docs we also write a plain-text `<name>_text.md` so the
  content is guaranteed Claude-readable and shows up in the app's search.
"""
import re
import unicodedata
from pathlib import Path
import config as cfg

OUT = Path(cfg.OUTPUT_DIR).resolve()

# Formats Claude Projects can read directly.
CLAUDE_READY = {
    ".pdf", ".docx", ".doc", ".txt", ".md", ".csv", ".rtf", ".html",
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".py", ".js", ".ts", ".java", ".c", ".cpp", ".json", ".xml",
}


def _sanitize(name: str) -> str:
    name = unicodedata.normalize("NFKD", name or "")
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name[:120] or "untitled"


def list_courses() -> list[str]:
    if not OUT.exists():
        return []
    return sorted(d.name for d in OUT.iterdir() if d.is_dir())


def list_weeks(course: str) -> list[str]:
    cdir = OUT / _sanitize(course)
    if not cdir.is_dir():
        return []
    return sorted(d.name for d in cdir.iterdir() if d.is_dir())


def _pdf_to_text(path: Path) -> str:
    try:
        import fitz
        doc = fitz.open(str(path))
        text = "\n".join(p.get_text("text") for p in doc)
        doc.close()
        return text
    except Exception:
        return ""


def _docx_to_text(path: Path) -> str:
    try:
        import docx2txt
        return docx2txt.process(str(path)) or ""
    except Exception:
        return ""


def save_upload(course: str, week: str, filename: str, data: bytes) -> dict:
    """Save one uploaded file into notes/<course>/<week>/ and, where possible,
    write a searchable plain-text companion. Returns a small status dict."""
    course = _sanitize(course)
    week = _sanitize(week)
    if not course or not week:
        return {"name": filename, "ok": False, "reason": "missing class or week"}

    week_dir = OUT / course / week
    week_dir.mkdir(parents=True, exist_ok=True)

    safe_name = _sanitize(Path(filename).name)
    ext = Path(safe_name).suffix.lower()
    dest = week_dir / safe_name

    # Avoid clobbering an existing file — add a numeric suffix.
    if dest.exists():
        stem, suffix = dest.stem, dest.suffix
        i = 2
        while (week_dir / f"{stem} ({i}){suffix}").exists():
            i += 1
        dest = week_dir / f"{stem} ({i}){suffix}"

    dest.write_bytes(data)

    # Make a searchable / guaranteed-readable text companion for docs.
    extracted = ""
    if ext == ".pdf":
        extracted = _pdf_to_text(dest)
    elif ext in (".docx", ".doc"):
        extracted = _docx_to_text(dest)

    if extracted.strip():
        companion = week_dir / f"{dest.stem}_text.md"
        companion.write_text(
            f"# {dest.name}\n\n> Your uploaded file (text extracted for search & Claude)\n\n{extracted}",
            encoding="utf-8",
        )

    claude_ready = ext in CLAUDE_READY
    return {
        "name": dest.name,
        "ok": True,
        "claude_ready": claude_ready,
        "text_extracted": bool(extracted.strip()),
        "course": course,
        "week": week,
    }
