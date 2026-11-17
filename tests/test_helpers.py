"""Smoke tests for the pure helpers. yt_dlp is stubbed so no network or install is needed."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if "yt_dlp" not in sys.modules:
    yt = types.ModuleType("yt_dlp")
    utils = types.ModuleType("yt_dlp.utils")
    utils.sanitize_filename = lambda s: s
    yt.utils = utils
    yt.YoutubeDL = object
    sys.modules["yt_dlp"] = yt
    sys.modules["yt_dlp.utils"] = utils

import yt_downloader as app  # noqa: E402


def test_fmt_dur():
    assert app.fmt_dur(None) == "--:--"
    assert app.fmt_dur(0) == "--:--"
    assert app.fmt_dur(65) == "1:05"
    assert app.fmt_dur(3725) == "1:02:05"


def test_quality_presets_cap_height():
    assert app.QUALITIES["Best available"] == "bv*+ba/b"
    for label, height in (("1080p", 1080), ("720p", 720), ("480p", 480)):
        assert f"height<={height}" in app.QUALITIES[label]
    assert "None" in app.BROWSERS
