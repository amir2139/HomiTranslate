"""Android APK inspection and optional external tool wrappers.

The APK itself is treated as a read-only zip: strings.xml resources are extracted as plain
text, translated, and written into a *decoded copy* (apktool output). HomiTranslate Studio
never modifies the original APK, never touches native libraries or DEX code, and does not
bundle apktool / Android SDK tools. Signing a rebuilt APK is always done by the user with
their own keystore.
"""
import hashlib
import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import formats, pathsafe
from .pathsafe import UnsafePath
from .protect import protect

MAX_XML_ENTRY_BYTES = 4 * 1024 * 1024
MAX_XML_TOTAL_BYTES = 64 * 1024 * 1024
MAX_XML_FILES = 800
MAX_TOOL_OUTPUT = 100_000

VALUES_XML_RE = re.compile(r"^res/values(?:-([A-Za-z0-9+_-]+))?/([^/]+\.xml)$")


class AndroidToolError(RuntimeError):
    pass


# ---------------------------------------------------------------- helpers
def tool_path(name, extra_paths=None):
    from . import tools
    return tools.which(name, extra_paths)


def _tool_or_error(name, extra_paths=None):
    path = tool_path(name, extra_paths)
    if not path:
        from . import tools
        meta = tools.TOOLS.get(name, {})
        hint = meta.get("install", {}).get("windows", "")
        raise AndroidToolError("%s is not installed.%s" % (
            name, (" Install it separately: " + hint) if hint else ""))
    return path


def _run(cmd, timeout=900, cwd=None):
    try:
        proc = subprocess.run([str(c) for c in cmd], capture_output=True, timeout=timeout,
                              shell=False, cwd=str(cwd) if cwd else None)
    except subprocess.TimeoutExpired:
        raise AndroidToolError("%s timed out after %ds" % (Path(str(cmd[0])).name, timeout))
    except OSError as e:
        raise AndroidToolError("could not run %s: %s" % (cmd[0], e))
    out = (proc.stdout or b"").decode("utf-8", "replace")[-MAX_TOOL_OUTPUT:]
    err = (proc.stderr or b"").decode("utf-8", "replace")[-MAX_TOOL_OUTPUT:]
    return {"returncode": proc.returncode, "stdout": out, "stderr": err,
            "ok": proc.returncode == 0}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _value_xml_name(name):
    m = VALUES_XML_RE.match(name)
    if not m:
        return None
    return {"path": name, "locale": m.group(1) or "default", "file": m.group(2)}


def _is_lib(names, suffixes):
    return any(n.startswith("lib/") and n.endswith(s) for n in names[:20000]) or \
        any(n.startswith("lib/") and n.endswith(s) for n in names)


