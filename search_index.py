"""Full-library search across pages, transcripts and PDFs.

Builds an in-memory index of every file's text. Pages/transcripts/notes are
markdown (read directly); PDFs have their text extracted once with PyMuPDF and
cached so rebuilds are fast. The index auto-refreshes when the notes folder
changes (e.g. after a new download), detected by a cheap mtime signature.

Everything stays local — searching never touches the network.
"""
import hashlib
from pathlib import Path
import config as cfg

OUT = Path(cfg.OUTPUT_DIR).resolve()
CACHE = Path(".search_cache")

_index: list | None = None
_sig: str | None = None


def _signature() -> str:
    parts = []
    if OUT.exists():
        for f in OUT.rglob("*"):
            if f.is_file():
                try:
                    parts.append(f"{f}:{f.stat().st_mtime_ns}")
                except OSError:
                    pass
    return hashlib.md5("|".join(sorted(parts)).encode()).hexdigest()


def _pdf_text(path: Path) -> str:
    CACHE.mkdir(exist_ok=True)
    key = hashlib.md5(str(path).encode()).hexdigest()
    cache_file = CACHE / f"{key}.txt"
    stamp = str(path.stat().st_mtime_ns)
    if cache_file.exists():
        data = cache_file.read_text(encoding="utf-8", errors="replace")
        nl = data.find("\n")
        if nl != -1 and data[:nl] == stamp:
            return data[nl + 1:]
    try:
        import fitz
        doc = fitz.open(str(path))
        text = "\n".join(p.get_text("text") for p in doc)
        doc.close()
    except Exception:
        text = ""
    cache_file.write_text(f"{stamp}\n{text}", encoding="utf-8")
    return text


def _build() -> list:
    docs = []
    if not OUT.exists():
        return docs
    for course_dir in OUT.iterdir():
        if not course_dir.is_dir():
            continue
        for week_dir in course_dir.iterdir():
            if not week_dir.is_dir():
                continue
            for f in week_dir.iterdir():
                if not f.is_file() or f.name == "HOW TO GET NOTES.txt":
                    continue
                ext = f.suffix.lower()
                if ext in (".md", ".txt"):
                    try:
                        text = f.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        text = ""
                elif ext == ".pdf":
                    text = _pdf_text(f)
                else:
                    text = ""  # still findable by filename
                docs.append({
                    "course": course_dir.name,
                    "week": week_dir.name,
                    "name": f.name,
                    "rel": f.relative_to(OUT).as_posix(),
                    "ext": ext,
                    "text": text,
                    "hay": (f.name + "\n" + text).lower(),
                })
    return docs


def get_index() -> list:
    global _index, _sig
    sig = _signature()
    if _index is None or sig != _sig:
        _index = _build()
        _sig = sig
    return _index


def _snippet(text: str, q: str) -> str:
    i = text.lower().find(q)
    if i == -1:
        return ""
    start = max(0, i - 55)
    end = min(len(text), i + len(q) + 90)
    s = text[start:end].replace("\n", " ").strip()
    return ("…" if start > 0 else "") + s + ("…" if end < len(text) else "")


def search(query: str, limit: int = 60) -> list:
    q = query.strip().lower()
    if len(q) < 2:
        return []
    results = []
    for d in get_index():
        if q not in d["hay"]:
            continue
        name_hit = q in d["name"].lower()
        count = d["hay"].count(q)
        results.append({
            "course": d["course"],
            "week": d["week"],
            "name": d["name"],
            "rel": d["rel"],
            "ext": d["ext"],
            "snippet": _snippet(d["text"], q),
            "count": count,
            "score": (10000 if name_hit else 0) + count,
        })
    results.sort(key=lambda r: -r["score"])
    return results[:limit]
