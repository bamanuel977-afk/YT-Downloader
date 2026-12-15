# YT Downloader

A local Python web app with video inspection, available-resolution selection, estimated file sizes, and live download progress.

4. Open http://127.0.0.1:8000.
5. Paste a direct YouTube video URL, inspect it, select a detected quality, and download.


## Notes
- Only use this for content you own, have permission to download, or are otherwise legally allowed to save. Respect copyright and the platform's terms. This project does not bypass DRM, private-video restrictions, sign-in restrictions, or other access controls.
- Available resolutions depend on the source video. Separate audio/video streams may need FFmpeg to merge.
- Size is an estimate when the source reports approximate size; if the source provides no size, the app says so rather than inventing one.
- This starter stores jobs in memory and is intended for local use. Do not expose it publicly without authentication, rate limits, quotas, cleanup, and persistent job storage.
