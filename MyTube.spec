# -*- mode: python ; coding: utf-8 -*-

import os

from PyInstaller.utils.hooks import collect_submodules


datas = [
    ("ui/assets", "ui/assets"),
]

binaries = []
for binary_name in ("ffmpeg.exe", "deno.exe"):
    binary_path = f"vendor/bin/{binary_name}"
    if os.path.exists(binary_path):
        binaries.append((binary_path, "bin"))


a = Analysis(
    ["ui/app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=collect_submodules("yt_dlp"),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MyTube",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="ui/assets/app_icon.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="MyTube",
)
