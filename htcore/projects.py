"""Studio projects: multi-file localization projects stored in one sqlite database each.

A project owns:
  * files   - imported resources (path, adapter, original bytes are never modified)
  * lines   - source/target text with a status and note
  * glossary- preferred, forbidden and category terms
  * qa      - the latest QA findings per line and a history of runs
  * exports / activity - audit trail

The database uses ``PRAGMA user_version`` and additive migrations so older project files
open without losing data.
"""
import csv
import hashlib
import io
import json
import re
import shutil
import sqlite3
import threading
import time
import uuid
import zipfile
from pathlib import Path

from . import formats, qa
from .pathsafe import (UnsafePath, atomic_write_text, backup_file, safe_extract_zip, safe_join)
from .store import fingerprint
from .tm import TranslationMemory

SCHEMA_VERSION = 2
STATUSES = ("pending", "done", "edited", "review", "approved", "skip", "flagged", "failed")
GLOSSARY_KINDS = ("preferred", "forbidden", "character", "location", "item", "skill", "ui")


def _now():
    return time.time()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def slugify(name):
    s = re.sub(r"[^a-zA-Z0-9\u0600-\u06FF]+", "-", (name or "project").strip()).strip("-").lower()
    return (s or "project")[:40]


class StudioProject:
    def __init__(self, folder, create=False):
        self.folder = Path(folder)
        self.db_path = self.folder / "project.db"
        if not self.db_path.exists():
            if create:
                self.folder.mkdir(parents=True, exist_ok=True)
            else:
                raise ValueError("project not found: %s" % folder)
        self.lock = threading.RLock()
        self.cx = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.cx.row_factory = sqlite3.Row
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    # ------------------------------------------------------------ schema
    def _migrate(self):
        version = self.cx.execute("PRAGMA user_version").fetchone()[0]
        self.cx.executescript("""
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS files(
            id INTEGER PRIMARY KEY AUTOINCREMENT, rel_path TEXT UNIQUE NOT NULL,
            abs_path TEXT, fmt TEXT, encoding TEXT DEFAULT 'utf-8', status TEXT DEFAULT 'active',
            sha256 TEXT, size INTEGER DEFAULT 0, entries INTEGER DEFAULT 0,
            load_opts TEXT DEFAULT '{}', doc_info TEXT DEFAULT '{}', added_at REAL);
        CREATE TABLE IF NOT EXISTS lines(
            id INTEGER PRIMARY KEY AUTOINCREMENT, file_id INTEGER NOT NULL REFERENCES files(id),
            idx INTEGER NOT NULL, src TEXT NOT NULL, tr TEXT, status TEXT DEFAULT 'pending',
            note TEXT DEFAULT '', UNIQUE(file_id, idx));
        CREATE TABLE IF NOT EXISTS glossary(
            id INTEGER PRIMARY KEY AUTOINCREMENT, term TEXT NOT NULL, tr TEXT DEFAULT '',
            kind TEXT DEFAULT 'preferred', case_sensitive INTEGER DEFAULT 1, scope TEXT DEFAULT '',
            note TEXT DEFAULT '', user INTEGER DEFAULT 1, count INTEGER DEFAULT 0,
            UNIQUE(term, kind));
        CREATE TABLE IF NOT EXISTS qa_findings(
            id INTEGER PRIMARY KEY AUTOINCREMENT, line_id INTEGER NOT NULL, code TEXT,
            severity TEXT, message TEXT, fixable INTEGER DEFAULT 0, data TEXT DEFAULT '{}',
            run_id INTEGER);
        CREATE TABLE IF NOT EXISTS qa_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL,
            target TEXT, summary TEXT DEFAULT '{}', findings TEXT DEFAULT '[]', total INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS exports(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL,
            kind TEXT, path TEXT, manifest TEXT DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL,
            kind TEXT, message TEXT);
        CREATE INDEX IF NOT EXISTS lines_file ON lines(file_id, idx);
        CREATE INDEX IF NOT EXISTS lines_status ON lines(status);
        CREATE INDEX IF NOT EXISTS qa_line ON qa_findings(line_id);
        """)
        if version < SCHEMA_VERSION:
            self.cx.execute("PRAGMA user_version=%d" % SCHEMA_VERSION)
        self.cx.commit()

    # ------------------------------------------------------------ low level
    def run(self, sql, args=()):
        with self.lock:
            cur = self.cx.execute(sql, args)
            self.cx.commit()
            return cur

    def many(self, sql, rows):
        with self.lock:
            self.cx.executemany(sql, rows)
            self.cx.commit()

    def all(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.cx.execute(sql, args).fetchall()]

    def one(self, sql, args=()):
        r = self.all(sql, args)
        return r[0] if r else None

    # ------------------------------------------------------------ meta
    def meta(self, k, default=None):
        r = self.one("SELECT v FROM meta WHERE k=?", (k,))
        return json.loads(r["v"]) if r else default

    def set_meta(self, k, v):
        self.run("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))

    def info(self):
        m = {r["k"]: json.loads(r["v"]) for r in self.all("SELECT k, v FROM meta")}
        m["id"] = self.folder.name
        m["counts"] = self.counts()
        m["files"] = self.files()
        m["glossary_count"] = self.one("SELECT COUNT(*) c FROM glossary")["c"]
        m["qa_latest"] = self.latest_qa()
        return m

    def touch(self):
        self.set_meta("updated_at", _now())

    def activity(self, kind, message):
        self.run("INSERT INTO activity(created_at, kind, message) VALUES(?,?,?)", (_now(), kind, message))

    def activities(self, limit=50):
        return self.all("SELECT * FROM activity ORDER BY id DESC LIMIT ?", (limit,))

    # ------------------------------------------------------------ files & lines
    def add_file(self, abs_path, rel_path, fmt, load_opts=None, data=None):
        """Import one resource: parses it, stores its lines. Never writes to abs_path."""
        abs_path = Path(abs_path)
        load_opts = load_opts or {}
        existing = self.one("SELECT id FROM files WHERE rel_path=?", (rel_path,))
        if existing:
            raise ValueError("file already imported: %s" % rel_path)
        if data is None:
            data = abs_path.read_bytes()
        doc = formats.load(abs_path, data, fmt, **load_opts)
        info = dict(doc.info)
        info["encoding"] = doc.encoding
        cur = self.run("INSERT INTO files(rel_path, abs_path, fmt, encoding, sha256, size, entries, load_opts, doc_info, added_at)"
                       " VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (rel_path, str(abs_path), fmt, doc.encoding, _sha(data), len(data), len(doc.entries),
                        json.dumps(load_opts, ensure_ascii=False), json.dumps(info, ensure_ascii=False), _now()))
        fid = cur.lastrowid
        self.many("INSERT INTO lines(file_id, idx, src, tr, status, note) VALUES(?,?,?,NULL,'pending','')",
                  [(fid, i, e) for i, e in enumerate(doc.entries)])
        # Seed the TM with the project's own approved memory? no: entries start pending.
        self.touch()
        self.activity("import", "Imported %s (%d lines)" % (rel_path, len(doc.entries)))
        return fid

    def files(self, include_archived=False):
        sql = "SELECT id, rel_path, abs_path, fmt, encoding, status, sha256, size, entries, load_opts, doc_info, added_at FROM files"
        if not include_archived:
            sql += " WHERE status='active'"
        rows = self.all(sql + " ORDER BY id")
        for r in rows:
            r["load_opts"] = json.loads(r["load_opts"] or "{}")
            r["doc_info"] = json.loads(r["doc_info"] or "{}")
            r["exists"] = Path(r["abs_path"]).is_file() if r["abs_path"] else False
        return rows

    def file(self, file_id):
        for f in self.files(include_archived=True):
            if f["id"] == int(file_id):
                return f
        return None

    def file_stats(self, file_id):
        c = {"total": 0, "pending": 0, "done": 0, "edited": 0, "skip": 0, "flagged": 0,
             "review": 0, "approved": 0, "failed": 0, "issues": 0}
        for r in self.all("SELECT status, COUNT(*) c FROM lines WHERE file_id=? GROUP BY status", (file_id,)):
            c[r["status"]] = c.get(r["status"], 0) + r["c"]
            c["total"] += r["c"]
        c["issues"] = self.one("SELECT COUNT(DISTINCT f.line_id) c FROM qa_findings f JOIN lines l ON l.id=f.line_id"
                               " WHERE l.file_id=?", (file_id,))["c"]
        return c

    def archive_file(self, file_id, archived=True):
        self.run("UPDATE files SET status=? WHERE id=?", ("archived" if archived else "active", int(file_id)))
        self.touch()

    def remove_file(self, file_id):
        """Remove an imported file and its lines from the project (source file on disk is untouched)."""
        self.run("DELETE FROM qa_findings WHERE line_id IN (SELECT id FROM lines WHERE file_id=?)", (int(file_id),))
        self.run("DELETE FROM lines WHERE file_id=?", (int(file_id),))
        self.run("DELETE FROM files WHERE id=?", (int(file_id),))
        self.touch()

    def counts(self, file_id=None):
        out = {"total": 0}
        for s in STATUSES:
            out[s] = 0
        sql = "SELECT status, COUNT(*) c FROM lines"
        args = ()
        if file_id is not None:
            sql += " WHERE file_id=?"
            args = (int(file_id),)
        for r in self.all(sql + " GROUP BY status", args):
            out[r["status"]] = r["c"]
            out["total"] += r["c"]
        return out

    def progress(self):
        c = self.counts()
        translated = c["done"] + c["edited"] + c["review"] + c["approved"]
        denom = max(1, c["total"] - c["skip"])
        return round(100.0 * translated / denom, 1)

    # ------------------------------------------------------------ lines
    def pending(self, file_id=None):
        sql = "SELECT id, src, file_id FROM lines WHERE status='pending'"
        args = ()
        if file_id is not None:
            sql += " AND file_id=?"
            args = (int(file_id),)
        return self.all(sql + " ORDER BY id", args)

    def get(self, line_id):
        return self.one("SELECT * FROM lines WHERE id=?", (int(line_id),))

    def file_of(self, line_id):
        r = self.one("SELECT file_id FROM lines WHERE id=?", (int(line_id),))
        return r["file_id"] if r else None

    def neighbors(self, lo, hi, n):
        fid = self.file_of(lo)
        if fid is None:
            return [], []
        before = self.all("SELECT src FROM lines WHERE file_id=? AND id<? AND id>=? ORDER BY id", (fid, lo, lo - n))
        after = self.all("SELECT src FROM lines WHERE file_id=? AND id>? AND id<=? ORDER BY id", (fid, hi, hi + n))
        return [r["src"] for r in before], [r["src"] for r in after]

    def set_tr(self, ids, tr, status, note=""):
        if status not in STATUSES:
            raise ValueError("unknown status: %s" % status)
        self.many("UPDATE lines SET tr=?, status=?, note=? WHERE id=?", [(tr, status, note, int(i)) for i in ids])

    def set_status(self, ids, status):
        if status not in STATUSES:
            raise ValueError("unknown status: %s" % status)
        self.many("UPDATE lines SET status=? WHERE id=?", [(status, int(i)) for i in ids])

    def reset(self, ids):
        self.many("UPDATE lines SET tr=NULL, status='pending', note='' WHERE id=?", [(int(i),) for i in ids])

    def reset_flagged(self):
        self.run("UPDATE lines SET tr=NULL, status='pending', note='' WHERE status IN ('flagged','failed')")

    def rows(self, flt="all", q="", file_id=None, offset=0, limit=100):
        """Page through lines. flt: all | status name | issues | any."""
        where, args = ["1=1"], []
        if file_id is not None:
            where.append("l.file_id=?")
            args.append(int(file_id))
        if flt == "issues":
            where.append("EXISTS (SELECT 1 FROM qa_findings f WHERE f.line_id=l.id)")
        elif flt and flt not in ("all", "any"):
            where.append("l.status=?")
            args.append(flt)
        if q:
            where.append("(l.src LIKE ? OR l.tr LIKE ? OR l.note LIKE ?)")
            args += ["%" + q + "%"] * 3
        w = " AND ".join(where)
        total = self.one("SELECT COUNT(*) c FROM lines l WHERE " + w, args)["c"]
        rows = self.all("SELECT l.*, f.rel_path AS file_path FROM lines l JOIN files f ON f.id=l.file_id"
                        " WHERE " + w + " ORDER BY l.id LIMIT ? OFFSET ?", args + [int(limit), int(offset)])
        for r in rows:
            issues = self.all("SELECT code, severity, message, fixable FROM qa_findings WHERE line_id=? ORDER BY id", (r["id"],))
            r["issues"] = issues
            if "src" in r and isinstance(r["src"], str):
                _, codes = formats_protect(r["src"])
                r["placeholders"] = codes
        return total, rows

    def line_ids(self, file_id=None, status=None):
        sql, args = "SELECT id FROM lines", []
        w = []
        if file_id is not None:
            w.append("file_id=?"); args.append(int(file_id))
        if status:
            w.append("status=?"); args.append(status)
        if w:
            sql += " WHERE " + " AND ".join(w)
        return [r["id"] for r in self.all(sql, args)]

    def translations(self, file_id=None):
        sql = "SELECT idx, tr FROM lines WHERE status IN ('done','edited','review','approved') AND tr IS NOT NULL"
        args = ()
        if file_id is not None:
            sql += " AND file_id=?"
            args = (int(file_id),)
        return {r["idx"]: r["tr"] for r in self.all(sql, args)}

    # ------------------------------------------------------------ glossary
    def glossary(self):
        return self.all("SELECT * FROM glossary ORDER BY kind, term COLLATE NOCASE")

    def glossary_entries(self):
        out = []
        for g in self.glossary():
            g["case_sensitive"] = bool(g["case_sensitive"])
            out.append(g)
        return out

    def gl_dict(self, file_id=None):
        """Preferred terms for prompts: {term: translation}."""
        return {g["term"]: g["tr"] for g in self.glossary() if g["kind"] == "preferred" and g["tr"]}

    def glossary_set(self, term, tr="", kind="preferred", case_sensitive=True, note="", scope="", user=1, count=None):
        term = (term or "").strip()
        if not term:
            raise ValueError("term is required")
        if kind not in GLOSSARY_KINDS:
            raise ValueError("unknown glossary kind: %s" % kind)
        cur = self.one("SELECT id, count FROM glossary WHERE term=? AND kind=?", (term, kind))
        c = count if count is not None else (cur["count"] if cur else 0)
        if cur:
            self.run("UPDATE glossary SET tr=?, case_sensitive=?, note=?, scope=?, user=?, count=? WHERE id=?",
                     (tr or "", 1 if case_sensitive else 0, note or "", scope or "", int(user), c, cur["id"]))
            gid = cur["id"]
        else:
            gid = self.run("INSERT INTO glossary(term, tr, kind, case_sensitive, scope, note, user, count) "
                           "VALUES(?,?,?,?,?,?,?,?)",
                           (term, tr or "", kind, 1 if case_sensitive else 0, scope or "", note or "", int(user), c)).lastrowid
        self.touch()
        return gid

    def glossary_delete(self, gid=None, term=None, kind=None):
        if gid is not None:
            self.run("DELETE FROM glossary WHERE id=?", (int(gid),))
        elif term:
            if kind:
                self.run("DELETE FROM glossary WHERE term=? AND kind=?", (term, kind))
            else:
                self.run("DELETE FROM glossary WHERE term=?", (term,))
        self.touch()

    def glossary_import_csv(self, text):
        rows = list(csv.DictReader(io.StringIO(text)))
        if rows and not ({"term"} & {c.lower() for c in rows[0].keys()}):
            # simple two-column format: term,translation
            rows = list(csv.DictReader(io.StringIO(text), fieldnames=["term", "tr", "kind", "case_sensitive", "note"]))
        added = updated = 0
        for r in rows:
            low = {k.lower(): (v or "") for k, v in r.items() if k}
            term = (low.get("term") or "").strip()
            if not term:
                continue
            kind = (low.get("kind") or "preferred").strip() or "preferred"
            if kind not in GLOSSARY_KINDS:
                kind = "preferred"
            tr = (low.get("tr") or low.get("translation") or "").strip()
            cs = (low.get("case_sensitive") or "1").strip().lower() not in ("0", "false", "no")
            note = (low.get("note") or "").strip()
            exists = self.one("SELECT id FROM glossary WHERE term=? AND kind=?", (term, kind))
            self.glossary_set(term, tr, kind, cs, note, user=1)
            if exists:
                updated += 1
            else:
                added += 1
        return {"added": added, "updated": updated}

    def glossary_export_csv(self):
        buf = io.StringIO(newline="")
        w = csv.writer(buf)
        w.writerow(["term", "tr", "kind", "case_sensitive", "note"])
        for g in self.glossary():
            w.writerow([g["term"], g["tr"], g["kind"], int(g["case_sensitive"]), g["note"] or ""])
        return buf.getvalue()

    def glossary_version(self):
        return fingerprint([(g["term"], g["tr"], g["kind"], g["case_sensitive"]) for g in self.glossary()])

    # ------------------------------------------------------------ QA
    def run_qa(self, target=None, check_persian=True):
        target = target or self.meta("target_lang", "fa")
        rows = self.all("SELECT id, src, tr, status FROM lines")
        report = qa.analyze_lines(rows, self.glossary(), target, check_persian)
        report["target"] = target
        run_id = self.run("INSERT INTO qa_runs(created_at, target, summary, findings, total) VALUES(?,?,?,?,?)",
                          (_now(), target, json.dumps(report["summary"]), json.dumps(report["findings"]), report["total"])).lastrowid
        self.run("DELETE FROM qa_findings")
        self.many("INSERT INTO qa_findings(line_id, code, severity, message, fixable, data, run_id) VALUES(?,?,?,?,?,?,?)",
                  [(f["line_id"], f["code"], f["severity"], f["message"], 1 if f.get("fixable") else 0,
                    json.dumps(f.get("data", {}), ensure_ascii=False), run_id)
                   for f in report["findings"] if f.get("line_id") is not None])
        self.activity("qa", "QA finished: %s" % json.dumps(report["summary"]))
        return report

    def latest_qa(self):
        r = self.one("SELECT id, created_at, target, summary, total FROM qa_runs ORDER BY id DESC LIMIT 1")
        if not r:
            return None
        r["summary"] = json.loads(r["summary"])
        return r

    def qa_findings(self, severity=None, file_id=None, limit=1000):
        sql = ("SELECT f.*, l.src, l.tr, l.status, l.file_id, fl.rel_path FROM qa_findings f"
               " JOIN lines l ON l.id=f.line_id JOIN files fl ON fl.id=l.file_id WHERE 1=1")
        args = []
        if severity:
            sql += " AND f.severity=?"
            args.append(severity)
        if file_id is not None:
            sql += " AND l.file_id=?"
            args.append(int(file_id))
        sql += " ORDER BY CASE f.severity WHEN 'critical' THEN 0 WHEN 'error' THEN 1 WHEN 'warning' THEN 2 ELSE 3 END, f.line_id LIMIT ?"
        args.append(int(limit))
        rows = self.all(sql, args)
        for r in rows:
            r["data"] = json.loads(r["data"] or "{}")
            r["fixable"] = bool(r["fixable"])
        return rows

    def apply_qa_fixes(self, line_ids=None, apply_all=False):
        """Apply safe Persian/spacing fixes to flagged lines. Returns the change list."""
        rows = self.all("SELECT id, src, tr, status FROM lines WHERE tr IS NOT NULL")
        findings = self.all("SELECT line_id, code, fixable FROM qa_findings WHERE fixable=1")
        preview = qa.fix_preview(rows, findings)
        if not apply_all:
            wanted = set(int(i) for i in (line_ids or []))
            preview = [p for p in preview if p["line_id"] in wanted]
        for p in preview:
            cur = self.get(p["line_id"])
            if cur and cur["tr"] == p["before"]:
                new_status = cur["status"] if cur["status"] in ("approved", "review", "edited") else "edited"
                self.run("UPDATE lines SET tr=?, status=?, note=? WHERE id=?",
                         (p["after"], new_status, "auto-fix", p["line_id"]))
        if preview:
            self.activity("qa_fix", "Applied %d automatic fix(es)" % len(preview))
        return preview

    # ------------------------------------------------------------ rendering / export
    def render_file(self, file_id, shape=False, path_map=None):
        """Render one translated file. Returns (bytes, doc) - never writes over the source."""
        from . import shaper
        f = self.file(file_id)
        if not f:
            raise ValueError("file not found in project")
        src = Path((path_map or {}).get(file_id) or f["abs_path"])
        if not src.is_file():
            raise ValueError("source file is missing: %s" % src)
        data = src.read_bytes()
        doc = formats.load(src, data, f["fmt"], **f["load_opts"])
        trans = self.translations(file_id)
        if shape:
            trans = {i: shaper.shape(t) for i, t in trans.items()}
        return doc.render(trans), doc

    def translated_entities(self):
        """{file_id: {idx: translation}} keyed by the line index inside each file."""
        out = {}
        for r in self.all("SELECT file_id, idx, tr FROM lines WHERE status IN ('done','edited','review','approved') AND tr IS NOT NULL"):
            out.setdefault(r["file_id"], {})[r["idx"]] = r["tr"]
        return out

    def export_file(self, file_id, outdir, shape=False):
        f = self.file(file_id)
        if not f:
            raise ValueError("file not found in project")
        data, _ = self.render_file(file_id, shape=shape)
        outdir = Path(outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        dest = outdir / Path(f["rel_path"]).name
        src = Path(f["abs_path"])
        if src.is_file() and dest.resolve() == src.resolve():
            dest = outdir / ("translated_" + dest.name)
        backup_file(dest, outdir.parent / "backups", suffix=".bak") if dest.exists() else None
        from .pathsafe import atomic_write_bytes
        atomic_write_bytes(dest, data)
        self.run("INSERT INTO exports(created_at, kind, path, manifest) VALUES(?,?,?,?)",
                 (_now(), "file", str(dest.resolve()), json.dumps({"file_id": file_id})))
        self.activity("export", "Exported %s" % dest.name)
        return dest

    def record_tm(self, tm, approved_only=False):
        """Push finished/manual translations into the project's translation memory."""
        target = self.meta("target_lang", "fa")
        sql = ("SELECT l.id, l.src, l.tr, l.status, l.note, f.rel_path FROM lines l JOIN files f ON f.id=l.file_id"
               " WHERE l.tr IS NOT NULL AND l.status IN ('done','edited','review','approved')")
        if approved_only:
            sql += " AND l.status='approved'"
        added = 0
        for r in self.all(sql):
            if r["tr"].strip() == r["src"].strip() and r["status"] == "done":
                continue
            before = tm.stats()["total"]
            tm.add(r["src"], r["tr"], target, file=r["rel_path"], line_id=r["id"],
                   provider="manual" if r["status"] in ("edited", "approved", "review") else None,
                   origin=r["status"], approved=r["status"] == "approved")
            if tm.stats()["total"] > before:
                added += 1
        return added

    # ------------------------------------------------------------ close / backup
    def close(self):
        try:
            self.cx.commit()
        finally:
            self.cx.close()


def formats_protect(text):
    from .protect import protect
    return protect(text)


# ---------------------------------------------------------------- project store
class ProjectStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._open = {}

    def folder(self, pid):
        safe = re.sub(r"[^a-zA-Z0-9_-]", "", str(pid))
        if not safe or safe != str(pid):
            raise UnsafePath("invalid project id")
        return self.root / safe

    def new_id(self, name):
        base = slugify(name)
        pid = base
        while self.folder(pid).exists():
            pid = "%s-%s" % (base, uuid.uuid4().hex[:6])
        return pid

    def create(self, name, game_name="", platform="windows", engine="unknown", source_lang="auto",
               target_lang="fa", profile="natural", notes="", engine_info=None):
        if not (name or "").strip():
            raise ValueError("project name is required")
        pid = self.new_id(name)
        folder = self.root / pid
        folder.mkdir(parents=True)
        (folder / "exports").mkdir()
        (folder / "backups").mkdir()
        proj = StudioProject(folder, create=True)
        now = _now()
        meta = {"id": pid, "name": name.strip(), "game_name": game_name or name.strip(), "platform": platform,
                "engine": engine, "source_lang": source_lang, "target_lang": target_lang,
                "profile": profile, "notes": notes or "", "archived": False,
                "created_at": now, "updated_at": now, "tm_file": "tm.db",
                "engine_info": engine_info or {}}
        for k, v in meta.items():
            proj.set_meta(k, v)
        proj.activity("created", "Project created: %s" % name)
        return proj

    def open(self, pid):
        folder = self.folder(pid)
        if not (folder / "project.db").is_file():
            raise ValueError("project not found: %s" % pid)
        return StudioProject(folder)

    def list(self, include_archived=False):
        out = []
        for folder in sorted(self.root.iterdir()):
            if not folder.is_dir() or not (folder / "project.db").is_file():
                continue
            try:
                proj = StudioProject(folder)
                info = proj.info()
                proj.close()
            except Exception as e:  # a corrupt folder should not hide the others
                out.append({"id": folder.name, "name": folder.name, "error": str(e)})
                continue
            if info.get("archived") and not include_archived:
                continue
            info["progress"] = None
            try:
                p2 = StudioProject(folder)
                info["progress"] = p2.progress()
                p2.close()
            except Exception:
                pass
            out.append(info)
        out.sort(key=lambda p: p.get("updated_at") or 0, reverse=True)
        return out

    def duplicate(self, pid, new_name=None):
        src = self.open(pid)
        info = src.info()
        src.close()
        name = new_name or (info["name"] + " (copy)")
        new_pid = self.new_id(name)
        dest = self.root / new_pid
        dest.mkdir(parents=True)
        shutil.copy2(self.folder(pid) / "project.db", dest / "project.db")
        for extra in ("tm.db",):
            if (self.folder(pid) / extra).exists():
                shutil.copy2(self.folder(pid) / extra, dest / extra)
        proj = StudioProject(dest)
        proj.set_meta("id", new_pid)
        proj.set_meta("name", name)
        proj.set_meta("created_at", _now())
        proj.set_meta("updated_at", _now())
        proj.activity("duplicated", "Duplicated from %s" % pid)
        return proj

    def archive(self, pid, archived=True):
        proj = self.open(pid)
        proj.set_meta("archived", bool(archived))
        proj.touch()
        proj.close()

    def backup(self, pid):
        """Zip the project folder into backups/ and return the archive path."""
        folder = self.folder(pid)
        if not (folder / "project.db").is_file():
            raise ValueError("project not found")
        bdir = folder / "backups"
        bdir.mkdir(exist_ok=True)
        dest = bdir / ("%s-%s.zip" % (pid, time.strftime("%Y%m%d-%H%M%S")))
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(folder.rglob("*")):
                if p.is_file() and "backups" not in p.relative_to(folder).parts and p.name != "project.db-wal" \
                        and p.name != "project.db-shm":
                    zf.write(p, p.relative_to(folder).as_posix())
        proj = self.open(pid)
        proj.run("INSERT INTO exports(created_at, kind, path, manifest) VALUES(?,?,?,?)",
                 (_now(), "backup", str(dest.resolve()), "{}"))
        proj.close()
        return dest

    def restore(self, zip_path, new_name=None):
        """Restore a backup into a NEW project folder. The original project is never touched."""
        folder = self.root / ("restored-" + uuid.uuid4().hex[:8])
        folder.mkdir(parents=True)
        safe_extract_zip(zip_path, folder)
        if not (folder / "project.db").is_file():
            shutil.rmtree(folder, ignore_errors=True)
            raise ValueError("backup does not contain project.db")
        pid = self.new_id(new_name or "restored")
        dest = self.root / pid
        folder.rename(dest)
        proj = StudioProject(dest)
        proj.set_meta("id", pid)
        if new_name:
            proj.set_meta("name", new_name)
        proj.set_meta("updated_at", _now())
        proj.activity("restored", "Restored from backup")
        return proj

    def delete(self, pid, backup_first=True):
        """Archive + zip backup, then remove the project folder. Destructive: API requires confirm."""
        folder = self.folder(pid)
        if not (folder / "project.db").is_file():
            raise ValueError("project not found")
        bpath = self.backup(pid) if backup_first else None
        outside = self.root / "deleted-backups"
        if bpath:
            outside.mkdir(exist_ok=True)
            keep = outside / bpath.name
            shutil.copy2(bpath, keep)
        shutil.rmtree(folder)
        return str(outside / bpath.name) if bpath else None

    def tm(self, pid):
        proj = self.open(pid)
        tm_path = self.folder(pid) / "tm.db"
        proj.close()
        return TranslationMemory(tm_path)
