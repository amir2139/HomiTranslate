"""Readers/writers that keep the original file structure and only swap the text.

Every adapter follows the same contract:

    load_xxx(text, enc, **opt) -> Doc

A ``Doc`` exposes ``entries`` (the source strings, index == line id), ``render(trans)``
(returns bytes) and ``info`` (adapter specific metadata shown in the UI). Adapters never
touch the input file: the caller decides where the rendered bytes go.

Adding an adapter means: write a loader, add it to ``LOADERS``/``EXT`` and to ``ADAPTERS``
with honest metadata (platform, verified status, limitations).
"""
import copy
import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ANDROID_NS = "http://schemas.android.com/apk/res/android"
TOOLS_NS = "http://schemas.android.com/tools"
ET.register_namespace("android", ANDROID_NS)
ET.register_namespace("tools", TOOLS_NS)


class Doc:
    """entries: list of source strings (index = line id). render(trans) -> bytes."""

    def __init__(self, fmt, entries, render_fn, encoding="utf-8", info=None):
        self.fmt = fmt
        self.entries = entries
        self._render = render_fn
        self.encoding = encoding
        self.info = info or {}

    def render(self, trans):
        text = self._render(trans)
        enc = self.encoding
        try:
            return text.encode(enc)
        except (UnicodeEncodeError, LookupError):
            return text.encode("utf-8")


def decode(data):
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16"), "utf-16"
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8"), "utf-8-sig"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), "cp1252"


def _nl(text):
    return "\r\n" if "\r\n" in text else "\n"


# ---------------------------------------------------------------- JSON
def _json_options(text):
    m = re.search(r"\n([ \t]+)\S", text)
    indent = m.group(1) if m else None
    compact = "\n" not in text.strip()
    ascii_ = "\\u" in text
    trailing = text.endswith("\n")
    return indent, compact, ascii_, trailing


def _json_dump(data, text):
    indent, compact, ascii_, trailing = _json_options(text)
    kw = {"ensure_ascii": ascii_}
    if indent is not None:
        kw["indent"] = indent
    elif compact:
        kw["separators"] = (",", ":")
    return json.dumps(data, **kw) + ("\n" if trailing else "")


def load_json(text, enc, **opt):
    data = json.loads(text)
    entries, paths = [], []

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, path + [k])
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, path + [i])
        elif isinstance(node, str) and node.strip():
            entries.append(node)
            paths.append(path)

    walk(data, [])

    def render(trans):
        d = copy.deepcopy(data)
        for i, tr in trans.items():
            p = paths[i]
            node = d
            for k in p[:-1]:
                node = node[k]
            node[p[-1]] = tr
        return _json_dump(d, text)

    return Doc("json", entries, render, enc)


# ---------------------------------------------------------------- RPG Maker MV/MZ
# Only real display text is translated. Asset references (faceName, battlerName, ...) are
# never touched: translating them breaks the game.
_RPG_TEXT_KEYS = {
    "name", "description", "nickname", "profile", "message1", "message2", "message3", "message4",
    "gameTitle", "currencyUnit", "noteText",
}
_RPG_TEXT_COMMANDS = {401, 405, 320, 324, 325, 101}
_RPG_SKIP_KEYS = {
    "faceName", "characterName", "battlerName", "parallaxName", "battleback1Name", "battleback2Name",
    "title1Name", "title2Name", "windowSkinName", "titleBgm", "battleBgm", "victoryMe", "defeatMe",
    "gameoverMe", "sounds", "animation1Name", "animation2Name", "note", "tilesetNames",
    "switches", "variables", "encryptionKey", "advanced", "menuCommands", "titleCommandWindow",
}


