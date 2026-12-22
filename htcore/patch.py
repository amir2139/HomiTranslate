"""Patch packages: verified, self-describing bundles of translated files.

A patch is a zip with ``manifest.json`` and the rendered files. It never contains source
game files and never modifies anything until ``apply_patch`` is called with a destination
folder; applying over existing files requires an explicit flag and creates timestamped
backups first, so a failed install can be rolled back.
"""
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from . import __version__
from .pathsafe import UnsafePath, atomic_write_bytes, safe_join, zip_entries

PATCH_FORMAT = "homitranslate-patch"
PATCH_VERSION = 1

STATUS_TRANSLATED = ("done", "edited", "review", "approved")


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _safe_rel(rel):
    """Normalise a project-relative target path; refuse absolute paths and traversal."""
    if not isinstance(rel, str) or not rel.strip():
        raise UnsafePath("empty target path in patch")
    norm = rel.replace("\\", "/").strip()
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        raise UnsafePath("absolute path in patch: %s" % rel)
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts) or any(":" in p for p in parts):
        raise UnsafePath("unsafe path in patch: %s" % rel)
    return "/".join(parts)


def package_name(index, rel):
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", rel.replace("\\", "/").split("/")[-1]) or "file"
    return "files/%03d_%s" % (index + 1, base[:80])


