"""Game folder inspection: engine detection with evidence, and safe file scanning.

Detection is heuristic. Every result carries the evidence that produced it, a confidence
level and the limitations the user should know about. Nothing here writes to the folder.
"""
import os
from pathlib import Path

from . import formats
from .pathsafe import looks_binary

SKIP_DIRS = {".git", ".svn", "node_modules", "__pycache__", ".homitranslate", "out", ".venv", "venv",
             "System Volume Information", "$RECYCLE.BIN"}
MAX_SCAN_FILES = 20000
MAX_TEXT_PROBE = 3000

# Files larger than this are unlikely to be text resources and are skipped by the scanner.
MAX_CANDIDATE_BYTES = 20 * 1024 * 1024


def _exists(root, *parts):
    return (root.joinpath(*parts)).exists()


def _glob(root, pattern, limit=3):
    out = []
    for p in root.glob(pattern):
        out.append(p)
        if len(out) >= limit:
            break
    return out


def detect_folder(path):
    """Return an engine detection report for a game folder."""
    root = Path(path)
    if not root.is_dir():
        raise ValueError("folder not found: %s" % path)
    cands = []

    # ------------------------------------------------------------ Ren'Py
    ev, score = [], 0
    if _exists(root, "game") and _glob(root, "game/*.rpy"):
        ev.append("game/*.rpy scripts found"); score += 50
    if _exists(root, "renpy") and _exists(root, "renpy", "common"):
        ev.append("renpy/ engine folder found"); score += 30
    if _exists(root, "game", "script_version.txt") or _exists(root, "script_version.txt"):
        ev.append("script_version.txt found"); score += 10
    if _glob(root, "*.sh") or _glob(root, "*.py") or _glob(root, "*.app"):
        ev.append("Ren'Py launcher files found"); score += 5
    if score >= 50:
        tl = sorted(root.glob("game/tl/*/*.rpy"))[:200]
        if tl:
            ev.append("%d existing translation file(s) under game/tl" % len(tl)); score += 15
        cands.append({
            "engine": "renpy", "name": "Ren'Py", "score": score, "confidence": _conf(score),
            "evidence": ev,
            "supported": True,
            "resources": [p.relative_to(root).as_posix() for p in tl],
            "limitations": [
                "Only existing translation files (game/tl/<lang>/*.rpy) are translated directly.",
                "Generate them first with the official SDK: renpy <project> translate <language>.",
                "A Persian-capable font must be configured in the game's GUI.",
            ] if not tl else ["A Persian-capable font must be configured in the game's GUI."],
            "recommended_adapters": ["renpy"],
        })

    # ------------------------------------------------------------ RPG Maker MV / MZ
    is_mz = _exists(root, "js", "rmmz_core.js") or _exists(root, "www", "js", "rmmz_core.js")
    is_mv = _exists(root, "www", "js", "rpg_core.js") or _exists(root, "js", "rpg_core.js")
    data_dirs = [d for d in (root / "www" / "data", root / "data") if d.is_dir()
                 and any(d.glob("*.json"))]
    if (is_mv or is_mz) and data_dirs:
        ver = "MZ" if is_mz else "MV"
        eng = "rpgmaker-mz" if is_mz else "rpgmaker-mv"
        files = sorted(data_dirs[0].glob("*.json"))
        cands.append({
            "engine": eng, "name": "RPG Maker %s" % ver,
            "score": 90, "confidence": "high",
            "evidence": ["%s core script found" % ver, "data folder with %d JSON files" % len(files)],
            "supported": True,
            "resources": [p.relative_to(root).as_posix() for p in files[:300]],
            "limitations": [
                "Map events are translated only for Show Text / Show Choices / Scroll Text commands.",
                "Plugin-specific data structures may need manual review.",
                "Images and plugin parameters are not translated.",
            ],
            "recommended_adapters": ["rpgmaker"],
        })
    elif any((root / n).exists() for n in ("Game.rgssad", "Game.rgss2a", "Game.rgss3a")):
        cands.append({
            "engine": "rpgmaker-legacy", "name": "RPG Maker XP / VX / VX Ace", "score": 90,
            "confidence": "high",
            "evidence": ["encrypted RGSS archive found (Game.rgss*)"], "supported": False,
            "resources": [],
            "limitations": ["XP / VX / VX Ace store text inside encrypted RGSS archives. "
                            "Decrypting them is out of scope for HomiTranslate Studio."],
            "recommended_adapters": [],
        })

    # ------------------------------------------------------------ Unity
    ev, score = [], 0
    data_dirs = [d for d in root.iterdir() if d.is_dir() and d.name.endswith("_Data")] if root.is_dir() else []
    if data_dirs:
        ev.append("%s folder found" % data_dirs[0].name); score += 35
    for marker in ("UnityPlayer.dll", "GameAssembly.dll"):
        if _exists(root, marker):
            ev.append(marker + " found"); score += 25
    if _exists(root, "MonoBleedingEdge") or _exists(root, "mono"):
        ev.append("Mono runtime folder found"); score += 10
    for d in data_dirs[:1]:
        for sub in ("globalgamemanagers", "Managed", "StreamingAssets"):
            if (d / sub).exists():
                ev.append("%s/%s found" % (d.name, sub)); score += 5
    if score >= 40:
        cands.append({
            "engine": "unity", "name": "Unity", "score": score, "confidence": _conf(score),
            "evidence": ev, "supported": True,
            "resources": _find_text_resources(root),
            "limitations": [
                "Unity asset bundles (.assets / .bundle) are binary and are not modified directly.",
                "Text resources are found in StreamingAssets and through XUnity.AutoTranslator dumps (key=value).",
                "For asset-level editing use external tools such as XUnity.AutoTranslator or UABEA.",
            ],
            "recommended_adapters": ["kv", "csv", "json", "txt"],
        })

    # ------------------------------------------------------------ Godot
    ev, score = [], 0
    if _exists(root, "project.godot"):
        ev.append("project.godot found"); score += 70
    pcks = list(root.glob("*.pck")) + list(root.glob("**/*.pck"))
    if pcks:
        ev.append("Godot .pck archive found (%s)" % pcks[0].name); score += 45
    if _exists(root, "export_presets.cfg"):
        ev.append("export_presets.cfg found"); score += 10
    if score >= 45:
        cands.append({
            "engine": "godot", "name": "Godot", "score": score, "confidence": _conf(score),
            "evidence": ev,
            "supported": not (pcks and not _exists(root, "project.godot")),
            "resources": _find_text_resources(root),
            "limitations": [
                "CSV and PO translation files are supported directly.",
                "Packed (.pck) games must be extracted first with GDRE Tools; binary .translation files are not edited.",
            ],
            "recommended_adapters": ["csv", "po"],
        })

    # ------------------------------------------------------------ Unreal Engine
    ev, score = [], 0
    if list(root.glob("**/Content/Paks/*.pak"))[:1] or list(root.glob("*.pak"))[:1]:
        ev.append(".pak archive found"); score += 35
    if _exists(root, "Engine") and any((root / "Engine").iterdir()):
        ev.append("Engine/ folder found"); score += 20
    if list(root.glob("*.uproject"))[:1] or list(root.glob("**/*.uproject"))[:1]:
        ev.append("Unreal project descriptor found"); score += 40
    if _glob(root, "*.locres") or list(root.glob("**/*.locres"))[:1]:
        ev.append(".locres localization resource found"); score += 25
    if score >= 35:
        cands.append({
            "engine": "unreal", "name": "Unreal Engine", "score": score, "confidence": _conf(score),
            "evidence": ev, "supported": False,
            "resources": [],
            "limitations": [
                ".pak and .locres files are binary and are not modified by HomiTranslate Studio.",
                "Use UnrealLocres to export .locres to CSV, translate the CSV here and import it back; "
                "repack .pak files with repak / UnrealPak.",
            ],
            "recommended_adapters": ["csv"],
        })

    # ------------------------------------------------------------ unknown
    if not cands:
        text_files = _find_text_resources(root)
        cands.append({
            "engine": "unknown", "name": "Unknown / generic folder", "score": 10, "confidence": "low",
            "evidence": ["no known engine marker was found"] + (
                ["%d text-like resource file(s) discovered" % len(text_files)] if text_files else []),
            "supported": bool(text_files), "resources": text_files,
            "limitations": [
                "No engine-specific adapter applies. Supported text formats inside the folder can still be imported.",
            ],
            "recommended_adapters": [],
        })

    cands.sort(key=lambda c: (-c["score"], c["engine"]))
    top = dict(cands[0])
    top["candidates"] = [{k: c[k] for k in ("engine", "name", "score", "confidence", "evidence")} for c in cands]
    top["folder"] = str(root.resolve())
    return top


