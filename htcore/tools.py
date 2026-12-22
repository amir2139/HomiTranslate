"""Optional external tool detection. Nothing is bundled, installed or downloaded here.

HomiTranslate Studio works without these tools; features that need one show a clear
"not installed" message with the official name and purpose. Commands are always executed
as argument lists (never through a shell).
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = {
    "java": {
        "label": "Java runtime", "purpose": "Required by apktool, apksigner and zipalign.",
        "install": {"windows": "https://adoptium.net/", "linux": "sudo apt install default-jre",
                    "mac": "brew install openjdk"}, "url": "https://adoptium.net/",
        "args": ["-version"],
    },
    "apktool": {
        "label": "Apktool", "purpose": "Decode APK resources to text files and rebuild the APK.",
        "install": {"windows": "https://apktool.org/docs/install", "linux": "sudo apt install apktool",
                    "mac": "brew install apktool"}, "url": "https://apktool.org/",
        "args": ["--version"],
    },
    "aapt": {
        "label": "Android Asset Packaging Tool", "purpose": "Read APK metadata / binary manifest.",
        "install": {"windows": "Install Android SDK build-tools", "linux": "sudo apt install aapt",
                    "mac": "brew install aapt"}, "url": "https://developer.android.com/tools/releases/build-tools",
        "args": ["version"],
    },
    "apksigner": {
        "label": "apksigner", "purpose": "Verify or sign a rebuilt APK with your own keystore.",
        "install": {"windows": "Install Android SDK build-tools", "linux": "sudo apt install apksigner",
                    "mac": "brew install apksigner"}, "url": "https://developer.android.com/tools/apksigner",
        "args": ["--version"],
    },
    "zipalign": {
        "label": "zipalign", "purpose": "Align a rebuilt APK before signing.",
        "install": {"windows": "Install Android SDK build-tools", "linux": "sudo apt install zipalign",
                    "mac": "brew install zipalign"}, "url": "https://developer.android.com/tools/zipalign",
        "args": [],
    },
    "adb": {
        "label": "Android Debug Bridge", "purpose": "Install and test your patched APK on a device you own.",
        "install": {"windows": "Install Android SDK platform-tools", "linux": "sudo apt install adb",
                    "mac": "brew install android-platform-tools"}, "url": "https://developer.android.com/tools/adb",
        "args": ["version"],
    },
    "tesseract": {
        "label": "Tesseract OCR", "purpose": "Recognize text in screenshots (optional OCR studio).",
        "install": {"windows": "https://github.com/UB-Mannheim/tesseract/wiki", "linux": "sudo apt install tesseract-ocr",
                    "mac": "brew install tesseract"}, "url": "https://github.com/tesseract-ocr/tesseract",
        "args": ["--version"],
    },
    "msgfmt": {
        "label": "GNU msgfmt", "purpose": "Compile translated gettext PO files to binary MO files.",
        "install": {"windows": "Install gettext-tools", "linux": "sudo apt install gettext",
                    "mac": "brew install gettext"}, "url": "https://www.gnu.org/software/gettext/",
        "args": ["--version"],
    },
}


def which(name, extra=None):
    """Return the absolute path of an executable, or None."""
    if not name:
        return None
    p = Path(str(name))
    if p.is_file():
        return str(p)
    found = shutil.which(str(name))
    if found:
        return found
    exe = name + (".exe" if os.name == "nt" else "")
    for folder in list(extra or []) + os.environ.get("PATH", "").split(os.pathsep):
        cand = Path(folder) / exe
        try:
            if cand.is_file():
                return str(cand)
        except OSError:
            continue
    return None


def _run_version(path, args, timeout=6):
    """Best-effort version string. Never raises; returns '' when the tool refuses."""
    if not args:
        return ""
    try:
        proc = subprocess.run([path] + list(args), capture_output=True, timeout=timeout,
                              shell=False, env={**os.environ, "LC_ALL": "C"})
        raw = (proc.stdout or b"") + b"\n" + (proc.stderr or b"")
        for line in raw.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if line and any(ch.isdigit() for ch in line):
                return line[:120]
        text = raw.decode("utf-8", "replace").strip().splitlines()
        return text[0][:120] if text else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def detect(names=None, extra_paths=None, versions=True):
    """Detect external tools. Returns {name: {name, label, purpose, installed, path, version, hint}}."""
    out = {}
    for name in (names or TOOLS.keys()):
        meta = TOOLS.get(name)
        if not meta:
            continue
        path = which(name, extra_paths)
        out[name] = {
            "name": name, "label": meta["label"], "purpose": meta["purpose"],
            "installed": bool(path), "path": path or "",
            "version": _run_version(path, meta.get("args"), timeout=5) if (path and versions) else "",
            "hint": meta["install"].get("windows" if os.name == "nt" else
                                         "mac" if sys.platform == "darwin" else "linux", ""),
            "url": meta.get("url", ""), "optional": True,
        }
    return out


def require(name, extra_paths=None):
    """Return the tool path or raise ValueError with an actionable message."""
    path = which(name, extra_paths)
    if not path:
        meta = TOOLS.get(name, {})
        hint = meta.get("install", {}).get(
            "windows" if os.name == "nt" else "mac" if sys.platform == "darwin" else "linux", "")
        raise ValueError("%s is not installed. Install it separately%s. HomiTranslate never downloads or "
                         "installs external tools automatically." % (name, (": " + hint) if hint else ""))
    return path
