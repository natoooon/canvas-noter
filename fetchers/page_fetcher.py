import re
import time
from pathlib import Path
from markdownify import markdownify
from organizer import safe_filename
from config import CANVAS_URL

# Video delivery patterns to intercept in network traffic
_VIDEO_PATTERNS = [
    r"\.m3u8",
    r"panopto\.com/Panopto/Pages/Viewer",
    r"panopto\.com/Panopto/Pages/Embed",
    r"/delivery/",
    r"videodelivery",
]

# Also check raw HTML for iframe src attributes
_IFRAME_SRC = re.compile(r'<iframe[^>]+src=["\']([^"\']+)["\']', re.IGNORECASE)


def _looks_like_video(url: str) -> bool:
    return any(re.search(p, url) for p in _VIDEO_PATTERNS)


def _extract_linked_file_ids(body: str) -> list[str]:
    """Find Canvas file IDs linked inside a page (readings, slides, PDFs).
    Skips inline image embeds (which use /files/<id>/preview)."""
    ids = []
    for m in re.finditer(r"/files/(\d+)", body):
        after = body[m.end():m.end() + 8]
        if after.startswith("/preview"):
            continue  # inline image, not a downloadable reading
        fid = m.group(1)
        if fid not in ids:
            ids.append(fid)
    return ids


def _find_video_urls_in_playwright(context, canvas_page_url: str) -> list[str]:
    """Navigate to the real Canvas page URL in the logged-in browser,
    wait for all iframes (including Panopto LTI) to load, and collect
    any video delivery URLs from network traffic — same as a browser extension."""
    captured = []

    page = context.new_page()
    try:
        def on_request(req):
            url = req.url
            if _looks_like_video(url) and url not in captured:
                captured.append(url)
            # Also grab iframe src URLs pointing to panopto
            if "panopto" in url and "Embed" in url and url not in captured:
                captured.append(url)

        page.on("request", on_request)
        page.goto(canvas_page_url, wait_until="domcontentloaded", timeout=30000)

        # Wait up to 20s for Panopto iframes to initialise and make network calls
        for _ in range(40):
            if captured:
                break
            time.sleep(0.5)
            # Check frames for Panopto content
            try:
                for frame in page.frames:
                    if "panopto" in frame.url and frame.url not in captured:
                        captured.append(frame.url)
            except Exception:
                pass

        # Final pass: read the fully rendered DOM for any iframe src we missed
        if not captured:
            try:
                html = page.content()
                for m in _IFRAME_SRC.finditer(html):
                    src = m.group(1)
                    if "panopto" in src.lower() or "media_object" in src.lower():
                        if src not in captured:
                            captured.append(src)
            except Exception:
                pass

    except Exception:
        pass
    finally:
        try:
            page.close()
        except Exception:
            pass

    return captured


def fetch_page(client, course_id, item: dict, week_path: Path,
               dry_run: bool = False,
               playwright_context=None) -> tuple[str | None, list[str], list[str]]:
    """Returns (markdown_text, embedded_video_urls, linked_file_ids)."""
    page_url = item.get("page_url")
    if not page_url:
        url = item.get("url", "")
        page_url = url.rstrip("/").split("/pages/")[-1] if "/pages/" in url else None
    if not page_url:
        return None, [], []

    title = item.get("title", "page")
    out_file = week_path / safe_filename(f"page_{title}")

    if dry_run:
        return f"[dry-run] page: {title}", [], []

    page = client.page(course_id, page_url)
    body = page.get("body") or ""
    if not body:
        return None, [], []

    # --- Find linked readings (PDFs, slides) embedded in the page ---
    linked_file_ids = _extract_linked_file_ids(body)

    # --- Find embedded videos ---
    video_urls: list[str] = []

    if playwright_context:
        # Use the live browser: navigate to the real rendered page and
        # intercept network traffic — catches LTI/Panopto embeds reliably
        canvas_page_url = (
            item.get("html_url")
            or f"{CANVAS_URL}/courses/{course_id}/pages/{page_url}"
        )
        video_urls = _find_video_urls_in_playwright(playwright_context, canvas_page_url)
    else:
        # Fallback: scan raw Canvas API HTML for iframe src attributes
        for m in _IFRAME_SRC.finditer(body):
            src = m.group(1)
            if "panopto" in src.lower() or "external_tools" in src.lower():
                video_urls.append(src)

    # --- Save the text content ---
    md = markdownify(body, heading_style="ATX", strip=["script", "style"]).strip()
    content = f"# {title}\n\n> Source: Canvas page\n\n{md}"
    if not out_file.exists():
        out_file.write_text(content, encoding="utf-8")

    return content, video_urls, linked_file_ids