def load_rpgmaker(text, enc, **opt):
    """RPG Maker MV/MZ data JSON: whitelisted fields + Show Text / Show Choices commands."""
    data = json.loads(text)
    entries, setters = [], []

    def add(node, key, value):
        if isinstance(value, str) and value.strip():
            entries.append(value)
            setters.append((node, key))

    def walk(node, ctx=""):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in _RPG_SKIP_KEYS or (ctx == "event" and k == "name"):
                    continue
                if k in _RPG_TEXT_KEYS and isinstance(v, str):
                    add(node, k, v)
                    continue
                if k == "terms" and isinstance(v, dict):
                    for kk, vv in v.items():
                        if isinstance(vv, str):
                            add(v, kk, vv)
                        elif isinstance(vv, list):
                            for i, s in enumerate(vv):
                                if isinstance(s, str):
                                    entries.append(s)
                                    setters.append((vv, i))
                    continue
                if k == "list" and isinstance(v, list):
                    for cmd in v:
                        if not isinstance(cmd, dict):
                            continue
                        code, params = cmd.get("code"), cmd.get("parameters")
                        if not isinstance(params, list) or not params:
                            continue
                        if code in _RPG_TEXT_COMMANDS and isinstance(params[0], str):
                            add(params, 0, params[0])
                        elif code == 102 and isinstance(params[0], list):
                            for i, s in enumerate(params[0]):
                                if isinstance(s, str):
                                    entries.append(s)
                                    setters.append((params[0], i))
                        elif code == 402 and len(params) > 1 and isinstance(params[1], str):
                            add(params, 1, params[1])
                    continue
                if k == "events" and isinstance(v, list):
                    walk(v, "event")
                    continue
                walk(v, ctx)
        elif isinstance(node, list):
            for v in node:
                walk(v, ctx)

    walk(data)

    def render(trans):
        d = copy.deepcopy(data)
        # Re-walk the copy in exactly the same order to find the same nodes.
        found = []

        def collect(node, ctx=""):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k in _RPG_SKIP_KEYS or (ctx == "event" and k == "name"):
                        continue
                    if k in _RPG_TEXT_KEYS and isinstance(v, str):
                        found.append((node, k))
                        continue
                    if k == "terms" and isinstance(v, dict):
                        for kk, vv in v.items():
                            if isinstance(vv, str):
                                found.append((v, kk))
                            elif isinstance(vv, list):
                                for i, s in enumerate(vv):
                                    if isinstance(s, str):
                                        found.append((vv, i))
                        continue
                    if k == "list" and isinstance(v, list):
                        for cmd in v:
                            if not isinstance(cmd, dict):
                                continue
                            code, params = cmd.get("code"), cmd.get("parameters")
                            if not isinstance(params, list) or not params:
                                continue
                            if code in _RPG_TEXT_COMMANDS and isinstance(params[0], str):
                                found.append((params, 0))
                            elif code == 102 and isinstance(params[0], list):
                                for i, s in enumerate(params[0]):
                                    if isinstance(s, str):
                                        found.append((params[0], i))
                            elif code == 402 and len(params) > 1 and isinstance(params[1], str):
                                found.append((params, 1))
                        continue
                    if k == "events" and isinstance(v, list):
                        collect(v, "event")
                        continue
                    collect(v, ctx)
            elif isinstance(node, list):
                for v in node:
                    collect(v, ctx)

        collect(d)
        for i, tr in trans.items():
            if i < len(found):
                node, key = found[i]
                node[key] = tr
        return _json_dump(d, text)

    return Doc("rpgmaker", entries, render, enc, {"adapter": "rpgmaker", "fields": len(entries)})


# ---------------------------------------------------------------- CSV
_SRC_NAMES = ("text", "source", "original", "english", "en", "sourcestring", "string", "message", "msgid")


def _col(header, spec, default=None):
    if spec is None or spec == "":
        return default
    if isinstance(spec, int) or str(spec).isdigit():
        return int(spec)
    for i, h in enumerate(header):
        if h.strip().lower() == str(spec).strip().lower():
            return i
    raise ValueError("column not found: %s" % spec)