def detect_engines(names):
    """Heuristic engine candidates from APK entry names (no code executed, no files opened)."""
    name_set = set(names)
    has = lambda fn: any(fn(n) for n in name_set)
    cands = []

    if has(lambda n: n.startswith("lib/") and n.endswith(("/libunity.so", "/libil2cpp.so"))) or \
            any(n.startswith("assets/bin/Data/") for n in name_set):
        cands.append({
            "engine": "unity", "name": "Unity", "confidence": "high",
            "evidence": ["Unity native library or assets/bin/Data found"],
            "supported": False,
            "limitations": [
                "Unity asset bundles and il2cpp metadata are binary and are not modified here.",
                "Only res/values*/strings.xml (if the game uses Android resources) can be imported directly.",
                "For asset text use XUnity.AutoTranslator or UnityPy/UABEA to export key=value or CSV first.",
            ],
        })
    if has(lambda n: n.startswith("lib/") and ("libUE4.so" in n or "libUnreal.so" in n)) or \
            any(n.startswith("assets/") and n.endswith(".pak") for n in name_set):
        cands.append({
            "engine": "unreal", "name": "Unreal Engine", "confidence": "high",
            "evidence": ["Unreal native library or assets/*.pak found"], "supported": False,
            "limitations": [
                ".pak containers are binary and are not repacked by HomiTranslate Studio.",
                "Use UnrealLocres + repak externally; this app can translate the intermediate CSV.",
            ],
        })
    if has(lambda n: n.startswith("lib/") and "libgodot" in n) or \
            any(n.startswith("assets/") and n.endswith(".pck") for n in name_set):
        cands.append({
            "engine": "godot", "name": "Godot", "confidence": "high",
            "evidence": ["Godot native library or assets/*.pck found"], "supported": False,
            "limitations": [
                "The .pck archive must be extracted with GDRE Tools; CSV/PO files inside can be translated here.",
            ],
        })
    if any(n.startswith("assets/www/js/") and n.endswith(("rpg_core.js", "rmmz_core.js")) for n in name_set) or \
            any(n.startswith("assets/www/data/") and n.endswith(".json") for n in name_set):
        cands.append({
            "engine": "rpgmaker-mv", "name": "RPG Maker MV/MZ (web wrapper)", "confidence": "medium",
            "evidence": ["assets/www/js RPG Maker core script or assets/www/data JSON found"], "supported": True,
            "limitations": [
                "Extract the APK with apktool, import assets/www/data/System.json and Map*.json with the RPG Maker adapter, "
                "then apply the patch to the decoded copy and rebuild.",
            ],
        })
    if any(n.startswith("assets/") and n.endswith((".rpa", ".rpyc")) for n in name_set) or \
            any(n.startswith("lib/") and "renpy" in n for n in name_set):
        cands.append({
            "engine": "renpy", "name": "Ren'Py (Android)", "confidence": "medium",
            "evidence": ["Ren'Py archive/script files found under assets"], "supported": False,
            "limitations": [
                "Ren'Py APKs store compiled .rpyc scripts and .rpa archives; use the official Ren'Py tools to extract "
                "and generate translation files.",
            ],
        })
    if not cands:
        cands.append({
            "engine": "generic-android", "name": "Generic Android app / game", "confidence": "low",
            "evidence": ["No engine-specific native library or asset marker was found"], "supported": True,
            "limitations": [
                "Only plain-text Android string resources (res/values*/strings.xml) are inspectable here.",
                "Binary AndroidManifest.xml and resources.arsc are not edited directly; use apktool to decode first.",
            ],
        })
    return cands


def scan_apk(path):
    """Read-only APK inspection. Never extracts or executes anything."""
    p = Path(path)
    if not p.is_file():
        raise ValueError("APK not found: %s" % path)
    if p.suffix.lower() not in (".apk", ".xapk", ".apks", ".zip"):
        raise ValueError("not an APK/zip file: %s" % p.name)
    try:
        entries = pathsafe.zip_entries(p)
    except zipfile.BadZipFile:
        raise ValueError("not a valid zip/APK archive: %s" % p.name)
    names = [e["name"] for e in entries]
    xml_entries = []
    for e in entries:
        rec = _value_xml_name(e["name"])
        if rec:
            rec["bytes"] = e["size"]
            xml_entries.append(rec)
    abis = sorted({n.split("/")[1] for n in names if n.startswith("lib/") and n.count("/") >= 2})
    engines = detect_engines(names)
    total_strings = None
    return {
        "path": str(p.resolve()), "file": p.name, "bytes": p.stat().st_size, "sha256": sha256_file(p),
        "entries": len(entries), "has_manifest": "AndroidManifest.xml" in names,
        "has_resources": "resources.arsc" in names, "dex_files": len([n for n in names if re.match(r"^classes\d*\.dex$", n)]),
        "abis": abis, "xml_entries": sorted(xml_entries, key=lambda r: r["path"]),
        "locales": sorted({r["locale"] for r in xml_entries}),
        "engines": engines, "primary_engine": engines[0]["engine"],
        "supported_xml": bool(xml_entries),
        "supported": bool(xml_entries) or any(c["supported"] for c in engines),
        "limitations": engines[0]["limitations"],
    }