def _conf(score):
    if score >= 60:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def _find_text_resources(root):
    out = []
    for rel, fmt, err in _walk_candidates(root):
        if fmt:
            out.append(rel)
            if len(out) >= 300:
                break
    return out


def _classify(root, rel, path, size):
    """Return (adapter id or None, reason when None)."""
    ext = path.suffix.lower()
    name = path.name.lower()
    if size > MAX_CANDIDATE_BYTES:
        return None, "file too large (%d MB)" % (size // 1048576)
    if ext not in formats.EXT:
        return None, "unsupported extension"
    fmt = formats.EXT[ext]
    if fmt == "xml":
        try:
            with open(path, "rb") as fh:
                head = fh.read(4096)
        except OSError:
            return None, "unreadable"
        if b"<resources" not in head:
            return None, "XML file is not Android <resources>"
        return "xml", ""
    if fmt == "renpy":
        parts = [p.lower() for p in Path(rel).parts]
        if "tl" not in parts:
            return None, "Ren'Py script (translation files under game/tl/ are the supported input)"
        return "renpy", ""
    if fmt == "json":
        try:
            with open(path, "rb") as fh:
                head = fh.read(512)
        except OSError:
            return None, "unreadable"
        if head.lstrip().startswith(b"%YAML"):
            return None, "Unity YAML asset"
        parts = [p.lower() for p in Path(rel).parts]
        if "data" in parts and (name.endswith(".json")):
            # RPG Maker style: data folder next to js/ or beside System.json
            siblings = {"system.json", "actors.json", "items.json", "map001.json"}
            if name in siblings or any((p / "js" / "rpg_core.js").exists() or (p / "js" / "rmmz_core.js").exists()
                                       for p in [path.parent, path.parent.parent, path.parent.parent.parent]):
                return "rpgmaker", ""
        return "json", ""
    if fmt == "csv" and size > MAX_CANDIDATE_BYTES:
        return None, "file too large"
    return fmt, ""


def _walk_candidates(root, max_files=MAX_SCAN_FILES):
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in sorted(filenames):
            count += 1
            if count > max_files:
                return
            p = Path(dirpath) / fn
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size == 0:
                yield p.relative_to(root).as_posix(), None, "empty file"
                continue
            fmt, reason = _classify(root, p.relative_to(root), p, size)
            if fmt is None:
                yield p.relative_to(root).as_posix(), None, reason
                continue
            # cheap binary safety check
            try:
                with open(p, "rb") as fh:
                    head = fh.read(1024)
            except OSError:
                yield p.relative_to(root).as_posix(), None, "unreadable"
                continue
            if looks_binary(head):
                yield p.relative_to(root).as_posix(), None, "binary file"
                continue
            yield p.relative_to(root).as_posix(), fmt, ""


def scan_folder(root, max_results=2000):
    """Scan a folder for translatable resources without reading whole files."""
    root = Path(root)
    if not root.is_dir():
        raise ValueError("folder not found: %s" % root)
    files, skipped, total_bytes = [], [], 0
    for rel, fmt, reason in _walk_candidates(root):
        if fmt:
            size = (root / rel).stat().st_size
            total_bytes += size
            if len(files) < max_results:
                files.append({"path": rel, "format": fmt, "bytes": size,
                              "adapter": formats.ADAPTERS.get(fmt, {}).get("title", fmt)})
        elif len(skipped) < 80:
            skipped.append({"path": rel, "reason": reason})
    return {"root": str(root.resolve()), "files": files, "count": len(files), "bytes": total_bytes,
            "skipped": skipped,
            "estimated_chars": int(total_bytes * 0.55),
            "truncated": len(files) >= max_results}
