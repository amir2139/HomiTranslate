"""Optional OCR support through a locally installed Tesseract executable.

HomiTranslate Studio does not bundle Tesseract and never uploads images. When Tesseract is
not installed the functions raise a clear error that the UI shows as "tool missing".
"""
import os
import subprocess
from pathlib import Path

from . import tools

DEFAULT_LANGS = {
    "fa": "fas", "en": "eng", "de": "deu", "fr": "fra", "es": "spa", "it": "ita",
    "ru": "rus", "ar": "ara", "tr": "tur", "ja": "jpn", "ko": "kor", "zh": "chi_sim",
    "pt": "por", "pl": "pol", "uk": "ukr", "nl": "nld", "sv": "swe", "cs": "ces",
}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif"}
MAX_IMAGE_BYTES = 25 * 1024 * 1024


class OcrUnavailable(RuntimeError):
    pass


def tesseract_path():
    return tools.which("tesseract")


def available():
    return bool(tesseract_path())


def lang_code(code):
    return DEFAULT_LANGS.get((code or "").lower(), code or "eng")


def list_languages(timeout=10):
    """Installed Tesseract language packs (['eng', 'fas', ...])."""
    path = tesseract_path()
    if not path:
        raise OcrUnavailable("Tesseract OCR is not installed. Install it separately to use the OCR studio.")
    try:
        proc = subprocess.run([path, "--list-langs"], capture_output=True, timeout=timeout, shell=False)
    except (OSError, subprocess.SubprocessError) as e:
        raise OcrUnavailable("could not run Tesseract: %s" % e)
    text = ((proc.stdout or b"") + b"\n" + (proc.stderr or b"")).decode("utf-8", "replace")
    langs = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("list of available") or " " in line:
            continue
        if line.replace("_", "").replace("-", "").isalnum():
            langs.append(line)
    return sorted(set(langs))


def parse_tsv(text):
    """Parse Tesseract TSV output into lines with average confidence and a text transcript."""
    rows = []
    lines = {}
    for line in (text or "").splitlines():
        parts = line.split("\t")
        if len(parts) < 12 or not parts[0].isdigit():
            continue
        level = int(parts[0])
        if level != 5:
            continue
        word = parts[11].strip()
        if not word:
            continue
        try:
            conf = float(parts[10])
        except ValueError:
            conf = -1.0
        key = (parts[2], parts[3], parts[4])
        rec = lines.setdefault(key, {"words": [], "confs": []})
        rec["words"].append(word)
        if conf >= 0:
            rec["confs"].append(conf)
        rows.append({"word": word, "conf": round(conf, 1), "left": int(parts[6] or 0),
                     "top": int(parts[7] or 0), "width": int(parts[8] or 0), "height": int(parts[9] or 0)})
    out_lines = []
    for key in sorted(lines, key=lambda k: (int(k[0] or 0), int(k[1] or 0), int(k[2] or 0))):
        rec = lines[key]
        conf = round(sum(rec["confs"]) / len(rec["confs"]), 1) if rec["confs"] else 0.0
        out_lines.append({"text": " ".join(rec["words"]), "confidence": conf,
                          "block": int(key[0] or 0), "par": int(key[1] or 0), "line": int(key[2] or 0)})
    return out_lines, rows


def recognize(path, lang="eng", psm=6, timeout=120):
    """Run Tesseract on one image file. Returns {text, lines, words, lang, psm, engine}."""
    p = Path(path)
    if not p.is_file():
        raise ValueError("image not found: %s" % path)
    if p.suffix.lower() not in IMAGE_EXT:
        raise ValueError("unsupported image type: %s" % p.suffix)
    size = p.stat().st_size
    if size > MAX_IMAGE_BYTES:
        raise ValueError("image is too large for OCR (%d MB, limit 25 MB)" % (size // 1048576))
    exe = tesseract_path()
    if not exe:
        raise OcrUnavailable("Tesseract OCR is not installed. Install it separately to use the OCR studio.")
    lang = lang_code(lang)
    psm = max(0, min(int(psm), 13))
    env = {**os.environ, "OMP_THREAD_LIMIT": "2"}
    try:
        proc = subprocess.run([exe, str(p), "stdout", "-l", lang, "--psm", str(psm)],
                              capture_output=True, timeout=timeout, shell=False, env=env)
    except subprocess.TimeoutExpired:
        raise OcrUnavailable("Tesseract timed out after %ds on this image" % timeout)
    except (OSError, subprocess.SubprocessError) as e:
        raise OcrUnavailable("could not run Tesseract: %s" % e)
    if proc.returncode != 0:
        err = (proc.stderr or b"").decode("utf-8", "replace").strip()[:300]
        raise OcrUnavailable("Tesseract failed: %s" % (err or ("exit code %d" % proc.returncode)))
    text = (proc.stdout or b"").decode("utf-8", "replace").replace("\r\n", "\n")
    return {"text": text.strip("\n"), "lang": lang, "psm": psm, "bytes": size}


def recognize_detailed(path, lang="eng", psm=6, timeout=120):
    """Like recognize() but also asks Tesseract for word confidences (TSV)."""
    p = Path(path)
    if not p.is_file():
        raise ValueError("image not found: %s" % path)
    if p.suffix.lower() not in IMAGE_EXT:
        raise ValueError("unsupported image type: %s" % p.suffix)
    if p.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError("image is too large for OCR (%d MB, limit 25 MB)" % (p.stat().st_size // 1048576))
    exe = tesseract_path()
    if not exe:
        raise OcrUnavailable("Tesseract OCR is not installed. Install it separately to use the OCR studio.")
    lang = lang_code(lang)
    psm = max(0, min(int(psm), 13))
    env = {**os.environ, "OMP_THREAD_LIMIT": "2"}
    try:
        proc = subprocess.run([exe, str(p), "stdout", "-l", lang, "--psm", str(psm), "tsv"],
                              capture_output=True, timeout=timeout, shell=False, env=env)
    except subprocess.TimeoutExpired:
        raise OcrUnavailable("Tesseract timed out after %ds on this image" % timeout)
    except (OSError, subprocess.SubprocessError) as e:
        raise OcrUnavailable("could not run Tesseract: %s" % e)
    if proc.returncode != 0:
        err = (proc.stderr or b"").decode("utf-8", "replace").strip()[:300]
        raise OcrUnavailable("Tesseract failed: %s" % (err or ("exit code %d" % proc.returncode)))
    lines, words = parse_tsv((proc.stdout or b"").decode("utf-8", "replace"))
    return {"lines": lines, "words": words, "lang": lang, "psm": psm,
            "text": "\n".join(l["text"] for l in lines)}