def extract_strings(apk, outdir, locales=None, max_files=MAX_XML_FILES, max_total=MAX_XML_TOTAL_BYTES):
    """Extract plain-text Android resource XML entries into outdir (never touches the APK)."""
    p = Path(apk)
    if not p.is_file():
        raise ValueError("APK not found: %s" % apk)
    wanted = None
    if locales:
        wanted = {str(x).strip().lower() for x in locales if str(x).strip()}
    files, skipped, total = [], [], 0
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    try:
        zf = zipfile.ZipFile(p)
    except zipfile.BadZipFile:
        raise ValueError("not a valid zip/APK archive: %s" % p.name)
    with zf:
        infos = zf.infolist()
        if len(infos) > pathsafe.MAX_ARCHIVE_ENTRIES:
            raise UnsafePath("archive has too many entries")
        for info in infos:
            clean = pathsafe._zip_entry_name(info)
            if clean is None:
                continue
            rec = _value_xml_name(clean)
            if not rec:
                continue
            if wanted is not None and rec["locale"].lower() not in wanted:
                continue
            if info.file_size > MAX_XML_ENTRY_BYTES:
                skipped.append({"path": clean, "reason": "file too large"})
                continue
            if len(files) >= max_files or total + info.file_size > max_total:
                skipped.append({"path": clean, "reason": "batch limit reached"})
                continue
            total += info.file_size
            raw = zf.read(info)
            try:
                doc = formats.load_android_xml(raw.decode("utf-8-sig"), "utf-8", source_path=clean)
            except (ValueError, UnicodeDecodeError) as e:
                skipped.append({"path": clean, "reason": str(e)})
                continue
            dest = pathsafe.safe_join(outdir, *clean.split("/"))
            pathsafe.atomic_write_bytes(dest, raw)
            files.append({"path": clean, "dest": str(dest), "locale": rec["locale"],
                          "strings": len(doc.entries), "bytes": len(raw)})
    return {"apk": str(p.resolve()), "outdir": str(outdir.resolve()), "files": files,
            "skipped": skipped, "strings": sum(f["strings"] for f in files), "bytes": total}


def apk_metadata(apk, timeout=30):
    """Read package/label/version with aapt when it is installed (optional)."""
    exe = _tool_or_error("aapt")
    r = _run([exe, "dump", "badging", str(apk)], timeout=timeout)
    if not r["ok"]:
        raise AndroidToolError("aapt failed: %s" % (r["stderr"] or r["stdout"])[:300])
    out = r["stdout"]
    meta = {"raw_available": True, "package": "", "version_code": "", "version_name": "",
            "label": "", "sdk_min": "", "sdk_target": "", "permissions": []}
    m = re.search(r"package: name='([^']*)' versionCode='([^']*)' versionName='([^']*)'", out)
    if m:
        meta["package"], meta["version_code"], meta["version_name"] = m.groups()
    m = re.search(r"application-label:'([^']*)'", out)
    if m:
        meta["label"] = m.group(1)
    m = re.search(r"sdkVersion:'([^']*)'", out)
    if m:
        meta["sdk_min"] = m.group(1)
    m = re.search(r"targetSdkVersion:'([^']*)'", out)
    if m:
        meta["sdk_target"] = m.group(1)
    meta["permissions"] = sorted(set(re.findall(r"uses-permission: name='([^']+)'", out)))
    return meta


# ---------------------------------------------------------------- external tool wrappers
def apktool_decode(apk, outdir, timeout=900):
    """Decode resources only (-s) into outdir. The APK is not modified."""
    exe = _tool_or_error("apktool")
    outdir = Path(outdir)
    r = _run([exe, "d", "-f", "-s", "-o", str(outdir), str(apk)], timeout=timeout)
    if not r["ok"]:
        raise AndroidToolError("apktool decode failed: %s" % (r["stderr"] or r["stdout"])[-500:])
    return {"outdir": str(outdir.resolve()), "stdout": r["stdout"], "stderr": r["stderr"]}


