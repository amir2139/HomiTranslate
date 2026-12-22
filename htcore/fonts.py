"""SFNT font inspection (TTF / OTF / TTC), standard library only.

Used by the Persian RTL & Font Studio to answer three practical questions before a
translation is installed into a game:

* Which font is this and what do its embedded license metadata say?
* Which glyphs does it actually contain (Persian letters, digits, punctuation)?
* Does it declare Arabic shaping (GSUB script ``arab`` with joining features)?

The parser is read-only and defensive: malformed files raise ``FontError`` instead of
crashing the server, and every table read is bounds-checked.
"""
import bisect
import struct
from pathlib import Path

ZWNJ = "\u200c"

# Characters a font should have for a complete Persian UI. Both Persian forms (ی ک) are
# expected; fonts that only cover Arabic (ي ك) are flagged separately below.
PERSIAN_REQUIRED = list(dict.fromkeys(
    "ءآأؤإئابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیۀة"
    "۰۱۲۳۴۵۶۷۸۹"
    "،؛؟«»٪"
    + ZWNJ
))
ARABIC_ONLY = "يك"

FONT_EXT = {".ttf", ".otf", ".ttc", ".otc"}
MAX_FONT_BYTES = 100 * 1024 * 1024

WEIGHT_NAMES = [
    (100, "Thin"), (200, "ExtraLight"), (300, "Light"), (400, "Regular"), (500, "Medium"),
    (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold"), (900, "Black"),
]

EMBEDDING = {
    0x0002: "restricted",
    0x0004: "preview & print",
    0x0008: "editable",
}


class FontError(ValueError):
    pass


# ---------------------------------------------------------------- primitive readers
def _u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def _i16(d, o):
    return struct.unpack_from(">h", d, o)[0]


def _u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def _need(d, o, n, what):
    if o < 0 or n < 0 or o + n > len(d):
        raise FontError("truncated font: %s is out of bounds" % what)


def _table_dir(data, start=0):
    """Return {tag: (offset, length)} for the SFNT at `start`; validates bounds."""
    _need(data, start, 12, "offset table")
    num = _u16(data, start + 4)
    if num == 0 or num > 200:
        raise FontError("implausible table count: %d" % num)
    _need(data, start + 12, num * 16, "table directory")
    tables = {}
    for i in range(num):
        p = start + 12 + i * 16
        tag = data[p:p + 4].decode("latin-1")
        off, length = _u32(data, p + 8), _u32(data, p + 12)
        _need(data, off, length, "table %s" % tag)
        tables[tag] = (off, length)
    return tables


class _Cmap:
    def __init__(self, data, specs):
        self.data = data
        self.specs = specs            # list of callables or simple dicts per format

    def has(self, cp):
        for fn in self.specs:
            if fn(cp):
                return True
        return False


def _fmt0(data, off):
    _need(data, off, 262, "cmap format 0")
    glyphs = data[off + 6: off + 262]

    def has(cp):
        return 0 <= cp < 256 and glyphs[cp] != 0
    return has


def _fmt6(data, off):
    _need(data, off, 10, "cmap format 6")
    first, count = _u16(data, off + 6), _u16(data, off + 8)
    _need(data, off + 10, count * 2, "cmap format 6 glyphs")

    def has(cp):
        if first <= cp < first + count:
            return _u16(data, off + 10 + 2 * (cp - first)) != 0
        return False
    return has


def _fmt12(data, off, many_to_one=False):
    _need(data, off, 16, "cmap format 12")
    n = _u32(data, off + 12)
    if n > 200000:
        raise FontError("cmap format 12 has too many groups")
    _need(data, off + 16, n * 12, "cmap format 12 groups")
    starts, ends, glyphs = [], [], []
    for i in range(n):
        p = off + 16 + i * 12
        starts.append(_u32(data, p))
        ends.append(_u32(data, p + 4))
        glyphs.append(_u32(data, p + 8))

    def has(cp):
        i = bisect.bisect_right(starts, cp) - 1
        if i >= 0 and cp <= ends[i]:
            g = glyphs[i] if many_to_one else glyphs[i] + (cp - starts[i])
            return g != 0
        return False
    return has


def _fmt4(data, off):
    _need(data, off, 14, "cmap format 4")
    length = _u16(data, off + 2)
    if length < 14:
        raise FontError("invalid cmap format 4 length")
    _need(data, off, length, "cmap format 4 body")
    seg_count = _u16(data, off + 6) // 2
    if seg_count == 0:
        return lambda cp: False
    end_o = off + 14
    start_o = end_o + 2 * seg_count + 2
    delta_o = start_o + 2 * seg_count
    ro_o = delta_o + 2 * seg_count
    _need(data, ro_o, 2 * seg_count, "cmap format 4 segments")
    ends = struct.unpack_from(">%dH" % seg_count, data, end_o)
    starts = struct.unpack_from(">%dH" % seg_count, data, start_o)
    deltas = struct.unpack_from(">%dh" % seg_count, data, delta_o)
    ros = struct.unpack_from(">%dH" % seg_count, data, ro_o)

    def has(cp):
        if cp < 0 or cp > 0xFFFF:
            return False
        lo, hi = 0, seg_count
        while lo < hi:                       # ends are sorted ascending
            mid = (lo + hi) // 2
            if ends[mid] < cp:
                lo = mid + 1
            else:
                hi = mid
        if lo >= seg_count or cp < starts[lo]:
            return False
        ro = ros[lo]
        if ro == 0:
            g = (cp + deltas[lo]) & 0xFFFF
        else:
            addr = ro_o + 2 * lo + ro + 2 * (cp - starts[lo])
            if addr + 2 > off + length:
                return False
            g = _u16(data, addr)
            if g:
                g = (g + deltas[lo]) & 0xFFFF
        return g != 0
    return has


def _parse_cmap(data, off, length):
    _need(data, off, length, "cmap")
    _need(data, off, 4, "cmap header")
    n = _u16(data, off + 2)
    _need(data, off + 4, n * 8, "cmap records")
    recs = []
    for i in range(n):
        p = off + 4 + i * 8
        plat, enc, sub = _u16(data, p), _u16(data, p + 2), _u32(data, p + 4)
        if sub < 4 or off + sub + 2 > off + length:
            continue
        score = _cmap_score(plat, enc)
        recs.append((score, off + sub))
    recs.sort(key=lambda r: -r[0])
    specs = []
    for score, abs_off in recs:
        if score <= 0:
            continue
        try:
            fmt = _u16(data, abs_off)
            if fmt == 0:
                specs.append(_fmt0(data, abs_off))
            elif fmt == 4:
                specs.append(_fmt4(data, abs_off))
            elif fmt == 6:
                specs.append(_fmt6(data, abs_off))
            elif fmt == 12:
                specs.append(_fmt12(data, abs_off))
            elif fmt == 13:
                specs.append(_fmt12(data, abs_off, many_to_one=True))
        except FontError:
            continue
    return _Cmap(data, specs)


def _cmap_score(plat, enc):
    table = {
        (3, 10): 60, (0, 4): 58, (0, 6): 56, (3, 1): 50, (0, 3): 45,
        (0, 2): 42, (0, 1): 40, (0, 0): 38, (3, 0): 10, (1, 0): 5,
    }
    return table.get((plat, enc), 1)


# ---------------------------------------------------------------- name / OS/2 / layout
def _decode_name(data, plat, enc, raw):
    if plat == 3 or plat == 0:
        try:
            return raw.decode("utf-16-be", "replace").strip("\x00").strip()
        except Exception:
            return ""
    if plat == 1:
        try:
            return raw.decode("mac_roman", "replace").strip()
        except Exception:
            return ""
    return raw.decode("latin-1", "replace").strip()


def _parse_name(data, off, length):
    _need(data, off, length, "name")
    _need(data, off, 6, "name header")
    count, str_off = _u16(data, off + 2), _u16(data, off + 4)
    _need(data, off + 6, count * 12, "name records")
    candidates = {}
    for i in range(count):
        p = off + 6 + i * 12
        plat, enc, lang, nid, ln, so = struct.unpack_from(">6H", data, p)
        if nid not in (0, 1, 2, 3, 4, 5, 6, 8, 9, 13, 14, 16, 17):
            continue
        s = off + str_off + so
        if s < off or s + ln > off + length:
            continue
        text = _decode_name(data, plat, enc, data[s:s + ln])
        if not text:
            continue
        # Prefer English Windows names, then Unicode, then anything.
        rank = 0
        if plat == 3 and lang == 0x409:
            rank = 4
        elif plat == 3:
            rank = 3
        elif plat == 0:
            rank = 2
        elif plat == 1:
            rank = 1
        if nid not in candidates or rank > candidates[nid][0]:
            candidates[nid] = (rank, text)

    def get(nid):
        return candidates.get(nid, (0, ""))[1]

    return {
        "copyright": get(0), "family": get(1) or get(16), "subfamily": get(2),
        "unique_id": get(3), "full_name": get(4), "version": get(5), "postscript": get(6),
        "manufacturer": get(8), "designer": get(9), "license": get(13) or get(14),
        "license_url": get(14), "typographic_family": get(16), "typographic_subfamily": get(17),
    }


def _parse_os2(data, off, length):
    _need(data, off, min(length, 10), "OS/2")
    out = {"weight_class": 400, "width_class": 5, "fs_type": 0, "embedding": "installable",
           "fs_selection": 0, "vendor": ""}
    try:
        out["weight_class"] = _u16(data, off + 4)
        out["width_class"] = _u16(data, off + 6)
        fs = _u16(data, off + 8)
        out["fs_type"] = fs
        out["vendor"] = data[off + 58: off + 62].decode("latin-1", "replace") if length >= 62 else ""
        out["fs_selection"] = _u16(data, off + 62) if length >= 64 else 0
        flags = fs & 0x0F
        if flags & 0x02:
            out["embedding"] = "restricted"
        elif flags & 0x04:
            out["embedding"] = "preview & print"
        elif flags & 0x08:
            out["embedding"] = "editable"
        else:
            out["embedding"] = "installable"
        out["no_subsetting"] = bool(fs & 0x0100)
        out["bitmap_only"] = bool(fs & 0x0200)
    except (struct.error, IndexError):
        pass
    return out


def _weight_name(w):
    best = WEIGHT_NAMES[3][1]
    for val, name in WEIGHT_NAMES:
        if w >= val:
            best = name
    return best


def _parse_layout(data, off, length):
    """Return (script tags, feature tags) from a GSUB/GPOS table."""
    scripts, features = [], []
    try:
        _need(data, off, min(length, 10), "layout table")
        if length < 10:
            return scripts, features
        sl, fl = _u16(data, off + 4), _u16(data, off + 6)
        if sl and sl + 2 <= length:
            base = off + sl
            _need(data, base, 2, "script list")
            n = _u16(data, base)
            _need(data, base + 2, n * 6, "script records")
            for i in range(n):
                p = base + 2 + i * 6
                scripts.append(data[p:p + 4].decode("latin-1"))
        if fl and fl + 2 <= length:
            base = off + fl
            _need(data, base, 2, "feature list")
            n = _u16(data, base)
            _need(data, base + 2, n * 6, "feature records")
            for i in range(n):
                p = base + 2 + i * 6
                features.append(data[p:p + 4].decode("latin-1"))
    except FontError:
        pass
    return scripts, features


# ---------------------------------------------------------------- public API
def font_info(path, codepoints=None):
    """Inspect one TTF/OTF/TTC font. Raises FontError when the file cannot be parsed."""
    p = Path(path)
    try:
        size = p.stat().st_size
    except OSError as e:
        raise FontError("font not readable: %s" % e)
    if size <= 0:
        raise FontError("empty font file")
    if size > MAX_FONT_BYTES:
        raise FontError("font file is too large (%d MB)" % (size // 1048576))
    data = p.read_bytes()
    sig = data[:4]
    if sig == b"wOFF" or sig == b"wOF2":
        raise FontError("WOFF/WOFF2 web fonts are not supported; convert to TTF/OTF first")
    fmt = "sfnt"
    start = 0
    if sig == b"ttcf":
        _need(data, 0, 12, "ttc header")
        n = _u32(data, 8)
        if n == 0:
            raise FontError("TTC contains no fonts")
        start = _u32(data, 12)
        fmt = "ttc"
    elif sig == b"\x00\x01\x00\x00" or sig == b"true":
        fmt = "ttf"
    elif sig == b"OTTO":
        fmt = "otf"
    else:
        raise FontError("not a TrueType/OpenType font (signature %r)" % sig)
    tables = _table_dir(data, start)
    if "cmap" not in tables:
        raise FontError("font has no cmap table")

    warnings = []
    names = {}
    if "name" in tables:
        try:
            names = _parse_name(data, *tables["name"])
        except FontError:
            warnings.append("The name table could not be parsed; family and license are unknown.")
    else:
        warnings.append("The font has no name table.")
    os2 = _parse_os2(data, *tables["OS/2"]) if "OS/2" in tables else {}
    if "OS/2" not in tables:
        warnings.append("The font has no OS/2 table; embedding permissions are unknown.")

    units = _u16(data, tables["head"][0] + 18) if "head" in tables and tables["head"][1] >= 20 else 0
    num_glyphs = _u16(data, tables["maxp"][0] + 4) if "maxp" in tables and tables["maxp"][1] >= 6 else 0
    cmap = _parse_cmap(data, *tables["cmap"])

    scripts, features = [], []
    for tag in ("GSUB", "GPOS"):
        if tag in tables:
            s, f = _parse_layout(data, *tables[tag])
            if tag == "GSUB":
                scripts, features = s, f
    joining = {"init", "medi", "fina", "isol", "rlig", "liga", "calt", "mset"}
    arabic_shaping = "arab" in scripts and bool(joining & set(features))

    wanted = list(codepoints) if codepoints else PERSIAN_REQUIRED
    covered, missing = [], []
    for ch in wanted:
        if cmap.has(ord(ch)):
            covered.append(ch)
        else:
            missing.append(ch)
    arabic_only = {ch: cmap.has(ord(ch)) for ch in ARABIC_ONLY}
    total = len(wanted)
    report = {
        "path": str(p), "file": p.name, "format": fmt, "bytes": size,
        "family": names.get("family", ""), "subfamily": names.get("subfamily", ""),
        "full_name": names.get("full_name", ""), "postscript": names.get("postscript", ""),
        "version": names.get("version", ""), "copyright": names.get("copyright", ""),
        "designer": names.get("designer", ""), "manufacturer": names.get("manufacturer", ""),
        "license": names.get("license", ""), "license_url": names.get("license_url", ""),
        "weight_class": os2.get("weight_class", 400),
        "weight": _weight_name(os2.get("weight_class", 400)),
        "embedding": os2.get("embedding", "unknown"),
        "fs_type": os2.get("fs_type", 0),
        "units_per_em": units, "num_glyphs": num_glyphs,
        "scripts": sorted(set(scripts)), "features": sorted(set(features)),
        "arabic_shaping": arabic_shaping,
        "variable": "fvar" in tables,
        "tables": sorted(tables.keys()),
        "persian": {
            "total": total, "covered": len(covered), "missing": missing,
            "percent": round(100.0 * len(covered) / total, 1) if total else 0.0,
            "ok": not missing,
            "arabic_only_forms": arabic_only,
        },
        "warnings": warnings,
    }
    if not names.get("license"):
        warnings.append("No license metadata is embedded in the font; check its license before redistribution.")
    if report["embedding"] == "restricted":
        warnings.append("The OS/2 fsType flags mark this font as restricted; embedding it in a game may not be allowed.")
    elif report["embedding"] == "preview & print":
        warnings.append("The OS/2 fsType flags only allow preview & print embedding; check the font license for game use.")
    if missing:
        warnings.append("Missing %d of %d Persian characters." % (len(missing), total))
    if not arabic_shaping:
        warnings.append("No Arabic joining features were found in GSUB; the text renderer must shape letters or "
                        "the game may show disconnected letters.")
    return report


def scan_fonts(folder, limit=200):
    """Find and inspect font files under a folder. Errors are reported per file, never raised."""
    root = Path(folder)
    if not root.is_dir():
        raise ValueError("folder not found: %s" % folder)
    found, errors = [], []
    count = 0
    for p in sorted(root.rglob("*")):
        if count >= limit:
            break
        if not p.is_file() or p.suffix.lower() not in FONT_EXT:
            continue
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        count += 1
        try:
            info = font_info(p)
            info["rel_path"] = p.relative_to(root).as_posix()
            found.append(info)
        except (FontError, OSError) as e:
            errors.append({"path": p.relative_to(root).as_posix(), "error": str(e)})
    return {"root": str(root.resolve()), "fonts": found, "errors": errors, "count": len(found)}


def check_font(path, codepoints=None):
    """Lightweight coverage check (returns the full report; kept as a named API for the UI)."""
    return font_info(path, codepoints)
