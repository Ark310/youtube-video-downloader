"""Simple YouTube video / playlist downloader (Tkinter GUI on top of yt-dlp)."""
import json
import os
import queue
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import yt_dlp
from yt_dlp.utils import sanitize_filename

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")

QUALITIES = {
    "Best available": "bv*+ba/b",
    "1080p": "bv*[height<=1080]+ba/b[height<=1080]/b",
    "720p": "bv*[height<=720]+ba/b[height<=720]/b",
    "480p": "bv*[height<=480]+ba/b[height<=480]/b",
    "Audio only (MP3)": "ba/b",
}
BROWSERS = ["None", "firefox", "chrome", "edge", "brave"]


class Abort(Exception):
    """Raised from the progress hook to cancel the current download."""


def fmt_dur(seconds):
    if not seconds:
        return "--:--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def find_ffmpeg():
    """Use system ffmpeg if present, else copy the one bundled with imageio-ffmpeg into ./bin."""
    if shutil.which("ffmpeg"):
        return None
    local = os.path.join(APP_DIR, "bin", "ffmpeg.exe")
    if not os.path.exists(local):
        try:
            import imageio_ffmpeg
            os.makedirs(os.path.dirname(local), exist_ok=True)
            shutil.copy(imageio_ffmpeg.get_ffmpeg_exe(), local)
        except Exception:
            return None
    return local