def apktool_build(folder, out_apk, timeout=900):
    """Rebuild a decoded folder into an unsigned APK. Sign it yourself afterwards."""
    exe = _tool_or_error("apktool")
    folder, out_apk = Path(folder), Path(out_apk)
    if not folder.is_dir():
        raise ValueError("decoded folder not found: %s" % folder)
    if pathsafe.is_within(out_apk, [folder]):
        raise ValueError("the output APK must be written outside the decoded folder")
    out_apk.parent.mkdir(parents=True, exist_ok=True)
    r = _run([exe, "b", "-o", str(out_apk), str(folder)], timeout=timeout)
    if not r["ok"]:
        raise AndroidToolError("apktool build failed: %s" % (r["stderr"] or r["stdout"])[-500:])
    return {"apk": str(out_apk.resolve()), "signed": False,
            "note": "The rebuilt APK is unsigned. Run zipalign and apksigner with your own keystore before installing.",
            "stdout": r["stdout"], "stderr": r["stderr"]}


def zipalign_verify(apk, timeout=120):
    exe = _tool_or_error("zipalign")
    r = _run([exe, "-c", "-v", "4", str(apk)], timeout=timeout)
    return {"ok": r["ok"], "stdout": r["stdout"][-4000:], "stderr": r["stderr"]}


def zipalign(apk_in, apk_out, timeout=300):
    exe = _tool_or_error("zipalign")
    apk_in, apk_out = Path(apk_in), Path(apk_out)
    if apk_in.resolve() == apk_out.resolve():
        raise ValueError("zipalign must not overwrite its input")
    apk_out.parent.mkdir(parents=True, exist_ok=True)
    r = _run([exe, "-f", "4", str(apk_in), str(apk_out)], timeout=timeout)
    if not r["ok"]:
        raise AndroidToolError("zipalign failed: %s" % (r["stderr"] or r["stdout"])[-500:])
    return {"apk": str(apk_out.resolve())}


def apksigner_verify(apk, timeout=120):
    exe = _tool_or_error("apksigner")
    r = _run([exe, "verify", "--verbose", "--print-certs", str(apk)], timeout=timeout)
    verified = False
    schemes = []
    for line in r["stdout"].splitlines():
        s = line.strip()
        if s.startswith("Verifies"):
            verified = s.lower().startswith("verifies")
        if s.startswith("Verified using"):
            schemes.append(s)
    return {"ok": r["ok"] and verified, "verified": verified, "schemes": schemes,
            "stdout": r["stdout"][-4000:], "stderr": r["stderr"]}


# ---------------------------------------------------------------- XML validation
def _resource_map(data):
    """Parse an Android resources XML into {(kind, name, key): text} plus duplicate info."""
    text = data.decode("utf-8-sig") if isinstance(data, (bytes, bytearray)) else data
    root = ET.fromstring(text)
    if root.tag != "resources":
        raise ValueError("not an Android <resources> file")
    items, duplicates = {}, []
    for el in list(root):
        if el.tag == "string":
            key = ("string", el.get("name") or "", "")
            val = "".join(el.itertext())
        elif el.tag in ("string-array", "plurals"):
            key = (el.tag, el.get("name") or "", "items:" + str(len(list(el))))
            val = "\n".join("".join(c.itertext()) for c in list(el))
        else:
            continue
        if key in items:
            duplicates.append(key[1])
        items[key] = val
    return items, duplicates, root