def load_csv(text, enc, delimiter=None, src=None, dst=None, target="fa", **opt):
    nl = _nl(text)
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    if not rows:
        return Doc("csv", [], lambda t: text, enc)
    header = rows[0]
    body = rows[1:]
    sc = _col(header, src)
    if sc is None:
        for i, h in enumerate(header):
            if h.strip().lower() in _SRC_NAMES:
                sc = i
                break
    if sc is None:
        width = max(len(header), 1)
        avg = [sum(len(r[i]) for r in body if i < len(r)) for i in range(width)]
        sc = avg.index(max(avg))
    new_name = str(target)
    try:
        dc = _col(header, dst)
    except ValueError:
        dc, new_name = None, str(dst)
    if dc is None and not dst:
        for i, h in enumerate(header):
            if h.strip().lower() == str(target).lower():
                dc = i
    new_col = dc is None
    if new_col:
        dc = len(header)
    entries, rowidx = [], []
    for ri, r in enumerate(body):
        if sc < len(r) and r[sc].strip():
            entries.append(r[sc])
            rowidx.append(ri)

    def render(trans):
        out = [list(header) + ([new_name] if new_col else [])]
        for r in body:
            out.append(list(r))
        for i, tr in trans.items():
            r = out[rowidx[i] + 1]
            while len(r) <= dc:
                r.append("")
            r[dc] = tr
        if new_col:
            for r in out[1:]:
                while len(r) <= dc:
                    r.append("")
        buf = io.StringIO(newline="")
        w = csv.writer(buf, delimiter=delimiter, lineterminator=nl)
        w.writerows(out)
        return buf.getvalue()

    return Doc("csv", entries, render, enc, {"columns": header, "src": sc, "dst": dc, "delimiter": delimiter})


# ---------------------------------------------------------------- PO / POT
_PO_KW = re.compile(r'^(msgctxt|msgid_plural|msgid|msgstr\[(\d+)\]|msgstr)\s*(".*)?$')
_UNESC = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}


def _po_unquote(s):
    s = s.strip()
    if s.startswith('"') and s.endswith('"') and len(s) >= 2:
        s = s[1:-1]
    return re.sub(r"\\(.)", lambda m: _UNESC.get(m.group(1), "\\" + m.group(1)), s)


