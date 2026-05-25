from __future__ import annotations

import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from shutil import which
from tkinter import Tk, filedialog

try:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
except ImportError:
    print("yt-dlp is not installed. Run: python -m pip install -r requirements.txt")
    sys.exit(1)


MIN_YT_DLP_VERSION = (2026, 3, 17)


def app_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))

    return Path(__file__).resolve().parent


def bundled_binary(name: str) -> str | None:
    candidates = [
        app_base_dir() / "bin" / name,
        Path(sys.executable).resolve().parent / "bin" / name,
    ]

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    return which(name)

FORMAT_ATTEMPTS = [
    (
        "bestvideo*[vcodec!*=av01]+bestaudio/best[vcodec!*=av01]/best",
        "best non-AV1 video and audio",
    ),
    (
        "bestvideo*+bestaudio/best",
        "best available video and audio",
    ),
    (
        "best[protocol^=m3u8]/best",
        "HLS fallback",
    ),
]

AUDIO_FORMAT_ATTEMPTS = [
    (
        "bestaudio/best",
        "best available audio",
    ),
]


def choose_directory() -> Path | None:
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    selected = filedialog.askdirectory(title="Choose a folder to save the video")
    root.destroy()

    if not selected:
        return None

    return Path(selected)


def installed_yt_dlp_version() -> tuple[int, int, int] | None:
    try:
        raw_version = version("yt-dlp")
    except PackageNotFoundError:
        return None

    parts = []
    for part in raw_version.split(".")[:3]:
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)

    return tuple((parts + [0, 0, 0])[:3])


def print_environment_notes() -> None:
    current_version = installed_yt_dlp_version()
    if current_version and current_version < MIN_YT_DLP_VERSION:
        current = ".".join(str(part) for part in current_version)
        minimum = ".".join(str(part) for part in MIN_YT_DLP_VERSION)
        print(f"Warning: yt-dlp {current} is old. Recommended: {minimum}+.")
        print("Update with: python -m pip install -U -r requirements.txt\n")

    if not bundled_binary("ffmpeg.exe"):
        print("Warning: ffmpeg was not found in PATH. High-quality video/audio merging may fail.\n")

    if not bundled_binary("deno.exe"):
        print("Warning: deno was not found in PATH.")
        print("YouTube may block or hide some formats without a JavaScript runtime.")
        print("Install on Windows with: winget install DenoLand.Deno\n")


ProgressCallback = Callable[[dict], None]
StatusCallback = Callable[[str], None]


def base_options(
    output_dir: Path,
    progress_callback: ProgressCallback | None = None,
    output_label: str | None = None,
) -> dict:
    label = f" [{output_label}]" if output_label else ""
    output_template = str(output_dir / f"%(title).200B [%(id)s]{label}.%(ext)s")

    options: dict = {
        "format_sort": ["res", "fps", "hdr:12", "codec:vp9.2:vp9:h264:av01", "br"],
        "outtmpl": output_template,
        "noplaylist": True,
        "windowsfilenames": True,
        "progress_hooks": [progress_callback or progress_hook],
        "continuedl": True,
        "retries": 10,
        "fragment_retries": 10,
        "extractor_retries": 5,
        "concurrent_fragment_downloads": 4,
        "http_chunk_size": 10 * 1024 * 1024,
        "socket_timeout": 30,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
    }

    ffmpeg_path = bundled_binary("ffmpeg.exe")
    if ffmpeg_path:
        options["ffmpeg_location"] = ffmpeg_path

    deno_path = bundled_binary("deno.exe")
    if deno_path:
        options["js_runtimes"] = {"deno": {"path": deno_path}}

    return options


def download_video(
    url: str,
    output_dir: Path,
    progress_callback: ProgressCallback | None = None,
    status_callback: StatusCallback | None = None,
) -> None:
    download_with_attempts(
        url=url,
        output_dir=output_dir,
        attempts=FORMAT_ATTEMPTS,
        progress_callback=progress_callback,
        status_callback=status_callback,
    )


def download_audio(
    url: str,
    output_dir: Path,
    progress_callback: ProgressCallback | None = None,
    status_callback: StatusCallback | None = None,
) -> None:
    download_with_attempts(
        url=url,
        output_dir=output_dir,
        attempts=AUDIO_FORMAT_ATTEMPTS,
        progress_callback=progress_callback,
        status_callback=status_callback,
        output_label="audio",
    )


def download_with_attempts(
    url: str,
    output_dir: Path,
    attempts: list[tuple[str, str]],
    progress_callback: ProgressCallback | None = None,
    status_callback: StatusCallback | None = None,
    output_label: str | None = None,
) -> None:
    last_error: Exception | None = None

    for format_selector, label in attempts:
        message = f"Trying {label}..."
        if status_callback:
            status_callback(message)
        else:
            print(f"\n{message}")

        options = base_options(output_dir, progress_callback, output_label)
        options["format"] = format_selector

        try:
            with YoutubeDL(options) as downloader:
                downloader.download([url])
            return
        except DownloadError as exc:
            last_error = exc
            if status_callback:
                status_callback(f"Attempt failed: {exc}")
            else:
                print(f"\nAttempt failed: {exc}")

    if last_error:
        raise last_error


def progress_hook(status: dict) -> None:
    if status["status"] == "downloading":
        percent = status.get("_percent_str", "").strip()
        speed = status.get("_speed_str", "").strip()
        eta = status.get("_eta_str", "").strip()
        parts = [part for part in (percent, speed, f"ETA {eta}" if eta else "") if part]
        print("\rDownloading: " + " | ".join(parts), end="", flush=True)
        return

    if status["status"] == "finished":
        print("\nDownload finished. Processing file...")


def main() -> int:
    print("YouTube video downloader")
    print("Use only for videos you have the right to download.\n")
    print_environment_notes()

    url = input("Paste YouTube video URL: ").strip()
    if not url:
        print("No URL provided.")
        return 1

    print("Choose a save folder in the dialog window...")
    output_dir = choose_directory()
    if output_dir is None:
        print("No folder selected.")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        download_video(url, output_dir)
    except Exception as exc:
        print(f"\nDownload failed: {exc}")
        return 1

    print(f"\nSaved to: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
