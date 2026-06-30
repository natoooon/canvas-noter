import sys
import re
import click
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

import config as cfg
import auth
from canvas_client import CanvasSession
import organizer
from fetchers import page_fetcher, file_fetcher, video_fetcher, link_fetcher

console = Console()


def process_item(client, ytdlp_args, course_id, item, week_path, dry_run, pw_context=None):
    item_type = item.get("type", "")
    title = item.get("title", "Untitled")

    if item_type == "Page":
        _, embedded_videos, linked_files = page_fetcher.fetch_page(
            client, course_id, item, week_path, dry_run,
            playwright_context=pw_context
        )
        # Download any Panopto videos found embedded inside the page
        for i, vid_url in enumerate(embedded_videos):
            vid_title = f"{item.get('title', 'video')} - video {i+1}"
            video_fetcher.fetch_video(vid_url, vid_title, week_path,
                                      ytdlp_args, dry_run, playwright_context=pw_context)
        # Download readings (PDFs, slides) linked inside the page
        for fid in linked_files:
            try:
                file_fetcher.fetch_file_by_id(client, course_id, fid, week_path, dry_run)
            except Exception:
                pass

    elif item_type == "File":
        file_fetcher.fetch_file(client, course_id, item, week_path, dry_run)

    elif item_type in ("ExternalUrl", "ExternalTool"):
        url = item.get("external_url") or item.get("html_url", "")
        if video_fetcher.is_video_url(url) or item_type == "ExternalTool":
            video_fetcher.fetch_video(url, title, week_path, ytdlp_args,
                                      dry_run, playwright_context=pw_context)
        elif item_type == "ExternalUrl":
            link_fetcher.fetch_link(item, week_path, dry_run)


def process_course(client, ytdlp_args, course, week_filter, dry_run, pw_context=None):
    course_id = course.get("id")
    course_name = course.get("name", f"Course {course_id}")
    console.rule(f"[bold cyan]{course_name}")

    modules = client.modules(course_id)
    if not modules:
        console.print("  [yellow]No modules found.[/yellow]")
        return

    course_path = organizer.course_folder(course)

    for idx, module in enumerate(modules, start=1):
        week_path = organizer.week_folder(course_path, module, idx)
        week_label = week_path.name

        if week_filter is not None:
            m = re.search(r"Week (\d+)", week_label)
            if not m or int(m.group(1)) != week_filter:
                continue

        items = client.module_items(course_id, module.get("id"))
        items = [i for i in items if i.get("type") not in ("SubHeader",)]
        if not items:
            continue

        console.print(f"\n  [bold]{week_label}[/bold] — {len(items)} items")

        with Progress(
            SpinnerColumn(), TextColumn("    {task.description}"),
            BarColumn(bar_width=30), TaskProgressColumn(),
            console=console, transient=True,
        ) as progress:
            task = progress.add_task("Downloading...", total=len(items))
            for item in items:
                title = item.get("title", "?")
                progress.update(task, description=f"[dim]{title[:48]}[/dim]")
                try:
                    process_item(client, ytdlp_args, course_id, item, week_path, dry_run, pw_context)
                except Exception as e:
                    console.print(f"    [red]Error on '{title}': {e}[/red]")
                progress.advance(task)

        # Write a helper file so the user knows what to paste into Claude chat
        if not dry_run:
            hint = week_path / "HOW TO GET NOTES.txt"
            hint.write_text(
                f"To get notes on this week's content:\n\n"
                f"1. Open any file in this folder (the .md files are the readable ones)\n"
                f"2. Select all the text, copy it\n"
                f"3. Go to your Claude chat\n"
                f"4. Paste it and type: 'Take detailed study notes on this'\n\n"
                f"You can also drag a PDF into the Claude chat window directly.\n",
                encoding="utf-8",
            )

    console.print(f"\n  [green]Done -> {course_path}[/green]")


@click.command()
@click.option("--auth", "auth_method", default=None,
              type=click.Choice(["cookies", "playwright"]),
              help="How to log in.")
@click.option("--course", "course_filter", default=None, help="Filter by course code/name.")
@click.option("--week", "week_filter", default=None, type=int, help="Only this week number.")
@click.option("--dry-run", is_flag=True, help="List what would be fetched, write nothing.")
def main(auth_method, course_filter, week_filter, dry_run):
    """Canvas Auto-Downloader — grabs all your course content into neat folders."""
    cfg.validate()

    method = auth_method or cfg.AUTH_METHOD

    if dry_run:
        console.print("[yellow]DRY RUN — no files will be written[/yellow]\n")

    console.print(f"[bold]Logging in[/bold] via [cyan]{method}[/cyan]...")
    try:
        session, ytdlp_args, pw_context, pw_browser, pw_instance = \
            auth.authenticate(method, cfg.BROWSER, console=console)
        client = CanvasSession(session)
        profile = client.verify()
    except auth.AuthError as e:
        console.print(f"[bold red]Login failed:[/bold red] {e}")
        sys.exit(1)

    console.print(f"[green]Logged in as[/green] {profile.get('name', 'you')}\n")

    courses = client.courses()
    if not courses:
        console.print("[yellow]No active courses found.[/yellow]")
        sys.exit(0)

    table = Table(title="Your Canvas courses", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Code", style="cyan")
    table.add_column("Name")
    for i, c in enumerate(courses, start=1):
        table.add_row(str(i), c.get("course_code", ""), c.get("name", ""))
    console.print(table)

    if course_filter:
        f = course_filter.lower()
        courses = [c for c in courses
                   if f in (c.get("course_code", "") or "").lower()
                   or f in (c.get("name", "") or "").lower()]
        if not courses:
            console.print(f"[red]No courses matched '{course_filter}'[/red]")
            sys.exit(1)
    else:
        console.print("\nWhich courses? Enter numbers (e.g. 1,3) or press Enter for all: ", end="")
        sel = input().strip()
        if sel:
            idx = [int(x) - 1 for x in sel.replace(" ", "").split(",") if x.isdigit()]
            courses = [courses[i] for i in idx if 0 <= i < len(courses)]

    console.print()
    try:
        for course in courses:
            process_course(client, ytdlp_args, course, week_filter, dry_run, pw_context)
    finally:
        # Close the Playwright browser now that we're done with videos
        if pw_context:
            try:
                pw_context.close()
            except Exception:
                pass
        if pw_browser:
            try:
                pw_browser.close()
            except Exception:
                pass
        if pw_instance:
            try:
                pw_instance.stop()
            except Exception:
                pass

    console.print("\n[bold green]All done![/bold green] Everything saved to:", cfg.OUTPUT_DIR)
    console.print("Open the [bold]notes[/bold] folder to find your content.")
    console.print("To get notes: copy any file's text into Claude chat and ask it to summarise.")


if __name__ == "__main__":
    main()
