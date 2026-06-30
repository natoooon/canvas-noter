"""Downloads any file attached to a module (PDF, pptx, docx, etc.),
saves the original into the week folder, and extracts text from PDFs
so Claude can take notes on them.
"""
from pathlib import Path
import fitz  # pymupdf
from organizer import safe_filename


def fetch_file(client, course_id, item: dict, week_path: Path, dry_run: bool = False):
    """Returns (extracted_text_or_None, was_pdf)."""
    file_id = item.get("content_id")
    if not file_id:
        return None, False

    if dry_run:
        return f"[dry-run] file: {item.get('title')}", False

    info = client.file(course_id, file_id)
    filename = info.get("display_name") or info.get("filename") or f"file_{file_id}"
    content_type = (info.get("content-type") or info.get("content_type") or "").lower()
    download_url = info.get("url")
    if not download_url:
        return None, False

    dest = week_path / safe_filename(Path(filename).stem, ext=Path(filename).suffix or "")
    if not dest.exists():
        dest.write_bytes(client.download(download_url))

    is_pdf = "pdf" in content_type or dest.suffix.lower() == ".pdf"
    if not is_pdf:
        return None, False

    return _extract_pdf_text(dest), True


def fetch_file_by_id(client, course_id, file_id, week_path: Path, dry_run: bool = False) -> bool:
    """Download a reading linked inside a page (by Canvas file id).
    Saves the original file into the week folder. Returns True if a file
    was downloaded. Skips if already present (resumable) or not found."""
    if dry_run:
        return False
    info = client.file(course_id, file_id)
    if not info:
        return False
    # Only download actual readings (PDFs, slides, docs) — skip inline images,
    # videos and audio, which are just page decoration, not study material.
    content_type = (info.get("content-type") or info.get("content_type") or "").lower()
    if content_type.startswith(("image/", "video/", "audio/")):
        return False
    filename = info.get("display_name") or info.get("filename") or f"file_{file_id}"
    download_url = info.get("url")
    if not download_url:
        return False
    dest = week_path / safe_filename(Path(filename).stem, ext=Path(filename).suffix or "")
    if dest.exists():
        return False
    try:
        dest.write_bytes(client.download(download_url))
    except Exception:
        return False
    return True


def _extract_pdf_text(pdf_path: Path) -> str:
    try:
        doc = fitz.open(str(pdf_path))
    except Exception:
        return ""
    pages = []
    for i, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if text:
            pages.append(f"--- Page {i} ---\n{text}")
    doc.close()
    return "\n\n".join(pages)
