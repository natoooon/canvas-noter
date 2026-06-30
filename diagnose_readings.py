"""Diagnostic: figure out why linked readings (PDFs in pages) aren't downloading.

Logs in fresh, finds one page that links readings, and tests each step of the
download out loud:  extract file id -> look up file -> download.
Run it once and send Claude the output.
"""
import auth
from canvas_client import CanvasSession
from fetchers.page_fetcher import _extract_linked_file_ids


def main():
    print("=" * 50)
    print("  READING DOWNLOAD DIAGNOSTIC")
    print("=" * 50)
    print("\nA browser will open. Log into Canvas, then press Enter here.\n")

    session, ytdlp_args, ctx, browser, pw = auth.via_playwright()
    try:
        c = CanvasSession(session)
        try:
            prof = c.verify()
            print(f"[OK] Logged in as {prof.get('name', 'you')}\n")
        except Exception as e:
            print(f"[FAIL] Not logged in: {e}")
            return

        courses = c.courses()
        course = next(
            (x for x in courses
             if "BUSINESS" in (x.get("course_code", "") + x.get("name", "")).upper()),
            courses[0] if courses else None,
        )
        if not course:
            print("[FAIL] No courses found.")
            return
        cid = course["id"]
        print(f"Course: {course.get('name')}\n")

        # Find the first page that links at least one reading
        target = None
        scanned = 0
        for mod in c.modules(cid):
            for it in c.module_items(cid, mod["id"]):
                if it.get("type") != "Page":
                    continue
                slug = it.get("page_url") or it.get("url", "").split("/pages/")[-1]
                try:
                    body = c.page(cid, slug).get("body") or ""
                except Exception as e:
                    print(f"  (couldn't load page '{it.get('title')}': {e})")
                    continue
                scanned += 1
                ids = _extract_linked_file_ids(body)
                if ids:
                    target = (it["title"], ids)
                    break
            if target:
                break

        print(f"Scanned {scanned} pages.")
        if not target:
            print("[RESULT] No pages link any readings. Either this course")
            print("         embeds readings differently, or there are none.")
            return

        title, ids = target
        print(f"\nFound readings on page: {title}")
        print(f"Linked file IDs: {ids}\n")

        for fid in ids[:3]:
            print(f"--- testing file {fid} ---")
            try:
                info = c.file(cid, fid)
            except Exception as e:
                print(f"  [FAIL] file lookup: {type(e).__name__}: {e}\n")
                continue
            print(f"  name        : {info.get('display_name')}")
            print(f"  content-type: {info.get('content-type')}")
            url = info.get("url")
            print(f"  download url: {'present' if url else 'MISSING (locked?)'}")
            if not url:
                print()
                continue
            try:
                data = c.download(url)
                print(f"  [OK] downloaded {len(data)} bytes\n")
            except Exception as e:
                print(f"  [FAIL] download: {type(e).__name__}: {e}\n")

        print("=" * 50)
        print("Copy everything above and send it to Claude.")
        print("=" * 50)
    finally:
        for closer in (getattr(ctx, "close", None),
                       getattr(browser, "close", None),
                       getattr(pw, "stop", None)):
            if closer:
                try:
                    closer()
                except Exception:
                    pass


if __name__ == "__main__":
    main()
    input("\nPress Enter to close...")