def build_patch(project, out_path, file_ids=None, shape=False, note=""):
    """Render the project's files into a verified patch package. Returns the output Path."""
    files = project.files()
    if file_ids is not None:
        wanted = {int(i) for i in file_ids}
        files = [f for f in files if f["id"] in wanted]
    if not files:
        raise ValueError("no files selected for the patch")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    entries, rendered_files = [], []
    for i, f in enumerate(files):
        rel = _safe_rel(f["rel_path"])
        data, _doc = project.render_file(f["id"], shape=shape)
        pkg = package_name(i, rel)
        counts = project.counts(f["id"])
        translated = sum(counts.get(s, 0) for s in STATUS_TRANSLATED)
        entries.append({
            "id": f["id"], "path": rel, "source_path": f["rel_path"], "fmt": f["fmt"],
            "package_path": pkg, "sha256": _sha256(data), "size": len(data),
            "source_sha256": f.get("sha256") or "", "lines": counts.get("total", 0),
            "translated": translated, "complete": translated >= counts.get("total", 0) - counts.get("skip", 0),
        })
        rendered_files.append((pkg, data))

    qa_latest = project.latest_qa()
    manifest = {
        "format": PATCH_FORMAT, "version": PATCH_VERSION, "created_at": _iso(),
        "tool": "HomiTranslate Studio", "tool_version": __version__,
        "project": {
            "id": project.folder.name, "name": project.meta("name", ""),
            "game_name": project.meta("game_name", ""), "platform": project.meta("platform", ""),
            "engine": project.meta("engine", ""), "source_lang": project.meta("source_lang", ""),
            "target_lang": project.meta("target_lang", "") or project.meta("target", ""),
            "profile": project.meta("profile", ""),
        },
        "note": str(note or "")[:2000],
        "files": entries,
        "total_files": len(entries),
        "total_bytes": sum(len(d) for _, d in rendered_files),
        "complete": all(e["complete"] for e in entries),
        "qa": ({"total": qa_latest["total"], "summary": qa_latest["summary"]} if qa_latest else None),
    }

    fd, tmp = tempfile.mkstemp(prefix=".ht-patch-", suffix=".zip", dir=str(out_path.parent))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
            for pkg, data in rendered_files:
                zf.writestr(pkg, data)
        os.replace(tmp, out_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

    try:
        project.run("INSERT INTO exports(created_at, kind, path, manifest) VALUES(?,?,?,?)",
                    (time.time(), "patch", str(out_path.resolve()),
                     json.dumps({"sha256": _sha256(out_path.read_bytes()), "files": entries,
                                 "complete": manifest["complete"]}, ensure_ascii=False)))
        project.activity("patch", "Built patch %s (%d file(s))" % (out_path.name, len(entries)))
    except Exception:
        pass
    return out_path


def inspect_patch(path):
    """Verify a patch package (structure, manifest, every file hash). Never extracts to disk."""
    p = Path(path)
    if not p.is_file():
        raise ValueError("patch not found: %s" % path)
    try:
        entries = zip_entries(p, max_entries=5000)
    except zipfile.BadZipFile:
        raise ValueError("not a valid patch archive: %s" % p.name)
    names = {e["name"]: e for e in entries}
    if "manifest.json" not in names:
        raise ValueError("not a HomiTranslate patch: manifest.json is missing")
    if names["manifest.json"]["size"] > 2 * 1024 * 1024:
        raise ValueError("patch manifest is too large")
    errors = []
    with zipfile.ZipFile(p) as zf:
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            raise ValueError("invalid patch manifest: %s" % e)
        if not isinstance(manifest, dict) or manifest.get("format") != PATCH_FORMAT:
            raise ValueError("not a HomiTranslate patch (unknown format)")
        if int(manifest.get("version", 0)) != PATCH_VERSION:
            raise ValueError("unsupported patch version: %s" % manifest.get("version"))
        files = manifest.get("files")
        if not isinstance(files, list) or not files:
            raise ValueError("patch manifest lists no files")
        checked, seen_paths, seen_pkg = [], set(), set()
        for rec in files:
            if not isinstance(rec, dict):
                errors.append("malformed file record in manifest")
                continue
            try:
                rel = _safe_rel(rec.get("path"))
            except UnsafePath as e:
                errors.append(str(e))
                continue
            if rel.lower() in seen_paths:
                errors.append("duplicate target path in manifest: %s" % rel)
            seen_paths.add(rel.lower())
            pkg = rec.get("package_path")
            if pkg not in names or pkg == "manifest.json":
                errors.append("patch file missing from archive: %s" % pkg)
                checked.append({"path": rel, "ok": False, "errors": ["missing from archive"]})
                continue
            if pkg in seen_pkg:
                errors.append("package path reused: %s" % pkg)
            seen_pkg.add(pkg)
            if names[pkg]["size"] > 256 * 1024 * 1024:
                errors.append("patch entry too large: %s" % pkg)
                checked.append({"path": rel, "ok": False, "errors": ["entry too large"]})
                continue
            data = zf.read(pkg)
            sha = _sha256(data)
            ok = sha == rec.get("sha256") and len(data) == rec.get("size", len(data))
            if not ok:
                errors.append("hash mismatch for %s" % rel)
            checked.append({"path": rel, "package_path": pkg, "size": len(data), "sha256": sha, "ok": ok,
                            "complete": bool(rec.get("complete", True))})
    return {
        "path": str(p.resolve()), "file": p.name, "sha256": _sha256(p.read_bytes()),
        "manifest": manifest, "files": checked, "errors": errors,
        "ok": not errors, "complete": bool(manifest.get("complete", True)),
    }


def verify_patch(path):
    return inspect_patch(path)


def apply_patch(patch_path, dest_root, allow_overwrite=False, make_backup=True, timeout=None):
    """Apply a verified patch under dest_root. Existing files require allow_overwrite=True."""
    info = inspect_patch(patch_path)
    if not info["ok"]:
        raise ValueError("patch verification failed: %s" % "; ".join(info["errors"])[:400])
    dest_root = Path(dest_root)
    if not dest_root.is_dir():
        raise ValueError("destination folder not found: %s" % dest_root)
    manifest = info["manifest"]
    plan = []
    for rec in manifest["files"]:
        rel = _safe_rel(rec["path"])
        target = safe_join(dest_root, *rel.split("/"))
        if target.exists() and target.is_dir():
            raise ValueError("target path is a folder: %s" % rel)
        if target.exists() and not allow_overwrite:
            raise ValueError("target file already exists: %s (set allow_overwrite to replace it with a backup)" % rel)
        plan.append((rel, rec["package_path"], target))

    backups, written = [], []
    backup_root = None
    if make_backup:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup_root = dest_root / ".homitranslate" / "backups" / ("patch-" + stamp)
        n = 1
        while backup_root.exists():
            n += 1
            backup_root = dest_root / ".homitranslate" / "backups" / ("patch-%s-%d" % (stamp, n))
    try:
        with zipfile.ZipFile(patch_path) as zf:
            for rel, pkg, target in plan:
                if target.is_file():
                    bpath = None
                    if make_backup:
                        bpath = safe_join(backup_root, *rel.split("/"))
                        bpath.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(target, bpath)
                    backups.append({"path": rel, "backup": str(bpath) if bpath else None, "existed": True})
                else:
                    backups.append({"path": rel, "backup": None, "existed": False})
                data = zf.read(pkg)
                if _sha256(data) != next(r["sha256"] for r in manifest["files"] if _safe_rel(r["path"]) == rel):
                    raise ValueError("hash mismatch while applying %s" % rel)
                atomic_write_bytes(target, data)
                written.append(rel)
    except BaseException:
        # roll back anything already written, then re-raise
        for item in backups:
            target = safe_join(dest_root, *item["path"].split("/"))
            if item.get("backup") and Path(item["backup"]).is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item["backup"], target)
            elif item["path"] in written and target.is_file():
                try:
                    target.unlink()
                except OSError:
                    pass
        raise
    actual_backups = [b for b in backups if b.get("backup")]
    return {
        "applied": [{"path": rel, "dest": str(target)} for rel, pkg, target in plan],
        "backups": backups, "backup_dir": str(backup_root) if backup_root and actual_backups else None,
        "manifest": manifest,
    }


def rollback(dest_root, backups):
    """Restore files recorded by apply_patch. Entries without a backup are removed."""
    dest_root = Path(dest_root).resolve()
    backup_root = (dest_root / ".homitranslate" / "backups").resolve()
    restored = 0
    for item in backups or []:
        rel = _safe_rel(item.get("path"))
        target = safe_join(dest_root, *rel.split("/"))
        bpath = item.get("backup")
        if bpath:
            bpath = Path(bpath).resolve()
            if not str(bpath).lower().startswith(str(backup_root).lower() + os.sep):
                raise ValueError("backup file is outside the patch backup folder: %s" % item.get("backup"))
        if bpath and bpath.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bpath, target)
            restored += 1
        elif target.is_file():
            target.unlink()
            restored += 1
    return {"restored": restored}
