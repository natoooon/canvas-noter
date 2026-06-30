from pathlib import Path
import requests
from bs4 import BeautifulSoup
from fetchers.video_fetcher import is_video_url
from organizer import safe_filename

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CanvasNoter/1.0)"}


def fetch_link(item: dict, week_path: Path, dry_run: bool = False) -> str | None:
    url = item.get("external_url") or item.get("html_url")
    if not url or is_video_url(url):
        return None

    title = item.get("title", "link")
    slug = safe_filename(title, ext="")
    out_file = week_path / f"{slug}_link.md"
    if out_file.exists():
        return out_file.read_text(encoding="utf-8")
    if dry_run:
        return f"[dry-run] link: {title} ({url})"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = "\n".join(l for l in soup.get_text("\n", strip=True).splitlines() if l.strip())
    except Exception as e:
        text = f"Could not retrieve content: {e}"

    content = f"# {title}\n\n> Source: {url}\n\n{text[:8000]}"
    out_file.write_text(content, encoding="utf-8")
    return content
