@echo off
cd /d "%~dp0"
echo Updating yt-dlp (YouTube changes often, keeping it current avoids errors)...
python -m pip install -q --upgrade -r requirements.txt
start "" pythonw yt_downloader.py