class App:
    def __init__(self, root):
        self.root = root
        root.title("YouTube Downloader")
        root.geometry("950x560")
        root.minsize(700, 400)

        self.ffmpeg = find_ffmpeg()
        self.items = {}            # iid -> item dict
        self.order = []            # iids in queue order
        self.lock = threading.Lock()
        self.ui = queue.Queue()    # callables to run on the Tk thread
        self.stop_evt = threading.Event()
        self.pause_evt = threading.Event()
        self.worker = None

        s = self.load_settings()
        self.url_var = tk.StringVar()
        self.folder_var = tk.StringVar(value=s.get("folder", os.path.join(os.path.expanduser("~"), "Downloads", "YouTube")))
        self.quality_var = tk.StringVar(value=s.get("quality", "Best available"))
        self.subfolder_var = tk.BooleanVar(value=s.get("subfolder", True))
        self.browser_var = tk.StringVar(value=s.get("browser", "None"))

        self.build_ui()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.poll()
        if not self.ffmpeg and not shutil.which("ffmpeg"):
            self.status.set("Warning: ffmpeg not found - high quality merging and MP3 will fail.")

    # ---------- UI ----------
    def build_ui(self):
        pad = {"padx": 6, "pady": 4}
        top = ttk.Frame(self.root)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Video / Playlist URL:").pack(side="left")
        entry = ttk.Entry(top, textvariable=self.url_var)
        entry.pack(side="left", fill="x", expand=True, padx=6)
        entry.bind("<Return>", lambda e: self.add_url())
        entry.focus()
        ttk.Button(top, text="Download", command=self.add_url).pack(side="left")

        opts = ttk.Frame(self.root)
        opts.pack(fill="x", **pad)
        ttk.Label(opts, text="Save to:").pack(side="left")
        ttk.Entry(opts, textvariable=self.folder_var, width=45).pack(side="left", padx=4)
        ttk.Button(opts, text="Browse...", command=self.browse).pack(side="left")
        ttk.Label(opts, text="  Quality:").pack(side="left")
        ttk.Combobox(opts, textvariable=self.quality_var, values=list(QUALITIES), state="readonly", width=17).pack(side="left", padx=4)
        ttk.Checkbutton(opts, text="Playlist in own folder", variable=self.subfolder_var).pack(side="left", padx=6)
        ttk.Label(opts, text="Cookies:").pack(side="left")
        ttk.Combobox(opts, textvariable=self.browser_var, values=BROWSERS, state="readonly", width=8).pack(side="left", padx=4)

        ctl = ttk.Frame(self.root)
        ctl.pack(fill="x", **pad)
        self.pause_btn = ttk.Button(ctl, text="Pause", command=self.toggle_pause)
        self.pause_btn.pack(side="left")
        ttk.Button(ctl, text="Stop", command=self.stop).pack(side="left", padx=4)
        ttk.Button(ctl, text="Start / Resume queue", command=self.start).pack(side="left")
        ttk.Button(ctl, text="Remove selected", command=self.remove_selected).pack(side="left", padx=4)
        ttk.Button(ctl, text="Clear finished", command=self.clear_done).pack(side="left")
        ttk.Button(ctl, text="Open folder", command=self.open_folder).pack(side="right")

        frame = ttk.Frame(self.root)
        frame.pack(fill="both", expand=True, **pad)
        cols = ("title", "length", "status", "folder")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="extended")
        for col, text, width, stretch in [("title", "Title", 430, True), ("length", "Length", 70, False),
                                          ("status", "Status", 170, False), ("folder", "Saved to", 200, True)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, stretch=stretch, anchor="w" if stretch else "center")
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.open_item)
        self.tree.bind("<Delete>", lambda e: self.remove_selected())

        bottom = ttk.Frame(self.root)
        bottom.pack(fill="x", side="bottom")
        self.progress = ttk.Progressbar(bottom, maximum=100)
        self.progress.pack(fill="x", padx=6, pady=(0, 2))
        self.status = tk.StringVar(value="Ready. Paste a video or playlist link and press Download.")
        ttk.Label(bottom, textvariable=self.status, relief="sunken", anchor="w").pack(fill="x", padx=6, pady=(0, 6))

    def browse(self):
        d = filedialog.askdirectory(initialdir=self.folder_var.get() or os.path.expanduser("~"))
        if d:
            self.folder_var.set(d)

    def open_folder(self):
        folder = self.folder_var.get()
        os.makedirs(folder, exist_ok=True)
        os.startfile(folder)

    def open_item(self, _event):
        iid = self.tree.focus()
        item = self.items.get(iid)
        if not item:
            return
        if item.get("file") and os.path.exists(item["file"]):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(item["file"])])
        elif os.path.isdir(item["folder"]):
            os.startfile(item["folder"])

    # ---------- thread -> UI plumbing ----------
    def post(self, fn):
        self.ui.put(fn)

    def poll(self):
        try:
            while True:
                self.ui.get_nowait()()
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def update_row(self, iid, **changes):
        item = self.items.get(iid)
        if not item:
            return
        item.update(changes)
        if self.tree.exists(iid):
            self.tree.item(iid, values=(item["title"], fmt_dur(item["duration"]), item["status"],
                                        os.path.basename(item["folder"]) or item["folder"]))
        self.refresh_summary()

    def refresh_summary(self, current=""):
        done = [i for i in self.items.values() if i["status"] == "Done"]
        total_len = sum(i["duration"] or 0 for i in done)
        summary = f"Downloaded {len(done)}/{len(self.items)}  |  Total length {fmt_dur(total_len)}"
        if current:
            summary += f"  |  {current}"
        self.status.set(summary)

    # ---------- queue management ----------
    def cookie_opts(self):
        b = self.browser_var.get()
        return {"cookiesfrombrowser": (b,)} if b and b != "None" else {}

    def add_url(self):
        url = self.url_var.get().strip()
        if not url:
            return
        self.url_var.set("")
        self.status.set(f"Reading {url} ...")
        args = (url, self.folder_var.get(), self.subfolder_var.get(), self.quality_var.get(), self.cookie_opts())
        threading.Thread(target=self.resolve, args=args, daemon=True).start()

    def resolve(self, url, folder, subfolder, quality, cookies):
        """Look up the link (fast, flat for playlists) and add one queue row per video."""
        try:
            opts = {"extract_flat": "in_playlist", "quiet": True, "no_warnings": True, "skip_download": True, **cookies}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except Exception as e:
            msg = str(e).replace("ERROR: ", "")
            self.post(lambda: messagebox.showerror("Could not read link", msg))
            self.post(self.refresh_summary)
            return

        if info.get("entries") is not None:
            entries = [e for e in info["entries"] if e]
            if subfolder:
                folder = os.path.join(folder, sanitize_filename(info.get("title") or "Playlist"))
        else:
            entries = [info]

        rows = []
        for e in entries:
            link = e.get("webpage_url") or e.get("url")
            if not link or not link.startswith("http"):
                link = f"https://www.youtube.com/watch?v={e.get('id')}"
            rows.append({"url": link, "title": e.get("title") or link, "duration": e.get("duration"),
                         "status": "Queued", "folder": folder, "quality": quality, "cookies": cookies, "file": None})
        self.post(lambda: self.add_rows(rows))

    def add_rows(self, rows):
        for row in rows:
            iid = self.tree.insert("", "end", values=())
            with self.lock:
                self.items[iid] = row
                self.order.append(iid)
            self.update_row(iid)
        self.start()

    def start(self):
        with self.lock:
            for item in self.items.values():
                if item["status"] in ("Stopped", "Paused"):
                    item["status"] = "Queued"
        for iid in list(self.order):
            self.update_row(iid)
        self.stop_evt.clear()
        self.pause_evt.clear()
        self.pause_btn.config(text="Pause")
        if not (self.worker and self.worker.is_alive()):
            self.worker = threading.Thread(target=self.run_queue, daemon=True)
            self.worker.start()

    def toggle_pause(self):
        if self.pause_evt.is_set():
            self.start()
        elif self.worker and self.worker.is_alive():
            self.pause_evt.set()
            self.pause_btn.config(text="Resume")

    def stop(self):
        self.stop_evt.set()
        self.pause_evt.clear()
        self.pause_btn.config(text="Pause")

    def remove_selected(self):
        with self.lock:
            for iid in self.tree.selection():
                if self.items[iid]["status"].startswith(("Downloading", "Merging", "Converting")):
                    continue
                self.tree.delete(iid)
                del self.items[iid]
                self.order.remove(iid)
        self.refresh_summary()

    def clear_done(self):
        with self.lock:
            for iid in [i for i in self.order if self.items[i]["status"] == "Done"]:
                self.tree.delete(iid)
                del self.items[iid]
                self.order.remove(iid)
        self.refresh_summary()

    # ---------- worker ----------
    def next_item(self):
        with self.lock:
            for iid in self.order:
                if self.items[iid]["status"] == "Queued":
                    return iid, dict(self.items[iid])
        return None, None

    def run_queue(self):
        while not self.stop_evt.is_set() and not self.pause_evt.is_set():
            iid, item = self.next_item()
            if not iid:
                break
            self.download(iid, item)
        self.post(lambda: self.progress.configure(value=0))
        if not self.stop_evt.is_set() and not self.pause_evt.is_set():
            self.post(lambda: self.refresh_summary("Queue finished"))

    def download(self, iid, item):
        def hook(d):
            if self.stop_evt.is_set() or self.pause_evt.is_set():
                raise Abort()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                pct = d.get("downloaded_bytes", 0) * 100 / total if total else 0
                speed = (d.get("speed") or 0) / 1048576
                part = "audio" if d.get("info_dict", {}).get("vcodec") == "none" else "video"
                text = f"Downloading {part} {pct:.0f}%"
                current = f"{item['title'][:50]}  {pct:.0f}%  {speed:.1f} MB/s  ETA {fmt_dur(d.get('eta'))}"
                self.post(lambda: (self.update_row(iid, status=text), self.progress.configure(value=pct),
                                   self.refresh_summary(current)))

        def pp_hook(d):
            if d["status"] == "started":
                label = "Converting..." if d.get("postprocessor") == "ExtractAudio" else "Merging..."
                self.post(lambda: self.update_row(iid, status=label))

        audio_only = item["quality"].startswith("Audio")
        opts = {
            "format": QUALITIES[item["quality"]],
            "outtmpl": os.path.join(item["folder"], "%(title)s [%(id)s].%(ext)s"),
            "progress_hooks": [hook],
            "postprocessor_hooks": [pp_hook],
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "windowsfilenames": True,
            "concurrent_fragment_downloads": 4,
            "retries": 10,
            "fragment_retries": 10,
            **item["cookies"],
        }
        if self.ffmpeg:
            opts["ffmpeg_location"] = self.ffmpeg
        if audio_only:
            opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
        else:
            opts["merge_output_format"] = "mp4"
            opts["format_sort"] = ["res", "ext:mp4:m4a"]   # highest resolution, prefer mp4-friendly streams

        self.post(lambda: self.update_row(iid, status="Starting..."))
        try:
            os.makedirs(item["folder"], exist_ok=True)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(item["url"], download=True)
            downloads = info.get("requested_downloads") or [{}]
            path = downloads[-1].get("filepath")
            self.post(lambda: self.update_row(iid, status="Done", file=path,
                                              title=info.get("title") or item["title"],
                                              duration=info.get("duration") or item["duration"]))
        except Exception as e:
            if self.pause_evt.is_set():
                status = "Paused"
            elif self.stop_evt.is_set():
                status = "Stopped"
            else:
                status = "Error: " + str(e).replace("ERROR: ", "").splitlines()[0][:120]
            self.post(lambda: self.update_row(iid, status=status))

    # ---------- settings ----------
    def load_settings(self):
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def on_close(self):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump({"folder": self.folder_var.get(), "quality": self.quality_var.get(),
                           "subfolder": self.subfolder_var.get(), "browser": self.browser_var.get()}, f, indent=2)
        except Exception:
            pass
        self.stop_evt.set()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
