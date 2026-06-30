import re
import unicodedata
from pathlib import Path
from config import OUTPUT_DIR


def _sanitize(name: str) -> str:
    name = unicodedata.normalize("NFKD", name or "")
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name[:120]


def course_folder(course: dict) -> Path:
    code = course.get("course_code", "") or ""
    name = course.get("name", "") or f"course_{course.get('id')}"
    label = f"{_sanitize(code)} - {_sanitize(name)}" if code else _sanitize(name)
    path = Path(OUTPUT_DIR) / label
    path.mkdir(parents=True, exist_ok=True)
    return path


def week_folder(course_path: Path, module: dict, index: int) -> Path:
    module_name = module.get("name", "") or ""
    match = re.search(r"(?:week|module|wk|mod)[^\d]*(\d+)", module_name, re.I)
    num = int(match.group(1)) if match else index
    clean = re.sub(r"(?i)(?:week|module|wk|mod)[^\d]*\d+\s*[-–:]?\s*", "", module_name).strip()
    label = f"Week {num:02d}" + (f" - {_sanitize(clean)}" if clean else "")
    path = course_path / label
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_filename(name: str, ext: str = ".md") -> str:
    name = re.sub(r"[^\w\s-]", "", name or "")
    name = re.sub(r"\s+", "_", name).strip("_").lower()
    return (name[:80] or "untitled") + ext
