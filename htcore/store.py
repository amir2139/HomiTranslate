"""sqlite storage: global translation cache + per-file project (resume support).

Schema notes
------------
The translation cache used to be keyed by (source hash, target language). That made a
model change silently reuse translations produced by another model. The cache now stores a
`scope` (provider + model + profile + glossary fingerprint) and keeps old rows under the
`legacy` scope so no user data is lost. Migration happens in place, once, and is safe to
re-run.
"""
import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path

from . import formats

SCHEMA_VERSION = 2


class _DB:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.cx = sqlite3.connect(str(path), check_same_thread=False)
        self.cx.row_factory = sqlite3.Row
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute("PRAGMA foreign_keys=ON")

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

    def columns(self, table):
        with self.lock:
            return [r[1] for r in self.cx.execute("PRAGMA table_info(%s)" % table).fetchall()]

    def close(self):
        with self.lock:
            self.cx.close()


def _h(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def fingerprint(*parts):
    """Stable short fingerprint for cache scopes (provider/model/profile/glossary)."""
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


class Cache(_DB):
    """Source line + target language + scope. Scope keeps models/glossaries apart."""

    def __init__(self, path):
        super().__init__(path)
        self._migrate()

    def _migrate(self):
        cols = self.columns("cache")
        if cols and "scope" not in cols:
            self.run("ALTER TABLE cache RENAME TO cache_legacy")
            cols = []
        self.run("""CREATE TABLE IF NOT EXISTS cache(
                        h TEXT NOT NULL, lang TEXT NOT NULL, scope TEXT NOT NULL DEFAULT 'legacy',
                        tr TEXT NOT NULL, provider TEXT, model TEXT, created_at REAL,
                        PRIMARY KEY(h, lang, scope))""")
        if cols == [] and self.one("SELECT name FROM sqlite_master WHERE type='table' AND name='cache_legacy'"):
            self.run("""INSERT OR IGNORE INTO cache(h, lang, scope, tr, provider, model, created_at)
                        SELECT h, lang, 'legacy', tr, NULL, NULL, ? FROM cache_legacy""", (time.time(),))
            self.run("DROP TABLE cache_legacy")

    def get(self, src, lang, scope="legacy"):
        r = self.one("SELECT tr FROM cache WHERE h=? AND lang=? AND scope=?", (_h(src), lang, scope))
        return r["tr"] if r else None

    def put(self, src, lang, tr, scope="legacy", provider=None, model=None):
        self.run("INSERT OR REPLACE INTO cache VALUES(?,?,?,?,?,?,?)",
                 (_h(src), lang, scope, tr, provider, model, time.time()))

    def stats(self):
        out = {"total": 0, "scopes": []}
        for r in self.all("SELECT scope, COUNT(*) c FROM cache GROUP BY scope ORDER BY c DESC"):
            out["total"] += r["c"]
            out["scopes"].append({"scope": r["scope"], "entries": r["c"]})
        return out

    def clear(self, scope=None):
        if scope:
            self.run("DELETE FROM cache WHERE scope=?", (scope,))
        else:
            self.run("DELETE FROM cache")


class Project(_DB):
    """status: pending | done | edited | skip | flagged | review | approved"""

    def __init__(self, path):
        super().__init__(path)
        self.run("CREATE TABLE IF NOT EXISTS lines(id INTEGER PRIMARY KEY, src TEXT, tr TEXT, status TEXT, note TEXT)")
        self.run("CREATE TABLE IF NOT EXISTS glossary(term TEXT PRIMARY KEY, tr TEXT, count INTEGER, user INTEGER DEFAULT 0)")
        self.run("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
        if "note" not in self.columns("lines"):
            self.run("ALTER TABLE lines ADD COLUMN note TEXT DEFAULT ''")

    def meta(self, k, default=None):
        r = self.one("SELECT v FROM meta WHERE k=?", (k,))
        return json.loads(r["v"]) if r else default

    def set_meta(self, k, v):
        self.run("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v)))

    def init_lines(self, entries):
        if self.one("SELECT COUNT(*) c FROM lines")["c"]:
            return
        self.many("INSERT INTO lines VALUES(?,?,NULL,'pending','')", list(enumerate(entries)))

    def counts(self):
        out = {"total": 0, "pending": 0, "done": 0, "edited": 0, "skip": 0, "flagged": 0,
               "review": 0, "approved": 0}
        for r in self.all("SELECT status, COUNT(*) c FROM lines GROUP BY status"):
            out[r["status"]] = r["c"]
            out["total"] += r["c"]
        return out

    def pending(self):
        return self.all("SELECT id, src FROM lines WHERE status='pending' ORDER BY id")

    def get(self, i):
        return self.one("SELECT * FROM lines WHERE id=?", (i,))

    def neighbors(self, lo, hi, n):
        before = self.all("SELECT src FROM lines WHERE id<? AND id>=? ORDER BY id", (lo, lo - n))
        after = self.all("SELECT src FROM lines WHERE id>? AND id<=? ORDER BY id", (hi, hi + n))
        return [r["src"] for r in before], [r["src"] for r in after]

    def set_tr(self, ids, tr, status, note=""):
        self.many("UPDATE lines SET tr=?, status=?, note=? WHERE id=?", [(tr, status, note, i) for i in ids])

    def reset(self, ids):
        self.many("UPDATE lines SET tr=NULL, status='pending', note='' WHERE id=?", [(i,) for i in ids])

    def reset_flagged(self):
        self.run("UPDATE lines SET tr=NULL, status='pending', note='' WHERE status='flagged'")

    def page(self, flt="all", q="", offset=0, limit=100):
        where, args = [], []
        if flt in ("flagged", "pending", "edited", "review", "approved", "done", "skip"):
            where.append("status=?")
            args.append(flt)
        if q:
            where.append("(src LIKE ? OR tr LIKE ?)")
            args += ["%" + q + "%"] * 2
        w = (" WHERE " + " AND ".join(where)) if where else ""
        total = self.one("SELECT COUNT(*) c FROM lines" + w, args)["c"]
        rows = self.all("SELECT * FROM lines%s ORDER BY id LIMIT ? OFFSET ?" % w, args + [limit, offset])
        return total, rows

    def translations(self):
        return {r["id"]: r["tr"] for r in self.all(
            "SELECT id, tr FROM lines WHERE status IN ('done','edited','review','approved') AND tr IS NOT NULL")}

    # glossary
    def gl_all(self):
        return self.all("SELECT term, tr, count, user FROM glossary ORDER BY count DESC, term")

    def gl_set(self, term, tr, count=None, user=0):
        old = self.one("SELECT count FROM glossary WHERE term=?", (term,))
        c = count if count is not None else (old["count"] if old else 0)
        self.run("INSERT OR REPLACE INTO glossary VALUES(?,?,?,?)", (term, tr, c, user))

    def gl_del(self, term):
        self.run("DELETE FROM glossary WHERE term=?", (term,))

    def gl_dict(self):
        return {g["term"]: g["tr"] for g in self.gl_all() if g["tr"]}


def open_project(path, target="fa", fmt=None, workdir=".homitranslate", data=None, **opt):
    path = Path(path)
    if data is None:
        data = path.read_bytes()
    fmt = fmt or formats.detect_format(path)
    doc = formats.load(path, data, fmt, target=target, **opt)
    key = _h(json.dumps([fmt, target, sorted(opt.items(), key=str)]) + hashlib.sha1(data).hexdigest())[:10]
    proj = Project(Path(workdir) / ("%s-%s.db" % (path.stem, key)))
    proj.init_lines(doc.entries)
    proj.set_meta("path", str(path))
    proj.set_meta("target", target)
    proj.set_meta("fmt", fmt)
    return proj, doc
