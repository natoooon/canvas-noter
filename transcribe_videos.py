"""Transcribe any video/audio files into text.

Use this with your Canvas Assistant extension:
  1. Download a lecture video with the extension
  2. Drop it into the matching week folder, OR into the
     "VIDEOS TO TRANSCRIBE" folder next to this script
  3. Run this — every video gets a _transcript.md next to it

Whisper runs locally on your computer, so it's free and private.
"""
import sys
from pathlib import Path
from rich.console import Console

from fetchers.video_fetcher import _transcribe
from config import OUTPUT_DIR

console = Console()

VIDEO_EXTS = {
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".ts",
    ".m4a", ".mp3", ".aac", ".wav", ".flac", ".ogg", ".opus",
}

DROP_FOLDER = Path("VIDEOS TO TRANSCRIBE")


def find_videos() -> list[Path]:
    roots = [Path(OUTPUT_DIR), DROP_FOLDER]
    files: list[Path] = []
    for root in roots:
        if root.exists():
            for f in root.rglob("*"):
                if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
                    files.append(f)
    # Skip anything already transcribed
    return [f for f in files if not f.with_name(f.stem + "_transcript.md").exists()]


def pick_model() -> str:
    console.print("[bold]Which quality?[/bold]")
    console.print("  [cyan]1[/cyan] = small  (faster — good for clear speakers)")
    console.print("  [cyan]2[/cyan] = medium (slower — better for strong accents / messy audio)")
    console.print("Type 1 or 2 (or press Enter for small): ", end="")
    try:
        choice = input().strip()
    except EOFError:
        choice = ""
    return "medium" if choice == "2" else "small"


def main():
    DROP_FOLDER.mkdir(exist_ok=True)
    videos = find_videos()

    if not videos:
        console.print("[yellow]No new video or audio files found.[/yellow]\n")
        console.print("How to use this:")
        console.print("  1. Download a lecture with your Canvas Assistant extension")
        console.print(f'  2. Put the video file in the [bold]"{DROP_FOLDER}"[/bold] folder')
        console.print("     (or directly into the right week folder inside 'notes')")
        console.print("  3. Run this again\n")
        return

    console.print(f"[bold]Found {len(videos)} file(s) to transcribe.[/bold]\n")
    model = pick_model()
    console.print(f"\nUsing the [bold]{model}[/bold] model.")
    console.print("[dim]First time with a model downloads it once (small ~0.5GB, medium ~1.5GB).[/dim]\n")

    for i, video in enumerate(videos, start=1):
        console.print(f"[cyan]({i}/{len(videos)})[/cyan] {video.name}")
        console.print("  [dim]transcribing — a long lecture can take several minutes...[/dim]")
        try:
            transcript = _transcribe(video, model=model)
        except Exception as e:
            console.print(f"  [red]Failed: {e}[/red]\n")
            continue

        out = video.with_name(video.stem + "_transcript.md")
        out.write_text(
            f"# {video.stem} — transcript\n\n{transcript}\n",
            encoding="utf-8",
        )
        console.print(f"  [green]Saved -> {out.name}[/green]\n")

    console.print("[bold green]Done![/bold green] Transcripts are saved next to each video.")
    console.print("To get notes: copy a transcript's text into Claude chat and ask for notes.")


if __name__ == "__main__":
    main()
