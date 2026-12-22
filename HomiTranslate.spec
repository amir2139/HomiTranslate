# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for HomiTranslate Studio (one-file Windows executable).
# Build with:  pyinstaller --noconfirm --clean HomiTranslate.spec
# or run:      powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
from pathlib import Path

ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "htcore" / "ui"), "htcore/ui"),
]

a = Analysis(
    [str(ROOT / "homitranslate.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pydoc", "test", "lib2to3"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="HomiTranslate",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "HomiTranslate.ico"),
    version=str(ROOT / "packaging" / "version_info.txt"),
)