def validate_resource_xml(data):
    """Structural validation of a translated Android resources XML file."""
    errors, warnings = [], []
    try:
        items, dups, root = _resource_map(data)
    except (ValueError, ET.ParseError) as e:
        return {"ok": False, "errors": ["XML does not parse: %s" % e], "warnings": [], "strings": 0, "duplicates": []}
    if dups:
        errors.append("Duplicate resource names: %s" % ", ".join(sorted(set(dups))))
    for el in root:
        if el.tag not in ("string", "string-array", "plurals"):
            continue
        name = el.get("name")
        if not name:
            errors.append("Resource <%s> has no name attribute" % el.tag)
        if el.tag == "plurals":
            seen = []
            for it in el:
                q = it.get("quantity")
                if not q:
                    errors.append("Plural '%s' has an item without quantity" % name)
                seen.append(q)
            if len(seen) != len(set(seen)):
                errors.append("Plural '%s' has duplicate quantities" % name)
    return {"ok": not errors, "errors": errors, "warnings": warnings,
            "strings": sum(1 for el in root if el.tag in ("string", "string-array", "plurals")),
            "duplicates": sorted(set(dups))}


def validate_against_source(source_data, translated_data):
    """Check that keys, untranslatable values, plural quantities and inline codes were preserved."""
    errors, warnings = [], []
    try:
        src, _, src_root = _resource_map(source_data)
        tr, dups, tr_root = _resource_map(translated_data)
    except (ValueError, ET.ParseError) as e:
        return {"ok": False, "errors": ["XML does not parse: %s" % e], "warnings": [], "checked": 0}
    if dups:
        errors.append("Duplicate resource names in translation: %s" % ", ".join(sorted(set(dups))))
    src_els = {(el.tag, el.get("name")): el for el in src_root if el.tag in ("string", "string-array", "plurals")}
    tr_els = {(el.tag, el.get("name")): el for el in tr_root if el.tag in ("string", "string-array", "plurals")}
    if set(src_els) != set(tr_els):
        missing = sorted(n for _, n in set(src_els) - set(tr_els))
        extra = sorted(n for _, n in set(tr_els) - set(src_els))
        if missing:
            errors.append("Missing resources: %s" % ", ".join(missing[:20]))
        if extra:
            errors.append("Unexpected resources: %s" % ", ".join(extra[:20]))
    for key, sel in src_els.items():
        if key not in tr_els:
            continue
        rel = tr_els[key]
        if sel.get("translatable") == "false":
            sv = "".join(sel.itertext())
            tv = "".join(rel.itertext())
            if sv != tv:
                errors.append("translatable=\"false\" resource was modified: %s" % key[1])
            continue
        if sel.tag == "plurals":
            sq = [(it.get("quantity"), "".join(it.itertext())) for it in sel]
            tq = [(it.get("quantity"), "".join(it.itertext())) for it in rel]
            if [q for q, _ in sq] != [q for q, _ in tq]:
                errors.append("Plural quantities changed for %s" % key[1])
            for (q, sv), (_, tv) in zip(sq, tq):
                if sorted(protect(sv)[1]) != sorted(protect(tv)[1]):
                    errors.append("Codes changed in %s[%s]" % (key[1], q))
            continue
        if sel.tag == "string-array":
            si = ["".join(it.itertext()) for it in sel if it.tag == "item"]
            ti = ["".join(it.itertext()) for it in rel if it.tag == "item"]
            if len(si) != len(ti):
                errors.append("Array item count changed in %s" % key[1])
            for idx, (sv, tv) in enumerate(zip(si, ti)):
                if sorted(protect(sv)[1]) != sorted(protect(tv)[1]):
                    errors.append("Codes changed in %s[%d]" % (key[1], idx))
            continue
        sv = "".join(sel.itertext())
        tv = "".join(rel.itertext())
        sc, tc = sorted(protect(sv)[1]), sorted(protect(tv)[1])
        if sc != tc:
            errors.append("Codes/placeholders changed in %s: %s -> %s" % (key[1], sc, tc))
    return {"ok": not errors, "errors": errors, "warnings": warnings, "checked": len(src_els)}
