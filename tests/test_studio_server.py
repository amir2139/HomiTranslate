"""End-to-end tests for the local Studio HTTP API and the legacy single-file API."""
import base64
import copy
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from htcore import config, server
from htcore.jobs import Control

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"

ANDROID_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">My Game</string>
    <string name="welcome">Welcome, <b>%1$s</b>!</string>
    <string name="quit">Quit</string>
</resources>
"""


def b64(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return base64.b64encode(data).decode("ascii")


def make_apk(path, extra=None, strings=ANDROID_XML):
    entries = {
        "AndroidManifest.xml": b"\x03\x00\x08\x00stub",
        "classes.dex": b"dex\n035\0",
        "resources.arsc": b"ARSC",
        "lib/arm64-v8a/libunity.so": b"\x7fELF",
        "res/values/strings.xml": strings.encode("utf-8") if isinstance(strings, str) else strings,
        "res/values-fa/strings.xml": strings.encode("utf-8") if isinstance(strings, str) else strings,
        "res/drawable/icon.png": b"\x89PNG",
        "assets/bin/Data/level0": b"\0\1\2binary",
    }
    entries.update(extra or {})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)


class StudioServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = Path(cls.tmp.name)
        cls.old_workdir = server.WORKDIR
        cls.old_cfg = copy.deepcopy(server.APP.cfg)
        cls.old_config_path = server.APP.config_path
        cls.old_cache = getattr(server.APP, "_cache", None)
        cls.old_cache_name = getattr(server.APP, "_cache_name", None)
        cls.old_scache = getattr(server.APP, "_scache", None)
        cls.old_scache_name = getattr(server.APP, "_scache_name", None)
        server.WORKDIR = cls.root / "w"
        APP = server.APP
        APP.cfg = copy.deepcopy(config.DEFAULTS)
        APP.cfg["backend"] = "mock"
        APP.cfg["target"] = "fa"
        APP.config_path = cls.root / "config.json"
        APP._store = None
        APP._store_root = None
        for attr in ("_cache", "_cache_name", "_scache", "_scache_name"):
            if hasattr(APP, attr):
                delattr(APP, attr)
        cls.token = APP.token
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        APP = server.APP
        APP.cfg = cls.old_cfg
        APP.config_path = cls.old_config_path
        server.WORKDIR = cls.old_workdir
        APP._store = None
        APP._store_root = None
        for attr, val in (("_cache", cls.old_cache), ("_cache_name", cls.old_cache_name),
                          ("_scache", cls.old_scache), ("_scache_name", cls.old_scache_name)):
            if val is None:
                if hasattr(APP, attr):
                    delattr(APP, attr)
            else:
                setattr(APP, attr, val)

    # ------------------------------------------------------------ helpers
    def raw(self, method, path, data=None, headers=None):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, method=method)
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)

    def call(self, path, body=None, token=True, headers=None, method=None):
        hdrs = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs["X-HT"] = "1"
            hdrs["Content-Type"] = "application/json"
        if token:
            hdrs["X-HT-Token"] = self.token
        hdrs.update(headers or {})
        st, raw, _ = self.raw(method or ("POST" if body is not None else "GET"), path, data, hdrs)
        try:
            return st, json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return st, raw

    def ok(self, path, body=None, **kw):
        st, data = self.call(path, body, **kw)
        self.assertEqual(st, 200, "%s -> %s %s" % (path, st, data))
        return data

    def wait_job(self, job_id, timeout=15):
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            last = self.ok("/api/studio/job?id=" + job_id)
            if last["state"] not in ("queued", "running", "paused", "stopping"):
                return last
            time.sleep(0.05)
        self.fail("job %s did not finish: %s" % (job_id, last))

    def make_project(self, name, **extra):
        body = {"name": name, "profile": "natural", "target_lang": "fa"}
        body.update(extra)
        return self.ok("/api/studio/projects/create", body)

    def import_text(self, pid, rel, text):
        return self.ok("/api/studio/project/import-files", {
            "id": pid,
            "files": [{"name": Path(rel).name, "rel_path": rel, "content_b64": b64(text)}],
        })

    # ------------------------------------------------------------ static & security
    def test_01_static_assets_and_security(self):
        st, raw, hdrs = self.raw("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn(b"HomiTranslate", raw)
        self.assertIn(('content="%s"' % self.token).encode(), raw)
        self.assertIn("default-src 'self'", hdrs.get("Content-Security-Policy", ""))
        self.assertEqual(hdrs.get("X-Frame-Options"), "DENY")
        self.assertEqual(hdrs.get("Cache-Control"), "no-store")

        st, raw, hdrs = self.raw("GET", "/assets/app.js")
        self.assertEqual(st, 200)
        self.assertIn("javascript", hdrs.get("Content-Type", ""))
        st, _, _ = self.raw("GET", "/assets/../server.py")
        self.assertEqual(st, 404)
        st, _, _ = self.raw("GET", "/assets/nope.css")
        self.assertEqual(st, 404)

        # studio endpoints refuse requests without the page token
        self.assertEqual(self.call("/api/studio/bootstrap", token=False)[0], 403)
        self.assertEqual(self.call("/api/studio/bootstrap", headers={"X-HT-Token": "wrong"})[0], 403)
        boot = self.ok("/api/studio/bootstrap")
        for key in ("version", "config", "langs", "profiles", "providers", "tools", "statuses",
                    "glossary_kinds", "workspace", "projects", "jobs"):
            self.assertIn(key, boot)
        self.assertNotIn("token", boot)
        self.assertEqual(len(boot["profiles"]), 5)
        self.assertTrue(boot["workspace"].endswith("w"))
        self.assertTrue(any(p["id"] == "mock" for p in boot["providers"]))

        # method rules
        self.assertEqual(self.call("/api/studio/project/translate")[0], 405)   # POST-only route via GET
        self.assertEqual(self.call("/api/studio/does-not-exist")[0], 404)
        self.assertEqual(self.call("/api/studio/job", {"id": "x"}, method="POST")[0], 405)  # GET-only via POST
        self.assertEqual(self.call("/api/studio/no-such", {"x": 1})[0], 404)

        # Early rejections must still deliver the 4xx response when a request body is present
        # (closing with unread bytes can reset the connection on Windows).
        big = json.dumps({"id": "x", "pad": "a" * 100000}).encode("utf-8")
        st, _, _ = self.raw("POST", "/api/studio/job", big,
                            {"X-HT-Token": self.token, "X-HT": "1", "Content-Type": "application/json"})
        self.assertEqual(st, 405)
        st, _, _ = self.raw("POST", "/api/studio/jobs/clear", big,
                            {"X-HT": "1", "Content-Type": "application/json"})
        self.assertEqual(st, 403)

        # POST requires X-HT and a same-origin Host/Origin
        st, _, _ = self.raw("POST", "/api/studio/config/save", b"{}",
                            {"X-HT-Token": self.token, "Content-Type": "application/json", "Host": "evil.example"})
        self.assertEqual(st, 403)
        st, _, _ = self.raw("POST", "/api/studio/config/save", b"{}",
                            {"X-HT-Token": self.token, "Content-Type": "application/json",
                             "Origin": "http://evil.example"})
        self.assertEqual(st, 403)
        st, _, _ = self.raw("POST", "/api/studio/config/save", b"{}",
                            {"X-HT-Token": self.token, "Content-Type": "application/json"})
        self.assertEqual(st, 403)
        # malformed bodies
        st, raw, _ = self.raw("POST", "/api/studio/config/save", b"not json",
                              {"X-HT": "1", "X-HT-Token": self.token, "Content-Type": "application/json"})
        self.assertEqual(st, 400)
        st, raw, _ = self.raw("POST", "/api/studio/config/save", b"[1,2]",
                              {"X-HT": "1", "X-HT-Token": self.token, "Content-Type": "application/json"})
        self.assertEqual(st, 400)
        self.assertEqual(self.call("/api/studio/job?id=missing")[0], 400)
        self.assertEqual(self.call("/api/studio/project?id=../etc")[0], 400)
        # legacy read-only API stays available without the token
        st, state = self.call("/api/state", token=False)
        self.assertEqual(st, 200)
        self.assertIn("version", state)
        st, _ = self.call("/api/stop", token=False)
        self.assertEqual(st, 405)

    # ------------------------------------------------------------ config / providers / tools
    def test_02_config_providers_tools(self):
        APP = server.APP
        res = self.ok("/api/studio/config/save", {
            "backend": "mock", "target": "fa",
            "ollama": {"model": "gemma3:12b", "url": "http://127.0.0.1:11434"},
            "openai": {"api_key": "sk-secret-123", "base_url": "https://api.example.test", "model": "m1"},
            "unknown_future_key": {"keep": True},
        })
        cfg = res["config"]
        self.assertEqual(cfg["openai"]["api_key"], "")
        self.assertTrue(cfg["openai"]["has_key"])
        self.assertEqual(cfg["ollama"]["model"], "gemma3:12b")
        self.assertNotIn("sk-secret-123", json.dumps(res))
        raw = APP.config_path.read_text(encoding="utf-8")
        self.assertIn("sk-secret-123", raw)
        self.assertIn("unknown_future_key", raw)
        self.assertEqual(cfg["unknown_future_key"], {"keep": True})

        # empty api_key / has_key flags from the browser must never erase the saved secret
        res = self.ok("/api/studio/config/save", {"openai": {"api_key": "", "has_key": False, "model": "m2"}})
        self.assertTrue(res["config"]["openai"]["has_key"])
        self.assertEqual(res["config"]["openai"]["model"], "m2")
        self.assertIn("sk-secret-123", APP.config_path.read_text(encoding="utf-8"))
        self.assertEqual(server.APP.cfg["backend"], "mock")

        models = self.ok("/api/studio/providers/models?provider=mock")
        self.assertEqual(models["provider"], "mock")
        self.assertEqual(models["models"], [])
        test = self.ok("/api/studio/providers/test", {"provider": "manual"})
        self.assertTrue(test["ok"])
        test = self.ok("/api/studio/providers/test", {"provider": "mock"})
        self.assertTrue(test["ok"])
        self.assertEqual(test["provider"], "mock")

        tools = self.ok("/api/studio/tools")
        self.assertIn("tools", tools)
        self.assertIn("apktool", tools["tools"])
        ocr = self.ok("/api/studio/ocr/status")
        self.assertIn("available", ocr)
        self.assertIn("lang_map", ocr)
        # api keys never appear in bootstrap
        boot = self.ok("/api/studio/bootstrap")
        self.assertNotIn("sk-secret-123", json.dumps(boot))

    # ------------------------------------------------------------ project lifecycle + translate
    def test_03_project_import_edit_translate(self):
        proj = self.make_project("Demo Quest", game_name="Demo Quest", engine="renpy")
        pid = proj["id"]
        self.assertEqual(proj["platform"], "windows")
        self.assertEqual(proj["target_lang"], "fa")
        self.assertTrue(proj["id"] == pid)

        # duplicate project names get a unique id
        other = self.make_project("Demo Quest")
        self.assertNotEqual(other["id"], pid)

        # multi-file upload with one unsafe relative path (skipped, not fatal)
        imp = self.ok("/api/studio/project/import-files", {
            "id": pid,
            "files": [
                {"name": "intro.txt", "rel_path": "dialogue/intro.txt",
                 "content_b64": b64((SAMPLES / "sample.txt").read_bytes())},
                {"name": "ui.csv", "rel_path": "data/ui.csv",
                 "content_b64": b64((SAMPLES / "sample.csv").read_bytes())},
                {"name": "evil.txt", "rel_path": "../evil.txt", "content_b64": b64("bad")},
                {"name": "broken.txt", "rel_path": "broken.txt", "content_b64": "!!!not-base64!!!"},
            ],
        })
        self.assertEqual(len(imp["imported"]), 2)
        self.assertEqual(len(imp["skipped"]), 2)
        self.assertEqual(imp["project"]["source_lang"], "auto")

        # add a file from a local path, archive/unarchive it, then remove it
        extra_src = self.root / "extra_strings.txt"
        extra_src.write_text("Extra line one\nExtra line two\n", encoding="utf-8")
        added = self.ok("/api/studio/project/file/add", {
            "id": pid, "path": str(extra_src), "rel_path": "extra/extra.txt"})
        fid = added["file_id"]
        self.assertEqual(len(added["project"]["files"]), 3)
        arch = self.ok("/api/studio/project/file/archive", {"id": pid, "file_id": fid, "archived": True})
        self.assertNotIn(fid, [f["id"] for f in arch["files"]])  # archived files are hidden from the active list
        unarch = self.ok("/api/studio/project/file/archive", {"id": pid, "file_id": fid, "archived": False})
        self.assertIn(fid, [f["id"] for f in unarch["files"]])
        rem = self.ok("/api/studio/project/file/remove", {"id": pid, "file_id": fid})
        self.assertEqual(len(rem["files"]), 2)
        # unsafe inputs are rejected
        self.assertEqual(self.call("/api/studio/project/file/add", {
            "id": pid, "path": str(extra_src), "rel_path": "/abs/path.txt"})[0], 400)
        self.assertEqual(self.call("/api/studio/project/file/add", {"id": pid, "path": "/no/such/file"})[0], 400)

        # paging / filters / single line
        lines = self.ok("/api/studio/project/lines?id=%s&filter=all&limit=100" % pid)
        self.assertGreaterEqual(lines["total"], 8)
        self.assertTrue(all("placeholders" in r for r in lines["rows"]))
        self.assertEqual(lines["counts"]["pending"], lines["counts"]["total"])
        row = next(r for r in lines["rows"] if "<b>" in r["src"])
        lid = row["id"]
        one = self.ok("/api/studio/project/line?id=%s&line_id=%d" % (pid, lid))
        self.assertEqual(one["row"]["src"], row["src"])
        self.assertIn("<b>", one["row"]["placeholders"])
        self.assertIn("</b>", one["row"]["placeholders"])

        # edit + status changes + reset
        saved = self.ok("/api/studio/project/line/save", {
            "id": pid, "line_id": lid, "tr": "متن آزمایشی", "status": "edited", "note": "n1"})
        self.assertEqual(saved["row"]["tr"], "متن آزمایشی")
        self.assertEqual(saved["row"]["status"], "edited")
        self.assertEqual(saved["counts"]["edited"], 1)
        blank = self.ok("/api/studio/project/line/save", {
            "id": pid, "line_id": lid, "tr": "   ", "status": "edited"})
        self.assertEqual(blank["row"]["status"], "pending")
        self.assertIsNone(blank["row"]["tr"])
        ids = [r["id"] for r in lines["rows"][:2]]
        st = self.ok("/api/studio/project/lines/status", {"id": pid, "ids": ids, "status": "review"})
        self.assertEqual(st["updated"], 2)
        self.assertEqual(st["counts"]["review"], 2)
        rs = self.ok("/api/studio/project/lines/reset", {"id": pid, "ids": ids})
        self.assertEqual(rs["reset"], 2)
        self.assertEqual(rs["counts"]["review"], 0)
        self.assertEqual(self.call("/api/studio/project/lines/status", {
            "id": pid, "ids": ids, "status": "bogus"})[0], 400)

        # single-line retranslate through the mock provider
        rt = self.ok("/api/studio/project/line/retranslate", {"id": pid, "line_id": lid, "provider": "mock"})
        self.assertTrue(rt["translated"])
        self.assertNotEqual(rt["row"]["tr"], "متن آزمایشی")
        self.assertEqual(rt["row"]["status"], "done")
        rc = self.ok("/api/studio/project/lines/reset", {"id": pid, "ids": [lid]})

        # manual provider is refused for translate
        self.assertEqual(self.call("/api/studio/project/translate", {
            "id": pid, "provider": "manual"})[0], 400)

        # background translation job
        started = self.ok("/api/studio/project/translate", {
            "id": pid, "provider": "mock", "tm": True, "batch": 10})
        job = self.wait_job(started["job"]["id"])
        self.assertEqual(job["state"], "done", job)
        res = job["result"]
        self.assertEqual(res["project"], pid)
        self.assertEqual(res["provider"], "mock")
        self.assertGreater(res["tm_added"], 0)
        self.assertEqual(res["counts"]["pending"], 0)
        self.assertEqual(res["counts"]["flagged"], 0)
        self.assertGreaterEqual(res["counts"]["done"], 8)

        # TM endpoints
        tm_view = self.ok("/api/studio/project/tm?id=%s&q=Welcome" % pid)
        self.assertGreaterEqual(tm_view["stats"]["total"], res["tm_added"])
        self.assertGreaterEqual(len(tm_view["items"]), 1)
        sug = self.ok("/api/studio/project/suggest?id=%s&line_id=%d" % (pid, lid))
        self.assertIsInstance(sug["suggestions"], list)
        rec = self.ok("/api/studio/project/tm/record", {"id": pid, "approved_only": True})
        self.assertIn("added", rec)
        added_tm = self.ok("/api/studio/project/tm/add", {
            "id": pid, "src": "Hello there", "tr": "درود بر تو", "approved": False})
        tid = added_tm["id"]
        self.assertEqual(self.ok("/api/studio/project/tm/approve", {
            "id": pid, "tm_id": tid, "approved": True})["item"]["approved"], 1)
        exp_tm = self.ok("/api/studio/project/tm/export", {"id": pid})
        self.assertTrue(Path(exp_tm["path"]).is_file())
        self.assertIn("Hello there", Path(exp_tm["path"]).read_text(encoding="utf-8-sig"))
        before = self.ok("/api/studio/project/tm?id=%s" % pid)["stats"]["total"]
        imp_tm = self.ok("/api/studio/project/tm/import", {
            "id": pid, "csv_text": "src,tr,tgt\nNew source,ترجمه جدید,fa\n"})
        self.assertIn("imported", imp_tm)
        self.assertGreaterEqual(imp_tm["stats"]["total"], before)
        self.ok("/api/studio/project/tm/delete", {"id": pid, "tm_id": tid})

        # job controls: pause, resume, stop (with a slow fake job that honours the control object)
        APP = server.APP

        def slow(job):
            deadline = time.time() + 10
            while time.time() < deadline:
                job.control.check()  # honours pause + stop
                job.progress(done=1, total=2, msg="working")
                time.sleep(0.02)
            return {"never": True}

        slow_id = APP.jobs.start("test", slow, title="Slow test")["id"]
        for _ in range(100):
            snap = self.ok("/api/studio/job?id=" + slow_id)
            if snap["state"] == "running":
                break
            time.sleep(0.02)
        self.assertEqual(snap["state"], "running")
        paused = self.ok("/api/studio/jobs/pause", {"id": slow_id})
        self.assertEqual(paused["job"]["state"], "paused")
        resumed = self.ok("/api/studio/jobs/resume", {"id": slow_id})
        self.assertEqual(resumed["job"]["state"], "running")
        stopped = self.ok("/api/studio/jobs/stop", {"id": slow_id})
        self.assertEqual(stopped["job"]["state"], "stopping")
        final = self.wait_job(slow_id, timeout=5)
        self.assertEqual(final["state"], "stopped")
        self.assertEqual(self.call("/api/studio/jobs/pause", {"id": "job_missing"})[0], 400)
        self.assertEqual(self.call("/api/studio/jobs/stop", {})[0], 400)
        self.ok("/api/studio/jobs/clear", {})
        jobs = self.ok("/api/studio/jobs")
        self.assertNotIn(slow_id, [j["id"] for j in jobs["jobs"]])

        # backup / restore / duplicate / archive / update / delete
        bk = self.ok("/api/studio/project/backup", {"id": pid})
        bk_path = Path(bk["path"])
        self.assertTrue(bk_path.is_file())
        dup = self.ok("/api/studio/project/duplicate", {"id": pid, "new_name": "Demo Copy"})
        self.assertNotEqual(dup["id"], pid)
        self.assertEqual(dup["name"], "Demo Copy")
        restored = self.ok("/api/studio/project/restore", {"path": str(bk_path), "new_name": "Demo Restored"})
        self.assertEqual(restored["name"], "Demo Restored")
        self.assertGreaterEqual(restored["counts"]["done"], 8)
        upd = self.ok("/api/studio/project/update", {"id": other["id"], "name": "Renamed", "profile": "formal"})
        self.assertEqual(upd["name"], "Renamed")
        self.assertEqual(upd["profile"], "formal")
        self.assertEqual(self.call("/api/studio/project/update", {"id": other["id"], "profile": "nope"})[0], 400)
        self.assertEqual(self.call("/api/studio/project/update", {"id": other["id"], "name": "  "})[0], 400)
        ar = self.ok("/api/studio/project/archive", {"id": other["id"], "archived": True})
        self.assertTrue(ar["archived"])
        active_ids = [p["id"] for p in self.ok("/api/studio/projects")["projects"]]
        all_ids = [p["id"] for p in self.ok("/api/studio/projects?archived=1")["projects"]]
        self.assertNotIn(other["id"], active_ids)
        self.assertIn(other["id"], all_ids)
        self.ok("/api/studio/project/archive", {"id": other["id"], "archived": False})

        self.assertEqual(self.call("/api/studio/project/delete", {"id": dup["id"]})[0], 400)
        deleted = self.ok("/api/studio/project/delete", {"id": dup["id"], "confirm": True})
        self.assertEqual(deleted["deleted"], dup["id"])
        self.assertTrue(deleted["backup"] and Path(deleted["backup"]).is_file())
        self.assertEqual(self.call("/api/studio/project?id=" + dup["id"])[0], 400)
        self.assertEqual(self.call("/api/studio/project?id=../../nope")[0], 400)
        self.assertEqual(self.call("/api/studio/project/delete", {"id": restored["id"], "confirm": True})[0], 200)

        # folder detection / import with a Ren'Py-style tree
        game = self.root / "MyRenpyGame"
        (game / "game" / "tl" / "french").mkdir(parents=True)
        (game / "game" / "script.rpy").write_text("label start:\n    return\n", encoding="utf-8")
        (game / "game" / "tl" / "french" / "script.rpy").write_text(
            "translate french strings:\n    old \"Start\"\n    new \"Commencer\"\n", encoding="utf-8")
        det = self.ok("/api/studio/engines/detect?path=" + urllib.request.quote(str(game)))
        self.assertEqual(det["engine"], "renpy")
        scan = self.ok("/api/studio/engines/scan?path=" + urllib.request.quote(str(game)))
        self.assertGreaterEqual(scan["count"], 1)
        imported = self.ok("/api/studio/project/import-folder", {"folder": str(game), "name": "Imported Renpy",
                                                                 "profile": "natural"})
        self.assertTrue(imported["created"])
        self.assertEqual(imported["detection"]["engine"], "renpy")
        self.assertGreaterEqual(len(imported["imported"]), 1)
        self.assertEqual(imported["project"]["engine"], "renpy")
        self.assertEqual(self.call("/api/studio/engines/detect?path=" + urllib.request.quote(str(self.root / "missing")))[0], 400)

    # ------------------------------------------------------------ QA / glossary / manual / export / patch
    def test_04_qa_glossary_manual_export_patch(self):
        proj = self.make_project("QA Demo")
        pid = proj["id"]
        self.import_text(pid, "strings.txt", "Press <b>Enter</b> to continue.\nWelcome to Eldoria, traveler!\nQuit\n")
        lines = self.ok("/api/studio/project/lines?id=%s" % pid)
        rows = {r["src"]: r for r in lines["rows"]}
        tag_line = next(r for r in lines["rows"] if "<b>" in r["src"])
        welcome = next(r for r in lines["rows"] if "Eldoria" in r["src"])

        # bad translation: missing tag + Arabic letters + wrong spacing
        self.ok("/api/studio/project/line/save", {
            "id": pid, "line_id": tag_line["id"], "tr": "براي ادامه Enter را بزنيد", "status": "edited"})
        # good-enough translation with a Persian issue for auto-fix
        self.ok("/api/studio/project/line/save", {
            "id": pid, "line_id": welcome["id"], "tr": "به الدوريا خوش آمدي", "status": "edited"})

        qa = self.ok("/api/studio/project/qa/run", {"id": pid, "check_persian": True})
        self.assertGreater(qa["total"], 0)
        self.assertIn("summary", qa)
        codes = {f["code"] for f in qa["findings"]}
        self.assertTrue(codes, qa)
        view = self.ok("/api/studio/project/qa?id=%s" % pid)
        self.assertIsNotNone(view["latest"])
        self.assertGreaterEqual(len(view["findings"]), 1)
        fixes = self.ok("/api/studio/project/qa/fixes", {"id": pid, "apply_all": True})
        self.assertIn("applied", fixes)
        if fixes["count"]:
            self.assertIn("before", fixes["applied"][0])
            self.assertIn("after", fixes["applied"][0])

        # glossary: manual entry, CSV import, extraction, translation job, export, delete
        g = self.ok("/api/studio/project/glossary/save", {
            "id": pid, "term": "Eldoria", "tr": "الدوریا", "kind": "preferred", "note": "city"})
        self.assertTrue(any(i["term"] == "Eldoria" and i["tr"] == "الدوریا" for i in g["items"]))
        g = self.ok("/api/studio/project/glossary/save", {"id": pid, "term": "Silver Keep", "tr": "", "kind": "preferred"})
        gid_silver = g["glossary_id"]
        imported = self.ok("/api/studio/project/glossary/import", {
            "id": pid, "csv_text": "term,tr,kind\nHomi,هومی,preferred\n"})
        self.assertEqual(imported["imported"]["added"], 1)
        gtext = self.ok("/api/studio/project/glossary?id=%s" % pid)
        self.assertTrue(any(i["term"] == "Homi" for i in gtext["items"]))
        ext = self.ok("/api/studio/project/glossary/extract", {"id": pid, "max_terms": 50})
        self.assertIn("found", ext)
        # glossary translation job through mock fills the untranslated term
        started = self.ok("/api/studio/project/glossary/translate", {"id": pid, "provider": "mock"})
        job = self.wait_job(started["job"]["id"])
        self.assertEqual(job["state"], "done", job)
        items = self.ok("/api/studio/project/glossary?id=%s" % pid)["items"]
        silver = next(i for i in items if i["id"] == gid_silver)
        self.assertTrue(silver["tr"])
        self.assertEqual(silver["user"], 0)
        gexp = self.ok("/api/studio/project/glossary/export", {"id": pid})
        self.assertTrue(Path(gexp["path"]).is_file())
        self.assertIn("Eldoria", Path(gexp["path"]).read_text(encoding="utf-8-sig"))
        gone = self.ok("/api/studio/project/glossary/delete", {"id": pid, "gid": gid_silver})
        self.assertFalse(any(i["id"] == gid_silver for i in gone["items"]))
        self.assertEqual(self.call("/api/studio/project/glossary/save", {
            "id": pid, "term": "X", "tr": "y", "kind": "bad-kind"})[0], 400)  # invalid kind is rejected

        # manual packets + merge (merge an answer for every pending line)
        proj2 = self.make_project("Manual Demo")
        p2 = proj2["id"]
        self.import_text(p2, "manual.txt", "First line\nSecond line\n")
        pk = self.ok("/api/studio/project/manual/packets", {"id": p2, "max_lines": 10, "max_chars": 5000})
        self.assertGreaterEqual(pk["total"], 1)
        self.assertGreaterEqual(len(pk["packets"]), 1)
        p2lines = self.ok("/api/studio/project/lines?id=%s" % p2)["rows"]
        answer = "\n".join("%d| ترجمه %d" % (r["id"], r["id"]) for r in p2lines)
        merged = self.ok("/api/studio/project/manual/merge", {"id": p2, "text": answer})
        self.assertEqual(merged["ok"], len(p2lines))
        self.assertEqual(merged["counts"]["pending"], 0)

        # export kinds
        exp = self.ok("/api/studio/project/export", {"id": pid, "kind": "all"})
        self.assertGreaterEqual(len(exp["saved"]), 5)
        for p in exp["saved"]:
            self.assertTrue(Path(p).is_file(), p)
        self.assertTrue(Path(exp["dir"]).is_dir())
        names = [Path(p).name for p in exp["saved"]]
        self.assertIn("texts.csv", names)
        self.assertIn("glossary.csv", names)
        self.assertIn("qa.json", names)
        self.assertIn("tm.csv", names)
        self.assertTrue(any(n.endswith("strings.txt") for n in names))
        first_file = self.ok("/api/studio/project?id=%s" % pid)["files"][0]["id"]
        single = self.ok("/api/studio/project/export", {
            "id": pid, "kind": "file", "file_id": first_file})
        self.assertEqual(len(single["saved"]), 1)
        self.assertIn("ادامه", Path(single["saved"][0]).read_text(encoding="utf-8"))
        self.assertEqual(self.call("/api/studio/project/export", {"id": pid, "kind": "file"})[0], 400)
        self.assertEqual(self.call("/api/studio/project/export", {"id": pid, "kind": "bogus"})[0], 400)

        # patch build / inspect / apply / rollback
        built = self.ok("/api/studio/project/patch/build", {"id": pid, "note": "milestone"})
        patch_path = Path(built["path"])
        self.assertTrue(patch_path.is_file())
        self.assertTrue(patch_path.name.endswith(".htpatch.zip"))
        self.assertIn("files", built["info"])
        insp = self.ok("/api/studio/patch/inspect", {"path": str(patch_path)})
        self.assertEqual(insp["manifest"]["format"], "homitranslate-patch")
        self.assertTrue(insp["ok"])
        insp_up = self.ok("/api/studio/patch/inspect", {
            "name": "patch.zip", "content_b64": b64(patch_path.read_bytes())})
        self.assertIsNotNone(insp_up["uploaded"])
        self.assertTrue(Path(insp_up["uploaded"]).is_file())

        dest = self.root / "game_install"
        dest.mkdir()
        applied = self.ok("/api/studio/patch/apply", {"path": str(patch_path), "dest": str(dest)})
        self.assertGreaterEqual(len(applied["applied"]), 1)
        self.assertIn("ادامه", (dest / "strings.txt").read_text(encoding="utf-8"))
        # applying twice without overwrite permission fails
        self.assertEqual(self.call("/api/studio/patch/apply", {
            "path": str(patch_path), "dest": str(dest), "allow_overwrite": False})[0], 400)
        self.ok("/api/studio/patch/apply", {
            "path": str(patch_path), "dest": str(dest), "allow_overwrite": True})
        rb = self.ok("/api/studio/patch/rollback", {"dest": str(dest), "backups": applied["backups"]})
        self.assertGreaterEqual(rb["restored"], 1)
        self.assertFalse((dest / "strings.txt").exists())  # newly created files are removed on rollback
        self.assertEqual(self.call("/api/studio/patch/rollback", {"dest": str(dest), "backups": "x"})[0], 400)
        self.assertEqual(self.call("/api/studio/patch/apply", {
            "path": str(patch_path), "dest": str(dest), "allow_overwrite": "yes"})[0], 200)

        # temporary upload failure modes
        self.assertEqual(self.call("/api/studio/patch/inspect", {"content_b64": b64(b"not a zip")})[0], 400)
        self.assertEqual(self.call("/api/studio/patch/inspect", {"content_b64": ""})[0], 400)
        with self.assertRaises(ValueError):
            server.APP.save_upload("test", "big.bin", b64(b"x" * 100), max_bytes=10)
        with self.assertRaises(ValueError):
            server.APP.save_upload("test", "bad.bin", "!!!")
        self.assertEqual(self.call("/api/studio/patch/inspect", {"path": str(self.root / "nope.zip")})[0], 400)

    # ------------------------------------------------------------ Android / Persian / fonts / OCR
    def test_05_android_persian_fonts_ocr(self):
        apk = self.root / "sample_game.apk"
        make_apk(apk)

        scan = self.ok("/api/studio/android/inspect", {"name": "game.apk", "content_b64": b64(apk.read_bytes())})
        self.assertEqual(scan["primary_engine"], "unity")
        self.assertIn("default", scan["locales"])
        self.assertIn("fa", scan["locales"])
        self.assertTrue(scan["uploaded"])
        scan2 = self.ok("/api/studio/android/inspect?path=" + urllib.request.quote(str(apk)))
        self.assertFalse(scan2["uploaded"])
        self.assertEqual(self.call("/api/studio/android/inspect", {"name": "game.txt", "content_b64": b64(b"x")})[0], 400)

        started = self.ok("/api/studio/project/import-apk", {
            "name": "Apk Demo", "game_name": "Apk Demo", "content_b64": b64(apk.read_bytes()),
            "name_upload": "x", "locales": ["default"], "profile": "natural"})
        self.assertEqual(started["project"]["platform"], "android")
        self.assertEqual(started["project"]["engine"], "android")
        self.assertEqual(len(started["imported"]), 1)
        self.assertEqual(started["imported"][0]["path"], "res/values/strings.xml")
        self.assertIn("extracted_dir", started)
        apid = started["project"]["id"]
        alines = self.ok("/api/studio/project/lines?id=%s" % apid)
        self.assertGreaterEqual(alines["total"], 3)
        job = self.wait_job(self.ok("/api/studio/project/translate", {
            "id": apid, "provider": "mock"})["job"]["id"])
        self.assertEqual(job["state"], "done", job)
        aexp = self.ok("/api/studio/project/export", {"id": apid, "kind": "files"})
        self.assertEqual(len(aexp["saved"]), 1)
        rendered = Path(aexp["saved"][0]).read_text(encoding="utf-8")
        self.assertIn("<resources", rendered)
        self.assertIn("«My Game»", rendered)
        self.assertIn("«Quit»", rendered)

        # an APK with only compiled (non-text) resources is refused cleanly and leaves no project behind
        binary_apk = self.root / "binary_only.apk"
        make_apk(binary_apk, strings=b"\x03\x00\x08\x00binary", extra={"res/values/strings.xml": b"\x03\x00\x08\x00bin",
                                                                      "res/values-fa/strings.xml": b"\x03\x00\x08\x00bin"})
        before = [p["id"] for p in self.ok("/api/studio/projects?archived=1")["projects"]]
        st, err = self.call("/api/studio/project/import-apk", {
            "name": "Binary Game", "content_b64": b64(binary_apk.read_bytes())})
        self.assertEqual(st, 400)
        self.assertIn("apktool", err["error"])
        after = [p["id"] for p in self.ok("/api/studio/projects?archived=1")["projects"]]
        self.assertEqual(before, after)
        self.assertEqual(self.call("/api/studio/project/import-apk", {
            "apk_path": str(self.root / "missing.apk")})[0], 400)

        # Persian RTL checks and auto-fix
        rep = self.ok("/api/studio/persian/check", {"text": "سلام دنياي قشنگ", "target": "fa"})
        self.assertTrue(rep["persian"])
        self.assertTrue(rep["rtl"])
        self.assertGreaterEqual(rep["persian_ratio"], 0.5)
        self.assertTrue(rep["issues"] or rep["counts"])
        many = self.ok("/api/studio/persian/check", {"text": "سلام\nHello world\n", "lines": True})
        self.assertEqual(len(many["lines"]), 2)
        self.assertFalse(many["lines"][1]["persian"])
        fixed = self.ok("/api/studio/persian/fix", {"text": "سلام ي ك 123"})
        self.assertTrue(fixed["applied"])
        self.assertIn("\u06cc", fixed["text"])
        self.assertIn("\u06a9", fixed["text"])
        self.assertEqual(self.call("/api/studio/persian/check", {"text": 123})[0], 400)

        # Fonts: invalid upload is a clean 400, scan of an empty folder works
        bad_font = self.ok if False else None
        st, err = self.call("/api/studio/fonts/check", {"name": "bad.ttf", "content_b64": b64(b"not a font")})
        self.assertEqual(st, 400)
        self.assertIn("font", err["error"].lower())
        self.assertEqual(self.call("/api/studio/fonts/check", {
            "name": "font.woff", "content_b64": b64(b"wOFF")})[0], 400)
        fdir = self.root / "fonts_dir"
        fdir.mkdir()
        fscan = self.ok("/api/studio/fonts/scan?path=" + urllib.request.quote(str(fdir)))
        self.assertEqual(fscan["fonts"], [])
        self.assertEqual(self.call("/api/studio/fonts/scan?path=" + urllib.request.quote(str(self.root / "missing")))[0], 400)

        # OCR degrades with a clear message when Tesseract is not installed
        status = self.ok("/api/studio/ocr/status")
        img = self.root / "shot.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 32)
        if not status["available"]:
            self.assertEqual(self.call("/api/studio/ocr/recognize", {"path": str(img)})[0], 400)
            self.assertEqual(self.call("/api/studio/ocr/recognize", {
                "name": "shot.png", "content_b64": b64(img.read_bytes())})[0], 400)
        self.assertEqual(self.call("/api/studio/ocr/recognize", {
            "name": "shot.exe", "content_b64": b64(b"x")})[0], 400)
        self.assertEqual(self.call("/api/studio/ocr/recognize", {"path": str(self.root / "missing.png")})[0], 400)

    # ------------------------------------------------------------ legacy single-file API
    def test_06_legacy_open_translate_export(self):
        st, info = self.call("/api/open", {"path": str(SAMPLES / "sample.txt"), "target": "fa"})
        self.assertEqual(st, 200, info)
        self.assertEqual(info["lines"], 4)
        st, _ = self.call("/api/translate", {})
        self.assertEqual(st, 200)
        for _ in range(100):
            _, job = self.call("/api/job")
            if job["state"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual(job["state"], "done", job)
        st, res = self.call("/api/export", {"kind": "file", "out": str(self.root / "legacy_out")})
        self.assertEqual(st, 200, res)
        self.assertTrue(Path(res["path"]).is_file())
        self.assertNotEqual(Path(res["path"]).resolve(), (SAMPLES / "sample.txt").resolve())
        self.assertEqual(self.call("/api/line/save", {"id": 0, "tr": "x"})[0], 200)
        st, glow = self.call("/api/glossary")
        self.assertEqual(st, 200)
        self.assertIn("items", glow)


if __name__ == "__main__":
    unittest.main()
