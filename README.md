# My Tube 3

Minimal test version of a personal YouTube video downloader.

## Run

Console test version:

```powershell
python -m pip install -U -r requirements.txt
python .\download_youtube.py
```

UI test version:

```powershell
python .\ui\app.py
```

The UI asks for a YouTube URL, opens a folder picker, and can download either the best available video or the best available audio stream into the selected folder.

By default it prefers high-resolution VP9/H.264 over AV1 because YouTube AV1 streams are more likely to return `HTTP Error 403` in some environments.

The output extension can be `.mp4`, `.webm`, or `.mkv` depending on which best-quality streams YouTube provides. This avoids slow re-encoding and preserves quality.

For best quality, keep `ffmpeg` installed and available in `PATH`.

If YouTube returns `HTTP Error 403: Forbidden` or the script warns about a missing JavaScript runtime, install Deno and restart PowerShell:

```powershell
winget install DenoLand.Deno
```
