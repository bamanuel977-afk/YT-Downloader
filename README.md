# YT Downloader

A local Python web app with video inspection, available-resolution selection, estimated file sizes, and live download progress.

## Requirements
- Windows 10/11
- Python 3.12 (or Python 3.10+)
- FFmpeg installed and available on PATH for merging separate video/audio streams

Install FFmpeg in PowerShell:
```powershell
winget install Gyan.FFmpeg
```
Close and reopen PowerShell, then check `ffmpeg -version`.

## Run
1. Extract this folder.
2. Double-click `run_windows.bat`.
3. Wait for installation and server startup.
4. Open http://127.0.0.1:8000.
5. Paste a direct YouTube video URL, inspect it, select a detected quality, and download.

Manual setup:
```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Notes
- Only use this for content you own, have permission to download, or are otherwise legally allowed to save. Respect copyright and the platform's terms. This project does not bypass DRM, private-video restrictions, sign-in restrictions, or other access controls.
- Available resolutions depend on the source video. Separate audio/video streams may need FFmpeg to merge.
- Size is an estimate when the source reports approximate size; if the source provides no size, the app says so rather than inventing one.
- This starter stores jobs in memory and is intended for local use. Do not expose it publicly without authentication, rate limits, quotas, cleanup, and persistent job storage.
