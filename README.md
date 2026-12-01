# YouTube Video Downloader

> A small Windows desktop app for downloading a single video or a whole playlist. Paste a link and it queues every video and downloads them one by one, with quality presets, progress, pause/resume and MP3 extraction. It is a Tkinter GUI over yt-dlp in a single file.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![yt-dlp](https://img.shields.io/badge/yt--dlp-latest-red)
![ffmpeg](https://img.shields.io/badge/ffmpeg-merge%20%2F%20MP3-007808?logo=ffmpeg&logoColor=white)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-D97757?logo=anthropic&logoColor=white)

<!-- showcase:banner:start -->
> 🧭 Part of **Abdul Raqeeb Khatri's portfolio**: [📂 Hub](https://github.com/Ark310/portfolio) · [🌐 Site](https://portfolio.khatris.ca) · [💼 Experience](https://github.com/Ark310/experience)
<!-- showcase:banner:end -->

## Overview

A knowledge-base proof of concept needed a local corpus of public product and training videos to transcribe and index. Downloading a playlist one video at a time from the command line is tedious, and command-line tools are not friendly for non-developers. So this is a one-window app: paste a playlist link and walk away. The finished files land in a folder, one subfolder per playlist, ready for transcription (see [video-transcriber](https://github.com/Ark310/video-transcriber)).

<!-- showcase:why-impact:start -->
## 💡 Why I Built It

A knowledge-base proof of concept needed a local corpus of public product and training videos. Downloading playlists one video at a time from the command line was slow and unfriendly. So I built a one-window app: paste a playlist link and walk away.

## 📈 Impact

- Collected the video corpus for the knowledge-base POC, ready for local transcription with [video-transcriber](https://github.com/Ark310/video-transcriber).
- Flat extraction turns a whole playlist into one queue row per video in seconds, and those videos then download one by one with pause, resume and stop.
- **5** quality presets (up to best available, or MP3) and cookies from **4** browsers, in a single Python file. ffmpeg needs no setup.

`single file` · `playlist → queue`
<!-- showcase:why-impact:end -->

## Features

- **Video or playlist links**: playlists are resolved with yt-dlp's flat extraction, so a 200-video playlist shows up as 200 queue rows in seconds instead of minutes.
- **Sequential queue**: per-row status (Queued, Downloading video or audio %, Merging, Converting, Done, or the error), an overall progress bar, and speed and ETA for the current item. A running total shows how many videos are done and their combined length.
- **Pause, resume, stop**: the progress hook aborts the current transfer cleanly. Resume re-queues paused or stopped items, and yt-dlp continues partial files.
- **Quality presets**: Best available, 1080p, 720p, 480p, or Audio only (MP3, 192 kbps). Video is merged to MP4 with the highest resolution first and mp4/m4a streams preferred, so files play everywhere.
- **Playlist subfolders**: optionally put each playlist in its own folder, named after the playlist.
- **Browser cookies**: optionally borrow cookies from Firefox, Chrome, Edge or Brave for videos that need a signed-in session (e.g. age-restricted ones you can already watch).
- **Zero-setup ffmpeg**: uses the system ffmpeg if there is one, otherwise copies the binary bundled with `imageio-ffmpeg` into `./bin`.
- **Stays working**: `start.bat` upgrades yt-dlp on every launch, because YouTube changes often and an old yt-dlp is the usual cause of failures.
- **Remembers settings**: folder, quality, subfolder and cookie choice are saved to `settings.json` on close (git-ignored).
- **Queue housekeeping**: double-click a row to show the file in Explorer. Delete removes the selected rows, and you can clear finished items.

## Tech Stack

Python 3.11 · Tkinter/ttk · [yt-dlp](https://github.com/yt-dlp/yt-dlp) · ffmpeg via [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)

## Architecture

```
 URL ──► resolve thread (flat extract) ──► queue rows ──► worker thread ──► yt-dlp download
                                              ▲               │ progress / postprocessor hooks
                                              └── Tk thread ◄─┘ (callables posted to a queue,
                                                                 drained every 100 ms)
```

Worker threads never touch Tk directly. They post callables to a `queue.Queue`, and the Tk thread drains it every 100 ms, which keeps the GUI responsive and thread-safe.

## Getting Started

```bash
git clone https://github.com/Ark310/youtube-video-downloader.git
cd youtube-video-downloader
```

Double-click **`start.bat`**. It installs or upgrades `yt-dlp` and `imageio-ffmpeg`, then opens the window. Or run it manually:

```bash
pip install -r requirements.txt
pythonw yt_downloader.py
```

Tests (yt-dlp is stubbed, so nothing is downloaded):

```bash
python -m pytest -q
```

## Configuration

No config file is needed. Everything is set in the window. `settings.json` is written next to the script on close:

```json
{ "folder": "C:/Users/<you>/Downloads/YouTube", "quality": "Best available", "subfolder": true, "browser": "None" }
```

## Project Journey

Built in a single afternoon on 2026-10-19 (all files share that date, and the machine's Claude Code project for this folder is dated the same day). It was made to collect a video corpus for a knowledge-base POC. The design choices visible in the code are flat extraction so long playlists queue quickly, pause and stop raised from inside the progress hook, and a yt-dlp upgrade on every launch because YouTube breaks old versions.

History was reconstructed from file modification times. The folder wasn't under git.

## 🤖 Built with AI

- Built with **Claude Code** in a Claude Code project for this folder (2026-10-19). The session transcripts are not part of this export, so session and prompt counts are unknown.
- **1** source commit plus the portfolio commit, both with a `Co-Authored-By: Claude` trailer. 2 smoke tests were added for this release.

Designed and built by Abdul Raqeeb Khatri, with Claude Code and Codex as AI pair-programmers.

## ⚖️ Responsible use

Download only videos you own, that are licensed for download, or that you have permission to keep offline. Respect YouTube's Terms of Service and copyright. Browser cookies are read locally by yt-dlp and never leave your machine.

## License

MIT, see [LICENSE](LICENSE). yt-dlp is released under the Unlicense, and ffmpeg is LGPL/GPL.

<!-- showcase:footer:start -->
---

<p align="center"><a href="https://github.com/Ark310/portfolio">← Back to the portfolio hub</a> · <a href="https://portfolio.khatris.ca">Interactive site</a> · <a href="https://github.com/Ark310/experience">Experience</a></p>

**Related projects:** [Video Transcriber](https://github.com/Ark310/video-transcriber) · [Read AI Meeting Downloader](https://github.com/Ark310/readai-meeting-downloader) · [Enterprise Knowledge Platform](https://github.com/Ark310/enterprise-knowledge-platform)
<!-- showcase:footer:end -->

## Author

**Abdul Raqeeb Khatri** ([@Ark310](https://github.com/Ark310))
