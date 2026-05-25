# MyTube

A small Windows desktop app for downloading YouTube videos or audio for personal use.

[Russian version / Русская версия](README.ru.md)

## Download

For regular use, download the latest Windows installer:

[Download MyTube.exe](https://github.com/andyyouastarr/MyTube_v3/releases/latest/download/MyTube.exe)

If the direct link does not work, open the latest release page and download `MyTube.exe` from Assets:

[Latest release](https://github.com/andyyouastarr/MyTube_v3/releases/latest)

## Source Code

Download the full source code as a ZIP archive:

[Download source code](https://github.com/andyyouastarr/MyTube_v3/archive/refs/heads/main.zip)

Or clone the repository:

```powershell
git clone https://github.com/andyyouastarr/MyTube_v3.git
cd MyTube_v3
```

## Features

- Download the best available YouTube video quality.
- Download audio only in the best available audio quality.
- Choose the save folder before each download.
- Desktop UI with progress, speed, and ETA.
- Bundled Windows installer with the app, assets, `ffmpeg`, and `deno`.

## Run From Source

Install dependencies:

```powershell
python -m pip install -U -r requirements.txt
```

Run the UI:

```powershell
python .\ui\app.py
```

Run the console test version:

```powershell
python .\download_youtube.py
```

## Build

Build the Windows app folder with `MyTube.exe`:

```powershell
python -m pip install -U -r requirements-build.txt
.\scripts\build_exe.ps1
```

Build the single-file installer:

```powershell
.\scripts\build_installer.ps1
```

The final installer is created at:

```text
release\MyTube.exe
```

The installer build requires Inno Setup.

## Notes

The app uses `yt-dlp` for downloading and `ffmpeg` for merging high-quality video/audio streams. YouTube changes its delivery behavior often, so keeping `yt-dlp` up to date is important when building from source.
