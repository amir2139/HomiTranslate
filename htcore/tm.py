"""Translation memory: exact and fuzzy matches with full provenance.

The memory stores where a translation came from (provider, model, profile, glossary
fingerprint, file/line) so a reviewer can tell a hand-approved string from a raw machine
translation. Human-approved entries are preferred and never overwritten silently.
"""
import csv
import difflib
import io
import re
import sqlite3
import time
from pathlib import Path

from .pathsafe import atomic_write_text


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


class TranslationMemory:
    def __init__(self, path=":memory:"):
        self.path = str(path)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.cx = sqlite3.connect(self.path, check_same_thread=False)
        self.cx.row_factory = sqlite3.Row
        self.cx.execute("PRAGMA journal_mode=WAL")
        self._migrate()

    def _migrate(self):
        self.cx.execute("""CREATE TABLE IF NOT EXISTS tm(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            src TEXT NOT NULL, tr TEXT NOT NULL, tgt TEXT NOT NULL, src_lang TEXT DEFAULT '',
            file TEXT DEFAULT '', line_id INTEGER, provider TEXT, model TEXT, profile TEXT,
            glossary_hash TEXT, approved INTEGER DEFAULT 0, origin TEXT DEFAULT 'translation',
            created_at REAL, updated_at REAL)""")
        cols = [r[1] for r in self.cx.execute("PRAGMA table_info(tm)").fetchall()]
        extra = {"src_lang": "TEXT DEFAULT ''", "file": "TEXT DEFAULT ''", "line_id": "INTEGER",
                 "provider": "TEXT", "model": "TEXT", "profile": "TEXT", "glossary_hash": "TEXT",
                 "approved": "INTEGER DEFAULT 0", "origin": "TEXT DEFAULT 'translation'",
                 "created_at": "REAL", "updated_at": "REAL"}
        for col, ddl in extra.items():
            if col not in cols:
                self.cx.execute("ALTER TABLE tm ADD COLUMN %s %s" % (col, ddl))
        if "norm" not in cols:
            self.cx.execute("ALTER TABLE tm ADD COLUMN norm TEXT DEFAULT ''")
            for r in self.cx.execute("SELECT id, src FROM tm").fetchall():
                self.cx.execute("UPDATE tm SET norm=? WHERE id=?", (_norm(r["src"]), r["id"]))
        self.cx.execute("CREATE INDEX IF NOT EXISTS tm_norm ON tm(norm, tgt)")
        self.cx.execute("CREATE INDEX IF NOT EXISTS tm_tgt ON tm(tgt)")
        self.cx.commit()

    # ------------------------------------------------------------ writes
    def add(self, src, tr, tgt, src_lang="", file="", line_id=None, provider=None, model=None,
            profile=None, glossary_hash=None, approved=False, origin="translation"):
        if not isinstance(src, str) or not isinstance(tr, str) or not src.strip() or not tr.strip():
            return None
        now = time.time()
        existing = self.cx.execute(
            "SELECT id, approved FROM tm WHERE norm=? AND tgt=? AND tr=?", (_norm(src), tgt, tr)).fetchone()
        if existing:
            if approved and not existing["approved"]:
                self.cx.execute("UPDATE tm SET approved=1, updated_at=? WHERE id=?", (now, existing["id"]))
                self.cx.commit()
            return existing["id"]
        cur = self.cx.execute(
            "INSERT INTO tm(src,tr,tgt,src_lang,file,line_id,provider,model,profile,glossary_hash,"
            "approved,origin,created_at,updated_at,norm) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (src, tr, tgt, src_lang or "", file or "", line_id, provider, model, profile, glossary_hash,
             1 if approved else 0, origin, now, now, _norm(src)))
        self.cx.commit()
        return cur.lastrowid

    def approve(self, tm_id, approved=True):
        self.cx.execute("UPDATE tm SET approved=?, updated_at=? WHERE id=?",
                        (1 if approved else 0, time.time(), tm_id))
        self.cx.commit()

    def delete(self, tm_id):
        self.cx.execute("DELETE FROM tm WHERE id=?", (tm_id,))
        self.cx.commit()

    def clear(self, tgt=None):
        if tgt:
            self.cx.execute("DELETE FROM tm WHERE tgt=?", (tgt,))
        else:
            self.cx.execute("DELETE FROM tm")
        self.cx.commit()

    # ------------------------------------------------------------ reads
    def _row(self, r):
        if not r:
            return None
        d = dict(r)
        d["approved"] = bool(d.get("approved"))
        return d

    def get(self, tm_id):
        return self._row(self.cx.execute("SELECT * FROM tm WHERE id=?", (tm_id,)).fetchone())

    def exact(self, src, tgt):
        """Best approved exact match, then best exact match. Prefers approved entries."""
        r = self.cx.execute(
            "SELECT * FROM tm WHERE norm=? AND tgt=? ORDER BY approved DESC, updated_at DESC LIMIT 1",
            (_norm(src), tgt)).fetchone()
        return self._row(r)

    def fuzzy(self, src, tgt, min_ratio=0.6, limit=5):
        n = _norm(src)
        if not n:
            return []
        lo, hi = int(len(n) * 0.55), int(len(n) * 1.9) + 4
        rows = self.cx.execute(
            "SELECT * FROM tm WHERE tgt=? AND length(norm) BETWEEN ? AND ? ORDER BY approved DESC LIMIT 4000",
            (tgt, lo, hi)).fetchall()
        scored = []
        for r in rows:
            ratio = difflib.SequenceMatcher(None, n, r["norm"] or "").ratio()
            if ratio >= min_ratio:
                scored.append((ratio, r))
        scored.sort(key=lambda t: (-t[0], -int(t[1]["approved"]), -(t[1]["updated_at"] or 0)))
        seen, out = set(), []
        for ratio, r in scored:
            d = self._row(r)
            if d["tr"] in seen:
                continue
            seen.add(d["tr"])
            d["score"] = round(ratio, 3)
            d["kind"] = "exact" if ratio >= 0.999 else "fuzzy"
            out.append(d)
            if len(out) >= limit:
                break
        return out

    def suggestions(self, src, tgt, min_ratio=0.6, limit=5):
        ex = self.exact(src, tgt)
        out = []
        if ex:
            ex = dict(ex); ex["score"] = 1.0; ex["kind"] = "exact"
            out.append(ex)
        for s in self.fuzzy(src, tgt, min_ratio=min_ratio, limit=limit + 1):
            if ex and s.get("tr") == ex.get("tr"):
                continue
            out.append(s)
        return out[:limit]

    def search(self, q="", tgt=None, limit=200):
        sql, args = "SELECT * FROM tm WHERE 1=1", []
        if q:
            sql += " AND (src LIKE ? OR tr LIKE ?)"
            args += ["%" + q + "%"] * 2
        if tgt:
            sql += " AND tgt=?"
            args.append(tgt)
        sql += " ORDER BY approved DESC, updated_at DESC LIMIT ?"
        args.append(limit)
        return [self._row(r) for r in self.cx.execute(sql, args).fetchall()]

    def stats(self):
        out = {"total": 0, "approved": 0, "languages": {}}
        for r in self.cx.execute("SELECT tgt, COUNT(*) c, SUM(approved) a FROM tm GROUP BY tgt").fetchall():
            out["languages"][r["tgt"]] = {"entries": r["c"], "approved": r["a"] or 0}
            out["total"] += r["c"]
            out["approved"] += r["a"] or 0
        return out

    # ------------------------------------------------------------ import / export
    def export_csv(self, path, tgt=None):
        buf = io.StringIO(newline="")
        w = csv.writer(buf)
        w.writerow(["id", "src", "tr", "tgt", "approved", "provider", "model", "profile", "origin", "updated_at"])
        sql, args = "SELECT * FROM tm", []
        if tgt:
            sql += " WHERE tgt=?"
            args.append(tgt)
        for r in self.cx.execute(sql, args).fetchall():
            w.writerow([r["id"], r["src"], r["tr"], r["tgt"], int(r["approved"]), r["provider"] or "",
                        r["model"] or "", r["profile"] or "", r["origin"] or "", r["updated_at"] or ""])
        return atomic_write_text(path, buf.getvalue())

    def import_csv(self, path, tgt="fa", approved=False, origin="import"):
        data = Path(path).read_bytes()
        text = data.decode("utf-8-sig", errors="replace")
        rows = list(csv.DictReader(io.StringIO(text)))
        if not rows:
            return {"added": 0, "skipped": 0}
        cols = {c.lower(): c for c in rows[0].keys() if c}
        s_col = cols.get("src") or cols.get("source") or cols.get("original")
        t_col = cols.get("tr") or cols.get("translation") or cols.get("target")
        if not s_col or not t_col:
            raise ValueError("TM CSV needs 'src' and 'tr' columns")
        added = skipped = 0
        for r in rows:
            s, t = (r.get(s_col) or "").strip(), (r.get(t_col) or "").strip()
            if not s or not t:
                skipped += 1
                continue
            before = self.stats()["total"]
            self.add(s, t, r.get(cols.get("tgt") or "tgt") or tgt, approved=approved,
                     origin=origin)
            if self.stats()["total"] > before:
                added += 1
            else:
                skipped += 1
        return {"added": added, "skipped": skipped}

    def close(self):
        self.cx.close()
