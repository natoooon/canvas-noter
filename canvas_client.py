"""Talks to Canvas's own internal API the same way the website does —
using your logged-in session cookie instead of an admin token.
Only GET requests (reading), so no CSRF token is needed.
"""
import requests
from config import CANVAS_URL

API = f"{CANVAS_URL}/api/v1"


class CanvasSession:
    def __init__(self, session: requests.Session):
        self.s = session

    def _get(self, path: str, params: dict | None = None) -> requests.Response:
        url = path if path.startswith("http") else f"{API}{path}"
        r = self.s.get(url, params=params, timeout=45)
        r.raise_for_status()
        return r

    def _paginate(self, path: str, params: dict | None = None) -> list:
        params = dict(params or {})
        params.setdefault("per_page", 100)
        out: list = []
        url: str | None = f"{API}{path}"
        first = True
        while url:
            r = self.s.get(url, params=params if first else None, timeout=45)
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, list):
                return data
            out.extend(data)
            url = self._next_link(r.headers.get("Link", ""))
            first = False
        return out

    @staticmethod
    def _next_link(header: str) -> str | None:
        for part in header.split(","):
            segs = part.split(";")
            if len(segs) >= 2 and segs[1].strip() == 'rel="next"':
                return segs[0].strip().strip("<>")
        return None

    # ── reads ──
    def verify(self) -> dict:
        return self._get("/users/self").json()

    def courses(self) -> list:
        return self._paginate("/courses", {
            "enrollment_state": "active",
            "include[]": "term",
            "state[]": "available",
        })

    def modules(self, course_id) -> list:
        return self._paginate(f"/courses/{course_id}/modules")

    def module_items(self, course_id, module_id) -> list:
        return self._paginate(
            f"/courses/{course_id}/modules/{module_id}/items",
            {"include[]": "content_details"},
        )

    def page(self, course_id, page_url) -> dict:
        return self._get(f"/courses/{course_id}/pages/{page_url}").json()

    def file(self, course_id, file_id) -> dict:
        return self._get(f"/courses/{course_id}/files/{file_id}").json()

    def download(self, url: str) -> bytes:
        r = self.s.get(url, timeout=120)
        r.raise_for_status()
        return r.content
