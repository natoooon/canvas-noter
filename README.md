# Canvas Noter

A free, local study tool for University of Auckland students. It logs into your
Canvas, downloads all your course content into tidy folders, transcribes lecture
videos into text, lets you add your own files, and gives you one search bar across
everything — so it's all ready to drop into a Claude Project for study notes.

Everything runs **on your own computer**. Nothing is uploaded anywhere, and your
Canvas login never leaves your machine.

---

## What it does

- **Download** every page, reading (PDF/slides) and file from the courses you pick,
  organised into `notes/<course>/<week>/`
- **Transcribe** lecture videos into timestamped text (runs locally with Whisper)
- **Add your own files** — drop in PDFs, Word docs or slides under any class/week
- **Search** across all of it — pages, readings, transcripts and your own files
- A clean **website dashboard** to drive it all, with a browsable library

---

## Setup (one time)

### 1. Install Python
Download from [python.org/downloads](https://www.python.org/downloads/) and run the
installer. **Tick "Add Python to PATH"** during install. That's the only thing you
need to install yourself — the app installs everything else automatically.

### 2. Get the app
Click the green **Code → Download ZIP** button on this page, then unzip it somewhere
easy like your Desktop.

---

## How to use it

Double-click **`OPEN WEBSITE`**. The first run installs what it needs (a few minutes),
then your browser opens with the dashboard. Keep the black window open while you use it.

- **Download tab** — log into Canvas in the pop-up, pick your courses, done
- **Transcribe tab** — drop in lecture videos to get transcripts
- **Add files tab** — file your own PDFs/notes under a class and week
- **Library** — browse everything, with search at the top

There are also one-click helpers: `START HERE` (download via a simple terminal),
`TRANSCRIBE VIDEOS`, and `DIAGNOSE READINGS` (troubleshooting).

---

## Notes

- **Auckland-specific:** Canvas is set to `canvas.auckland.ac.nz`. Other universities
  would need that changed in `.env`.
- **Lecture videos:** Auckland's Panopto recordings are easiest to grab with a browser
  extension, then transcribe them here. See the Transcribe tab.
- **Your data stays yours:** your login, downloads and notes are all kept locally and
  are never committed or shared (see `.gitignore`).

---

## Privacy & safety

This tool uses *your own* Canvas login to fetch *your own* course content — the same
thing you'd see in a browser. Your session cookies and downloaded files live only on
your computer. If you fork or share this repo, the `.gitignore` keeps all personal
files (`.env`, `cookies.txt`, `auth_state.json`, `notes/`) out of git.