def _po_quote(text, nl):
    esc = text.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t").replace("\r", "\\r")
    parts = esc.split("\n")
    pieces = [p + "\\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])
    if len(pieces) <= 1:
        return ['"%s"' % (pieces[0] if pieces else "")]
    return ['""'] + ['"%s"' % p for p in pieces]


def load_po(text, enc, **opt):
    nl = _nl(text)
    lines = text.splitlines()
    fields = []
    cur = None
    for i, ln in enumerate(lines):
        s = ln.strip()
        m = _PO_KW.match(s)
        if m and not s.startswith("#"):
            kw = m.group(1) if not m.group(2) else "msgstr"
            cur = {"kw": kw, "n": int(m.group(2)) if m.group(2) else 0, "start": i, "end": i,
                   "value": _po_unquote(m.group(3)) if m.group(3) else ""}
            fields.append(cur)
        elif s.startswith('"') and cur:
            cur["value"] += _po_unquote(s)
            cur["end"] = i
        else:
            cur = None
    pos = []
    ent = None
    for f in fields:
        if f["kw"] == "msgctxt":
            ent = {"ctx": f, "id": None, "plural": None, "str": []}
            pos.append(ent)
        elif f["kw"] == "msgid":
            if ent is None or ent["id"] is not None:
                ent = {"ctx": None, "id": None, "plural": None, "str": []}
                pos.append(ent)
            ent["id"] = f
        elif f["kw"] == "msgid_plural" and ent:
            ent["plural"] = f
        elif f["kw"] == "msgstr" and ent:
            ent["str"].append(f)
    entries, targets = [], []
    for e in pos:
        if not e["id"] or not e["id"]["value"].strip():
            continue
        for f in e["str"]:
            src = e["plural"]["value"] if (e["plural"] and f["n"] >= 1) else e["id"]["value"]
            entries.append(src)
            targets.append(f)

    def render(trans):
        repl = {}
        for i, tr in trans.items():
            f = targets[i]
            kw = "msgstr[%d]" % f["n"] if lines[f["start"]].lstrip().startswith("msgstr[") else "msgstr"
            q = _po_quote(tr, nl)
            new = ["%s %s" % (kw, q[0])] + q[1:]
            repl[f["start"]] = (f["end"], new)
        out, i = [], 0
        while i < len(lines):
            if i in repl:
                end, new = repl[i]
                out.extend(new)
                i = end + 1
            else:
                out.append(lines[i])
                i += 1
        return nl.join(out) + (nl if text.endswith(("\n", "\r")) else "")

    return Doc("po", entries, render, enc)


# ---------------------------------------------------------------- TXT
def load_txt(text, enc, **opt):
    raw = text.splitlines(keepends=True)
    entries, idx, parts = [], [], []
    for n, ln in enumerate(raw):
        body = ln.rstrip("\r\n")
        eol = ln[len(body):]
        m = re.match(r"^(\s*)(.*?)(\s*)$", body, re.S)
        parts.append((m.group(1), m.group(2), m.group(3) + eol))
        if m.group(2):
            entries.append(m.group(2))
            idx.append(n)

    def render(trans):
        out = [a + b + c for a, b, c in parts]
        for i, tr in trans.items():
            n = idx[i]
            out[n] = parts[n][0] + tr.replace("\r", "").replace("\n", " ") + parts[n][2]
        return "".join(out)

    return Doc("txt", entries, render, enc)


# ---------------------------------------------------------------- key=value (XUnity.AutoTranslator, .ini, .properties)
def _find_eq(s):
    i = 0
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == "=":
            return i
        i += 1
    return -1


def load_kv(text, enc, **opt):
    raw = text.splitlines(keepends=True)
    entries, idx, parts = [], [], []
    for n, ln in enumerate(raw):
        body = ln.rstrip("\r\n")
        eol = ln[len(body):]
        s = body.lstrip()
        eq = _find_eq(body)
        if not s or s[0] in "#;" or s.startswith("//") or (s[0] == "[" and s.endswith("]")) or eq < 0:
            parts.append(None)
            continue
        key, val = body[:eq], body[eq + 1:]
        lead = val[:len(val) - len(val.lstrip())]
        trail = val[len(val.rstrip()):] if val.strip() else ""
        v = val.strip()
        src = v if v else key.strip()
        parts.append((key + "=" + lead, trail + eol))
        if src:
            entries.append(src)
            idx.append(n)

    def render(trans):
        out = list(raw)
        for i, tr in trans.items():
            n = idx[i]
            a, b = parts[n]
            out[n] = a + tr.replace("\r", "").replace("\n", "\\n") + b
        return "".join(out)

    return Doc("kv", entries, render, enc)


# ---------------------------------------------------------------- Android resources (res/values*/strings.xml)
def _android_inner(el):
    """Text content of a resource element, including inline markup such as <b>..</b>."""
    if len(el) == 0:
        return el.text or ""
    import html as _html
    raw = (el.text or "") + "".join(ET.tostring(c, encoding="unicode") for c in list(el))
    return _html.unescape(raw)


def _android_set_inner(el, value):
    """Replace a resource element's content. Inline markup stays markup, bare & is escaped."""
    for c in list(el):
        el.remove(c)
    if "<" in value or "&" in value:
        frag = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", value)
        try:
            holder = ET.fromstring("<x>%s</x>" % frag)
        except ET.ParseError:
            el.text = value
            return
        el.text = holder.text
        for c in list(holder):
            el.append(c)
    else:
        el.text = value


def load_android_xml(text, enc, **opt):
    """Android string resources: <string>, <string-array>, <plurals>. Keys are never touched."""
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    try:
        root = ET.fromstring(text, parser=parser)
    except ET.ParseError as e:
        raise ValueError("invalid Android XML: %s" % e)
    if root.tag != "resources":
        raise ValueError("not an Android resources file (root element is <%s>)" % root.tag)
    decl = re.match(r"\s*(<\?xml[^>]*\?>)", text)
    targets = []          # (path tuple, kind)
    entries = []

    def record(path, el):
        # Android values XML uses a plain translatable="false" attribute; accept the namespaced form too.
        if el.get("translatable") == "false" or el.get("{%s}translatable" % ANDROID_NS) == "false":
            return
        val = _android_inner(el)
        if val.strip():
            entries.append(val)
            targets.append(path)

    for ci, el in enumerate(list(root)):
        if el.tag == "string":
            record((ci,), el)
        elif el.tag in ("string-array", "plurals"):
            for ii, item in enumerate(list(el)):
                if item.tag == "item":
                    record((ci, ii), item)
    locale = ""
    m = re.search(r"values-([A-Za-z0-9+\-_]+)", str(opt.get("source_path", "")))
    if m:
        locale = m.group(1)

    def render(trans):
        d = copy.deepcopy(root)
        for i, tr in trans.items():
            path = targets[i]
            node = d
            for idx in path:
                node = list(node)[idx]
            _android_set_inner(node, tr)
        body = ET.tostring(d, encoding="unicode")
        head = (decl.group(1) + "\n") if decl else ""
        return head + body + ("\n" if text.endswith("\n") else "")

    return Doc("xml", entries, render, enc,
               {"adapter": "android_xml", "locale": locale, "resources": len(entries)})


# ---------------------------------------------------------------- Ren'Py translation files (game/tl/<lang>/*.rpy)
_RPY_STR = re.compile(r'"((?:[^"\\]|\\.)*)"')


def _rpy_unescape(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
                  .get(m.group(1), "\\" + m.group(1)), s)


def _rpy_escape(s):
    return (s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
             .replace("\r", "").replace("\t", "\\t"))


def load_renpy_tl(text, enc, **opt):
    """Ren'Py generated translation file: translate the ``new`` values and say/menu lines.

    Generation of tl files stays with the official SDK (``renpy <project> translate <lang>``);
    this adapter edits files that already exist, which is the documented modding workflow.
    """
    lines = text.splitlines(keepends=True)
    entries, slots = [], []      # slots: (line index, prefix, suffix, kind)
    in_strings = False
    pending_old = None
    for i, raw in enumerate(lines):
        body = raw.rstrip("\r\n")
        eol = raw[len(body):]
        s = body.strip()
        if not s or s.startswith("#"):
            continue
        if re.match(r"^translate\s+\S+\s+\S+\s*:", s):
            in_strings = bool(re.match(r"^translate\s+\S+\s+strings\s*:", s))
            continue
        m = re.match(r"^(\s*old\s+)(\"(?:[^\"\\]|\\.)*\")(\s*)$", body)
        if m and in_strings:
            pending_old = (i, m.group(1), _rpy_unescape(m.group(2)[1:-1]), eol)
            continue
        m = re.match(r"^(\s*new\s+)(\"(?:[^\"\\]|\\.)*\")(\s*)$", body)
        if m and pending_old:
            src_i, prefix, src, _ = pending_old
            if src.strip():
                entries.append(src)
                slots.append((i, m.group(1), m.group(3) + eol, "new"))
            pending_old = None
            continue
        if in_strings:
            continue
        # say / menu statement inside a dialogue translation block: replace the quoted text
        if re.match(r"^\s*(translate|label|init|python|define|default|style|screen|image|transform|"
                    r"show|hide|scene|play|stop|queue|with|return|jump|call|if|elif|else|while|menu)\b", body):
            continue
        m = re.match(r'^(\s*(?:[A-Za-z_]\w*(?:\s+[A-Za-z_]\w*)*\s+)?)("(?:[^"\\]|\\.)*")(.*)$', body)
        if m:
            src = _rpy_unescape(m.group(2)[1:-1])
            if src.strip():
                entries.append(src)
                slots.append((i, m.group(1), m.group(3) + eol, "say"))

    def render(trans):
        out = list(lines)
        for i, tr in trans.items():
            n, prefix, suffix, _kind = slots[i]
            out[n] = prefix + '"%s"' % _rpy_escape(tr) + suffix
        return "".join(out)

    return Doc("renpy", entries, render, enc,
               {"adapter": "renpy_tl", "slots": len(slots)})


# ---------------------------------------------------------------- registry
LOADERS = {"json": load_json, "rpgmaker": load_rpgmaker, "csv": load_csv, "po": load_po,
           "txt": load_txt, "kv": load_kv, "xml": load_android_xml, "renpy": load_renpy_tl}

EXT = {".json": "json", ".csv": "csv", ".tsv": "csv", ".po": "po", ".pot": "po", ".txt": "txt",
       ".ini": "kv", ".kv": "kv", ".properties": "kv", ".lang": "kv", ".cfg": "kv",
       ".xml": "xml", ".rpy": "renpy"}

# Honest metadata used by the UI, docs and the compatibility matrix.
ADAPTERS = {
    "json": {"title": "JSON (nested, string values)", "ext": [".json"], "platform": "any",
             "verified": True, "roundtrip": "structure preserved",
             "notes": "All string values are translated. Use the RPG Maker adapter for game data files."},
    "rpgmaker": {"title": "RPG Maker MV/MZ data JSON", "ext": [".json"], "platform": "windows",
                 "verified": True, "roundtrip": "structure preserved",
                 "notes": "Only display text fields and Show Text/Choices commands; asset names are never touched."},
    "csv": {"title": "CSV / TSV", "ext": [".csv", ".tsv"], "platform": "any", "verified": True,
            "roundtrip": "columns preserved",
            "notes": "Pick the source column; the destination column is created when missing. Godot CSV works."},
    "po": {"title": "gettext PO/POT", "ext": [".po", ".pot"], "platform": "any", "verified": True,
           "roundtrip": "comments and plurals preserved",
           "notes": "Compile to .mo with msgfmt after translating."},
    "txt": {"title": "Plain text (line by line)", "ext": [".txt"], "platform": "any", "verified": True,
            "roundtrip": "line order preserved", "notes": "One translatable string per line."},
    "kv": {"title": "key=value (XUnity.AutoTranslator, .ini, .properties)", "ext": [".ini", ".kv", ".properties", ".lang", ".cfg"],
           "platform": "any", "verified": True, "roundtrip": "keys and comments preserved",
           "notes": "Empty values fall back to the key as the source string."},
    "xml": {"title": "Android string resources (res/values*/strings.xml)", "ext": [".xml"], "platform": "android",
            "verified": True, "roundtrip": "XML valid, keys/attributes preserved",
            "notes": "Supports strings, string-array and plurals. Raw APK resources are binary: decode with apktool first."},
    "renpy": {"title": "Ren'Py translation files (game/tl/<lang>/*.rpy)", "ext": [".rpy"], "platform": "windows",
              "verified": True, "roundtrip": "only quoted text changes",
              "notes": "Run the official 'renpy <project> translate <lang>' first, then translate the tl files."},
}


def describe_adapters():
    return [dict(id=k, **v) for k, v in ADAPTERS.items()]


def detect_format(path):
    return EXT.get(Path(path).suffix.lower(), "txt")


def load(path, data=None, fmt=None, **opt):
    if data is None:
        data = Path(path).read_bytes()
    fmt = fmt or detect_format(path)
    if fmt not in LOADERS:
        raise ValueError("unknown format: %s" % fmt)
    text, enc = decode(data)
    suffix = Path(path).suffix.lower()
    if suffix == ".tsv" and "delimiter" not in opt:
        opt["delimiter"] = "\t"
    if fmt in ("xml", "renpy"):
        opt.setdefault("source_path", str(path))
    return LOADERS[fmt](text, enc, **opt)
