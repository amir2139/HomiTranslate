"""Settings. API keys live only in config.local.json (git-ignored) and are redacted in public().

Existing configuration files keep working: missing keys are filled from DEFAULTS and unknown
keys are preserved. Saving is atomic.
"""
import copy
import json
import sys
from pathlib import Path

from .pathsafe import atomic_write_text


def is_frozen():
    """True when running from a PyInstaller executable."""
    return bool(getattr(sys, "frozen", False))


def app_dir():
    """Folder for user data (config.local.json, .homitranslate, output).

    In a packaged one-file exe this is the folder containing the exe, not the temporary
    extraction directory, so settings and projects survive between runs.
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def bundle_dir():
    """Folder containing bundled read-only resources (the UI files)."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


APP_DIR = app_dir()
BUNDLE_DIR = bundle_dir()
CONFIG_PATH = APP_DIR / "config.local.json"
DEFAULTS = {
    "backend": "ollama",          # ollama | llamacpp | openai | argos | mock
    "target": "fa",
    "source": "auto",
    "profile": "natural",         # style profile id (see htcore/profiles.py)
    "batch": 30,
    "context": 3,
    "shape": False,
    "temperature": 0.2,
    "timeout": 600,
    "retries": 3,
    "ollama": {"url": "http://127.0.0.1:11434", "model": "gemma3:4b", "num_ctx": 8192},
    "llamacpp": {"base_url": "http://127.0.0.1:8080/v1", "model": "", "api_key": ""},
    "openai": {"base_url": "https://api.deepseek.com", "api_key": "", "model": "deepseek-chat", "proxy": ""},
    "argos": {"from_code": "en"},
    "studio": {"ui_lang": "fa", "theme": "dark", "workspace": ".homitranslate"},
    "ocr": {"lang": "eng", "psm": 6},
}
SECRET_KEYS = {"api_key"}


def _merge(base, over):
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load(path=CONFIG_PATH):
    cfg = copy.deepcopy(DEFAULTS)
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            _merge(cfg, data)
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg, path=CONFIG_PATH):
    atomic_write_text(path, json.dumps(cfg, ensure_ascii=False, indent=2))
    return Path(path)


def _redact(obj):
    if isinstance(obj, dict):
        for k in list(obj.keys()):
            if k in SECRET_KEYS:
                obj[k] = ""
            elif isinstance(obj[k], dict):
                _redact(obj[k])
    return obj


def _has_keys(obj, prefix=()):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in SECRET_KEYS:
                out[".".join(prefix + (k,))] = bool(v)
            elif isinstance(v, dict):
                out.update(_has_keys(v, prefix + (k,)))
    return out


def public(cfg):
    """Copy safe to send to the browser: keys are replaced by has_key flags."""
    c = copy.deepcopy(cfg)
    flags = _has_keys(c)
    _redact(c)
    c["openai"]["has_key"] = flags.get("openai.api_key", False)
    c["llamacpp"]["has_key"] = flags.get("llamacpp.api_key", False)
    c.setdefault("secret_flags", flags)
    return c


def _strip_empty_keys(new):
    """An empty api_key in a browser update means 'keep the saved one'."""
    if not isinstance(new, dict):
        return new
    out = {}
    for k, v in new.items():
        if k == "has_key" or k == "secret_flags" or k == "active" or k == "installed":
            continue
        if isinstance(v, dict):
            out[k] = _strip_empty_keys(v)
        elif k in SECRET_KEYS and not v:
            continue
        else:
            out[k] = v
    return out


def update(cfg, new, path=CONFIG_PATH):
    """Apply browser changes; empty api_key / redacted flags never erase saved secrets."""
    clean = _strip_empty_keys(copy.deepcopy(new))
    _merge(cfg, clean)
    save(cfg, path)
    return cfg


def workspace(cfg=None):
    """Local workspace folder for uploads, projects, caches and patches."""
    rel = ((cfg or {}).get("studio") or {}).get("workspace") or ".homitranslate"
    p = Path(rel)
    return p if p.is_absolute() else APP_DIR / p
