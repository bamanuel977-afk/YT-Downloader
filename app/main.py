from __future__ import annotations
import os, threading, uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import yt_dlp
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
DOWNLOADS = Path(os.getenv("DOWNLOAD_DIR", ROOT / "downloads")).resolve()
DOWNLOADS.mkdir(parents=True, exist_ok=True)
app = FastAPI(title="YT Downloader")
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "app" / "templates")
jobs: dict[str, dict[str, Any]] = {}
lock = threading.Lock()

class URLBody(BaseModel):
    url: str

class DownloadBody(BaseModel):
    url: str
    height: int

def checked_url(raw: str) -> str:
    url = raw.strip()
    p = urlparse(url)
    host = (p.hostname or "").lower()
    allowed = host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"}
    if p.scheme not in {"http", "https"} or not allowed:
        raise HTTPException(400, "Enter a valid YouTube video URL.")
    if host in {"youtube.com", "www.youtube.com", "m.youtube.com"} and not p.path.startswith(("/watch", "/shorts/", "/live/", "/embed/")):
        raise HTTPException(400, "Enter a direct video link, not a channel or playlist.")
    return url

def bytes_text(n):
    if n is None: return None
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB": return f"{n:.1f} {unit}"
        n /= 1024

def inspect(url: str):
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 20}) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(422, f"Could not read this video: {str(e)[:220]}")
    if not info or info.get("_type") == "playlist": raise HTTPException(422, "Use a single video URL, not a playlist.")
    heights = {}
    for f in info.get("formats", []):
        h = f.get("height")
        if not isinstance(h, int) or h < 144 or f.get("vcodec") == "none": continue
        size = f.get("filesize") or f.get("filesize_approx")
        heights.setdefault(h, []).append(int(size) if size else None)
    qualities = []
    for h in sorted(heights, reverse=True):
        known = [x for x in heights[h] if x]
        size = max(known) if known else None
        qualities.append({"height": h, "label": f"{h}p", "estimated_bytes": size, "estimated_size": bytes_text(size)})
    return {"id": str(info.get("id", "")), "title": info.get("title") or "Untitled video", "channel": info.get("channel") or info.get("uploader") or "Unknown channel", "duration": info.get("duration") or 0, "thumbnail": info.get("thumbnail"), "webpage_url": info.get("webpage_url") or url, "view_count": info.get("view_count"), "qualities": qualities}

@app.get("/" )
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )
@app.get("/api/health")
async def health(): return {"status": "ok"}

@app.post("/api/info")
async def video_info(body: URLBody): return inspect(checked_url(body.url))

def change_job(job_id: str, **data):
    with lock:
        if job_id in jobs: jobs[job_id].update(data)

def worker(job_id: str, url: str, height: int):
    folder = DOWNLOADS / job_id
    folder.mkdir(parents=True, exist_ok=True)
    def hook(d):
        if d.get("status") == "downloading":
            got = int(d.get("downloaded_bytes") or 0)
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            total = int(total) if total else None
            change_job(job_id, status="downloading", downloaded_text=bytes_text(got), total_text=bytes_text(total) or "Unknown", percent=round(got * 100 / total, 1) if total else None, speed_text=(bytes_text(d.get("speed")) + "/s") if d.get("speed") else "—", eta=d.get("eta"))
        elif d.get("status") == "finished":
            change_job(job_id, status="processing", percent=100, message="Preparing the final file…")
    fmt = f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/best[height<={height}][ext=mp4]/bestvideo[height<={height}]+bestaudio/best[height<={height}]"
    opts = {"format": fmt, "outtmpl": str(folder / "%(title).180B-%(id)s.%(ext)s"), "merge_output_format": "mp4", "noplaylist": True, "quiet": True, "no_warnings": True, "progress_hooks": [hook], "retries": 3, "fragment_retries": 3, "socket_timeout": 30}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([url])
        candidates = [p for p in folder.iterdir() if p.is_file() and not p.name.endswith((".part", ".ytdl", ".temp"))]
        if not candidates: raise RuntimeError("Download ended but output file was not found.")
        output = max(candidates, key=lambda p: p.stat().st_size)
        change_job(job_id, status="completed", percent=100, file_name=output.name, file_size_text=bytes_text(output.stat().st_size), download_url=f"/api/jobs/{job_id}/file", message="Your file is ready.")
    except Exception as e:
        change_job(job_id, status="error", message=str(e)[:350])

@app.post("/api/download")
async def start(body: DownloadBody):
    url = checked_url(body.url)
    if body.height < 144 or body.height > 4320: raise HTTPException(400, "Invalid resolution.")
    jid = uuid.uuid4().hex
    with lock:
        jobs[jid] = {"id": jid, "status": "queued", "percent": 0, "downloaded_text": "0 B", "total_text": "Unknown", "speed_text": "—", "eta": None, "message": "Download queued."}
    threading.Thread(target=worker, args=(jid, url, body.height), daemon=True).start()
    return {"job_id": jid}

@app.get("/api/jobs/{jid}")
async def status(jid: str):
    with lock:
        if jid not in jobs: raise HTTPException(404, "Job not found.")
        return dict(jobs[jid])

@app.get("/api/jobs/{jid}/file")
async def get_file(jid: str):
    with lock: job = jobs.get(jid)
    if not job or job.get("status") != "completed": raise HTTPException(404, "File is not ready.")
    folder = DOWNLOADS / jid
    path = folder / str(job.get("file_name", ""))
    if not path.is_file() or path.parent != folder: raise HTTPException(404, "File not found.")
    return FileResponse(path, filename=path.name, media_type="video/mp4" if path.suffix.lower() == ".mp4" else "application/octet-stream")
