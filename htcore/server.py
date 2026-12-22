"""Local HomiTranslate Studio server.

Binds to 127.0.0.1 only and serves a single-page application plus a JSON API.

Security model (see docs/SECURITY_MODEL.md):
  * Host header must be 127.0.0.1/localhost and any Origin header must be local too.
  * POST requests must carry ``X-HT: 1`` (a header a cross-site HTML form cannot send).
  * Studio endpoints (/api/studio/*) additionally require the random per-process token
    embedded in the served page (``X-HT-Token``), on GET and POST alike.
  * Uploads are size limited and saved under the workspace; nothing is auto-executed.
  * The legacy single-file API keeps working for the CLI/tests and old bookmarks.
"""
import base64
import copy
import json
import re
import secrets
import shutil
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import (advisor, analyze, android, config, engine, engines, export, fonts, glossary, manual, ocr,
               patch, persian, profiles, providers, tools, __version__)
from .backends import BackendError, make_backend
from .jobs import JobManager
from .lang import LANGS
from .pathsafe import UnsafePath, atomic_write_bytes
from .projects import GLOSSARY_KINDS, STATUSES, ProjectStore, formats_protect
from .store import Cache, open_project
from . import formats
from .tm import TranslationMemory

UI_DIR = config.BUNDLE_DIR / "htcore" / "ui"
UI_PATH = UI_DIR / "index.html"
ASSETS = {
    "app.css": "text/css; charset=utf-8",
    "core.js": "application/javascript; charset=utf-8",
    "pages-home.js": "application/javascript; charset=utf-8",
    "pages-editor.js": "application/javascript; charset=utf-8",
    "pages-qa.js": "application/javascript; charset=utf-8",
    "pages-tools.js": "application/javascript; charset=utf-8",
    "pages-system.js": "application/javascript; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "favicon.svg": "image/svg+xml",
}
WORKDIR = Path(".homitranslate")
READ_ONLY = {"/api/state", "/api/job", "/api/glossary", "/api/lines", "/api/recommend"}
STUDIO_PREFIX = "/api/studio/"

MAX_BODY = 8 * 1024 * 1024
MAX_UPLOAD_BYTES = 96 * 1024 * 1024
MAX_UPLOAD_JSON = 140 * 1024 * 1024

STUDIO_GET = {
    "bootstrap", "tools", "jobs", "job", "engines/detect", "engines/scan", "projects", "project",
    "project/lines", "project/line", "project/qa", "project/glossary", "project/tm", "project/suggest",
    "ocr/status", "fonts/scan", "android/inspect", "providers/models",
}
STUDIO_POST = {
    "config/save", "providers/test",
    "projects/create", "project/update", "project/delete", "project/archive", "project/backup",
    "project/duplicate", "project/restore", "project/import-folder", "project/import-files",
    "project/import-apk", "project/file/add", "project/file/remove", "project/file/archive",
    "project/line/save", "project/lines/status", "project/lines/reset", "project/line/retranslate",
    "project/qa/run", "project/qa/fixes", "project/glossary/save", "project/glossary/delete",
    "project/glossary/import", "project/glossary/extract", "project/glossary/export",
    "project/glossary/translate", "project/tm/record", "project/tm/add", "project/tm/approve",
    "project/tm/delete", "project/tm/import", "project/tm/export", "project/translate",
    "project/manual/packets", "project/manual/merge", "project/export", "project/patch/build",
    "patch/inspect", "patch/apply", "patch/rollback", "persian/check", "persian/fix", "fonts/check",
    "ocr/recognize", "android/inspect", "jobs/pause", "jobs/resume", "jobs/stop", "jobs/clear",
}
# Routes that may carry a base64 upload and therefore get a larger request body limit.
UPLOAD_ROUTES = {
    "project/import-apk", "project/import-files", "project/file/add", "project/restore",
    "project/tm/import", "patch/inspect", "fonts/check", "ocr/recognize", "android/inspect",
}

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ \-\u0600-\u06FF]+")


def safe_filename(name, default="upload.bin"):
    base = Path(str(name or "").replace("\\", "/")).name
    base = _SAFE_NAME.sub("_", base).strip(" .")
    return base[:100] or default


def clean_rel(rel, default="file.bin"):
    """Validate a user supplied target-relative path (no absolute paths, no traversal)."""
    norm = str(rel or default).replace("\\", "/").strip()
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        raise ValueError("path must be relative: %s" % rel)
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." or ":" in p for p in parts):
        raise ValueError("unsafe relative path: %s" % rel)
    return "/".join(parts)


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _user_path(value, kind="file"):
    """Resolve a folder/file path typed or pasted by the local user."""
    text = str(value or "").strip().strip('"')
    if not text or "\x00" in text:
        raise ValueError("a path is required")
    p = Path(text).expanduser()
    if kind == "dir" and not p.is_dir():
        raise ValueError("folder not found: %s" % p)
    if kind == "file" and not p.is_file():
        raise ValueError("file not found: %s" % p)
    return p.resolve()


class App:
    def __init__(self):
        self.cfg = config.load()
        self.config_path = config.CONFIG_PATH
        # ---- legacy single-file state
        self.proj = None
        self.doc = None
        self.info = None
        self.lock = threading.RLock()
        self.job = {"kind": None, "state": "idle", "done": 0, "total": 0, "flagged": 0, "msg": "", "error": ""}
        self.stop = threading.Event()
        self.thread = None
        # ---- Studio state
        self.token = secrets.token_urlsafe(24)
        self.jobs = JobManager(max_running=1)
        self._store = None
        self._store_root = None

    # ================================================================ shared helpers
    def workspace(self):
        if WORKDIR != Path(".homitranslate"):
            return Path(WORKDIR)
        return config.workspace(self.cfg)

    def projects_root(self):
        return self.workspace() / "projects"

    def store(self):
        root = self.projects_root()
        if self._store is None or self._store_root != root:
            self._store = ProjectStore(root)
            self._store_root = root
        return self._store

    def save_upload(self, sub, name, content_b64, max_bytes=MAX_UPLOAD_BYTES):
        try:
            data = base64.b64decode(content_b64 or "", validate=True)
        except Exception:
            raise ValueError("upload is not valid base64")
        if not data:
            raise ValueError("uploaded file is empty")
        if len(data) > max_bytes:
            raise ValueError("upload is too large (%d MB; limit %d MB)" % (len(data) // 1048576, max_bytes // 1048576))
        folder = self.workspace() / "uploads" / sub
        folder.mkdir(parents=True, exist_ok=True)
        base = Path(safe_filename(name))
        dest = folder / base.name
        n = 2
        while dest.exists():
            dest = folder / ("%s-%d%s" % (base.stem, n, base.suffix))
            n += 1
        atomic_write_bytes(dest, data)
        return dest

    def cache(self):
        name = "mock-cache.db" if self.cfg["backend"] == "mock" else "cache.db"
        if not hasattr(self, "_cache") or self._cache_name != name:
            self._cache, self._cache_name = Cache(WORKDIR / name), name
        return self._cache

    def studio_cache(self):
        provider = providers.canonical(self.cfg.get("backend", "ollama"))
        name = "mock-cache.db" if provider == "mock" else "cache.db"
        if not hasattr(self, "_scache") or self._scache_name != name:
            self._scache, self._scache_name = Cache(self.workspace() / name), name
        return self._scache

    def translator(self):
        return make_backend(self.cfg)

    def need_project(self):
        if not self.proj:
            raise ValueError("no file opened")
        return self.proj

    # ================================================================ legacy job + actions
    def start_job(self, kind, fn):
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise ValueError("a job is already running")
            self.stop.clear()
            self.job = {"kind": kind, "state": "running", "done": 0, "total": 0, "flagged": 0, "msg": "", "error": ""}

            def run():
                try:
                    fn()
                    self.job["state"] = "done"
                except engine.Stopped:
                    self.job["state"] = "stopped"
                except Exception as e:  # shown in the UI; progress stays saved
                    self.job["state"] = "error"
                    self.job["error"] = str(e)

            self.thread = threading.Thread(target=run, daemon=True)
            self.thread.start()

    def progress(self, **k):
        for key in ("done", "total", "flagged", "msg"):
            if key in k:
                self.job[key] = k[key]

    def open(self, body):
        target = body.get("target") or self.cfg["target"]
        opt = {k: body[k] for k in ("src", "dst", "delimiter") if body.get(k)}
        if body.get("content_b64"):
            name = Path(body.get("name") or "upload.txt").name
            up = WORKDIR / "uploads"
            up.mkdir(parents=True, exist_ok=True)
            path = up / name
            path.write_bytes(base64.b64decode(body["content_b64"]))
        else:
            path = Path(body["path"].strip().strip('"'))
            if not path.is_file():
                raise ValueError("file not found: %s" % path)
        proj, doc = open_project(path, target, body.get("fmt") or None, str(WORKDIR), **opt)
        self.proj, self.doc = proj, doc
        self.cfg["target"] = target
        self.info = analyze.analyze(path, doc)
        self.info["target"] = target
        self.info["font_warn"] = analyze.needs_font_warning(target)
        self.info["counts"] = proj.counts()
        self.info["glossary_size"] = len(proj.gl_all())
        return self.info

    def state(self):
        out = {"version": __version__, "cfg": config.public(self.cfg), "langs": {k: v for k, v in LANGS.items()},
               "job": self.job, "info": self.info}
        if self.proj:
            out["counts"] = self.proj.counts()
        return out

    def translate(self, body):
        p = self.need_project()
        target = p.meta("target")
        tr = self.translator()
        cache = self.cache()
        cfg = self.cfg

        def fn():
            if body.get("flagged_again"):
                p.reset_flagged()
            if any(not g["tr"] and not g["user"] for g in p.gl_all()) and not body.get("skip_glossary"):
                self.job["msg"] = "glossary"
                engine.translate_glossary(p, tr, target, self.progress, self.stop)
            eng = engine.Engine(p, tr, cache, target, batch=cfg["batch"], ctx=cfg["context"],
                                progress=self.progress, stop=self.stop)
            eng.run()

        self.start_job("translate", fn)

    def glossary_translate(self):
        p = self.need_project()
        tr = self.translator()
        target = p.meta("target")
        self.start_job("glossary", lambda: engine.translate_glossary(p, tr, target, self.progress, self.stop))

    def speedtest(self):
        p = self.need_project()
        sample = [r["src"] for r in p.pending()]
        sample = [s for s in sample if s.strip()][:5]
        return advisor.speed_test(self.translator(), p.meta("target"), sample, len(p.pending()))

    def pull(self, body):
        if body.get("confirm") is not True:
            raise ValueError("download needs explicit confirmation")
        model = body["model"]
        self.start_job("pull", lambda: advisor.pull_model(model, lambda status="", done=0, total=0: self.progress(
            done=done, total=total, msg=status)))

    def export(self, body):
        p = self.need_project()
        kind = body.get("kind", "file")
        out = body.get("out") or "out"
        if kind == "file":
            dest = export.export_file(p, self.doc, out, bool(body.get("shape", self.cfg["shape"])))
        elif kind == "texts":
            dest = export.export_texts_csv(p, out)
        elif kind == "glossary":
            dest = export.export_glossary(p, out)
        elif kind == "prompt":
            dest = export.export_prompt(p, p.meta("target"), out)
        else:
            raise ValueError("unknown export kind")
        return {"path": str(Path(dest).resolve())}

    # ================================================================ studio helpers
    def _cfg_with(self, body=None):
        """Copy of the saved config with optional unsaved provider overrides (for tests/dry runs)."""
        cfg = copy.deepcopy(self.cfg)
        body = body or {}
        overrides = body.get("overrides")
        if isinstance(overrides, dict):
            config._merge(cfg, config._strip_empty_keys(copy.deepcopy(overrides)))
        provider = body.get("provider")
        if provider:
            provider = providers.canonical(provider)
            providers.get_provider(provider)
            cfg["backend"] = provider
        model = body.get("model")
        if model and provider in ("ollama", "llamacpp", "openai"):
            key = provider
            cfg.setdefault(key, {})["model"] = model
        return cfg

    def _open(self, pid):
        pid = str(pid or "").strip()
        if not pid:
            raise ValueError("project id is required")
        return self.store().open(pid)

    def _project_summary(self, info):
        counts = info.get("counts") or {}
        files = info.get("files") or []
        return {
            "id": info.get("id"), "name": info.get("name", info.get("id")),
            "game_name": info.get("game_name", ""), "platform": info.get("platform", ""),
            "engine": info.get("engine", "unknown"), "source_lang": info.get("source_lang", "auto"),
            "target_lang": info.get("target_lang", "fa"), "profile": info.get("profile", "natural"),
            "archived": bool(info.get("archived")), "created_at": info.get("created_at"),
            "updated_at": info.get("updated_at"), "counts": counts, "progress": info.get("progress"),
            "file_count": len(files), "glossary_count": info.get("glossary_count", 0),
            "qa_latest": ({"created_at": info["qa_latest"].get("created_at"), "total": info["qa_latest"].get("total"),
                           "summary": info["qa_latest"].get("summary")} if info.get("qa_latest") else None),
            "error": info.get("error"),
        }

    def list_projects(self, include_archived=False):
        out = []
        for info in self.store().list(include_archived=True):
            if info.get("archived") and not include_archived:
                continue
            out.append(self._project_summary(info))
        return out

    def project_detail(self, pid):
        p = self._open(pid)
        try:
            info = p.info()
            for f in info.get("files", []):
                f["stats"] = p.file_stats(f["id"])
            info["progress"] = p.progress()
            info["activities"] = p.activities(limit=40)
            info["exports"] = p.all("SELECT created_at, kind, path, manifest FROM exports ORDER BY id DESC LIMIT 25")
            for e in info["exports"]:
                try:
                    m = json.loads(e.get("manifest") or "{}")
                except ValueError:
                    m = {}
                if e["kind"] == "patch":
                    e["info"] = {k: m.get(k) for k in ("sha256", "complete", "files") if k in m}
                elif e["kind"] == "backup":
                    e["info"] = {}
                else:
                    e["info"] = m if isinstance(m, dict) else {}
                e.pop("manifest", None)
            tm_path = self.store().folder(pid) / "tm.db"
            if tm_path.is_file():
                tm = TranslationMemory(tm_path)
                try:
                    info["tm_stats"] = tm.stats()
                finally:
                    tm.close()
            else:
                info["tm_stats"] = {"total": 0, "approved": 0, "languages": {}}
            return info
        finally:
            p.close()

    def _translate_job(self, pid, body, kind="translate"):
        cfg = self._cfg_with(body)
        provider = providers.canonical(cfg.get("backend", "ollama"))
        if provider == "manual":
            raise ValueError("The manual provider does not call a model. Use manual packets instead.")
        p = self._open(pid)
        try:
            target = p.meta("target_lang", cfg["target"])
            profile_id = body.get("profile") or p.meta("profile", cfg.get("profile", "natural"))
            name = p.meta("name", pid)
        finally:
            p.close()
        prof = profiles.resolve(profile_id)
        model = providers.model_for(cfg, provider)
        store, cache = self.store(), self.studio_cache()

        def fn(job):
            p = store.open(pid)
            tm = None
            try:
                tr = make_backend(cfg)
                if kind == "glossary":
                    job.note("provider=%s model=%s profile=%s" % (provider, model, prof["id"]))
                    engine.translate_glossary(p, tr, target, job.progress, job.control, pause=job.control.paused)
                    p.activity("glossary", "Glossary translated via %s (%s)" % (provider, model))
                    return {"project": pid, "glossary": p.glossary()}
                if body.get("flagged_again"):
                    p.reset_flagged()
                if not body.get("skip_glossary") and any(not g["tr"] and not g["user"] for g in p.glossary()):
                    job.progress(msg="glossary")
                    engine.translate_glossary(p, tr, target, job.progress, job.control, pause=job.control.paused)
                scope = engine.cache_scope(provider, model, prof["id"], p.gl_dict())
                job.note("provider=%s model=%s profile=%s" % (provider, model, prof["id"]))
                eng = engine.Engine(p, tr, cache, target, batch=_int(body.get("batch"), cfg.get("batch", 30)) or 30,
                                    ctx=_int(cfg.get("context"), 3), retries=2, progress=job.progress,
                                    stop=job.control, pause=job.control.paused, scope=scope, profile=prof,
                                    provider=provider, model=model)
                stats = eng.run()
                added = 0
                if body.get("tm"):
                    tm = store.tm(pid)
                    added = p.record_tm(tm, approved_only=bool(body.get("tm_approved")))
                counts = p.counts()
                p.activity("translate", "Translated via %s (%s) [%s]: %s" %
                           (provider, model, prof["id"], json.dumps(stats)))
                return {"project": pid, "stats": stats, "counts": counts, "tm_added": added,
                        "provider": provider, "model": model, "profile": prof["id"]}
            finally:
                if tm is not None:
                    tm.close()
                p.close()

        title = ("Glossary · " if kind == "glossary" else "Translate · ") + str(name)
        snap = self.jobs.start(kind, fn, title=title)
        return {"job": snap}

    def _line_view(self, p, line_id):
        row = p.get(line_id)
        if not row:
            raise ValueError("line not found: %s" % line_id)
        row["issues"] = p.all("SELECT code, severity, message, fixable FROM qa_findings WHERE line_id=? ORDER BY id",
                              (int(line_id),))
        _, codes = formats_protect(row["src"])
        row["placeholders"] = codes
        f = p.file(row["file_id"])
        row["file_path"] = f["rel_path"] if f else ""
        return row

    # ================================================================ studio API
    def studio(self, method, path, q, body):
        A = self
        cfg = self.cfg

        # ---------------------------------------------------------------- bootstrap / settings
        if path == "bootstrap":
            return {
                "version": __version__, "config": config.public(cfg), "langs": LANGS,
                "profiles": profiles.list_profiles(), "providers": providers.list_providers(cfg),
                "tools": tools.detect(versions=False), "ocr": {"available": ocr.available()},
                "statuses": list(STATUSES), "glossary_kinds": list(GLOSSARY_KINDS),
                "workspace": str(self.workspace().resolve()),
                "projects": self.list_projects(include_archived=True),
                "jobs": self.jobs.list(limit=25), "active": self.jobs.active(),
            }
        if path == "tools":
            versions = str(q.get("versions", "0")) in ("1", "true", "yes")
            return {"tools": tools.detect(versions=versions)}
        if path == "config/save":
            config.update(cfg, body, path=self.config_path)
            return {"config": config.public(cfg), "providers": providers.list_providers(cfg)}

        # ---------------------------------------------------------------- providers
        if path == "providers/test":
            c = self._cfg_with(body)
            return providers.test_provider(c, body.get("provider") or c.get("backend"))
        if path == "providers/models":
            provider = providers.canonical(q.get("provider") or cfg.get("backend"))
            return {"provider": provider, "models": providers.list_models(cfg, provider, timeout=6)}

        # ---------------------------------------------------------------- jobs
        if path == "jobs":
            return {"jobs": self.jobs.list(limit=60), "active": self.jobs.active()}
        if path == "job":
            snap = self.jobs.get(q.get("id", ""))
            if not snap:
                raise ValueError("job not found")
            return snap
        if path in ("jobs/pause", "jobs/resume", "jobs/stop"):
            jid = str(body.get("id") or body.get("job_id") or "").strip()
            if not jid:
                raise ValueError("job id is required")
            action = path.split("/", 1)[1]
            snap = getattr(self.jobs, action)(jid)
            return {"job": snap, "active": self.jobs.active()}
        if path == "jobs/clear":
            self.jobs.clear_finished()
            return {"jobs": self.jobs.list(limit=60), "active": self.jobs.active()}

        # ---------------------------------------------------------------- engine detection
        if path == "engines/detect":
            folder = _user_path(q.get("path"), "dir")
            return engines.detect_folder(folder)
        if path == "engines/scan":
            folder = _user_path(q.get("path"), "dir")
            return engines.scan_folder(folder)

        # ---------------------------------------------------------------- projects (list / create / lifecycle)
        if path == "projects":
            return {"projects": self.list_projects(str(q.get("archived", "0")) in ("1", "true", "yes"))}
        if path == "project":
            return self.project_detail(q.get("id"))
        if path == "projects/create":
            name = (body.get("name") or "").strip()
            if not name:
                raise ValueError("project name is required")
            profile_id = body.get("profile") or cfg.get("profile", "natural")
            providers_profile = {x["id"] for x in profiles.list_profiles()}
            if profile_id not in providers_profile:
                raise ValueError("unknown profile: %s" % profile_id)
            proj = self.store().create(
                name, game_name=body.get("game_name") or name, platform=body.get("platform") or "windows",
                engine=body.get("engine") or "unknown", source_lang=body.get("source_lang") or "auto",
                target_lang=body.get("target_lang") or cfg.get("target", "fa"), profile=profile_id,
                notes=body.get("notes") or "")
            pid = proj.folder.name
            proj.close()
            return self.project_detail(pid)
        if path == "project/update":
            p = self._open(body.get("id"))
            try:
                if "profile" in body and body["profile"] not in {x["id"] for x in profiles.list_profiles()}:
                    raise ValueError("unknown profile: %s" % body["profile"])
                for key in ("name", "game_name", "platform", "engine", "source_lang", "target_lang", "profile", "notes"):
                    if key in body and body[key] is not None:
                        val = body[key]
                        if key == "name" and not str(val).strip():
                            raise ValueError("project name cannot be empty")
                        p.set_meta(key, val)
                p.touch()
                p.activity("updated", "Project settings updated")
            finally:
                p.close()
            return self.project_detail(body.get("id"))
        if path == "project/archive":
            pid = body.get("id")
            archived = bool(body.get("archived", True))
            self.store().archive(pid, archived)
            if archived:
                # release the cached open handle if the UI was viewing it
                self.jobs.clear_finished()
            return self.project_detail(pid)
        if path == "project/backup":
            pid = body.get("id")
            dest = self.store().backup(pid)
            return {"path": str(Path(dest).resolve()), "project": self.project_detail(pid)}
        if path == "project/duplicate":
            src = self.store().open(body.get("id"))
            src.close()
            new = self.store().duplicate(body.get("id"), body.get("new_name") or None)
            pid = new.folder.name
            new.close()
            return self.project_detail(pid)
        if path == "project/restore":
            if body.get("content_b64"):
                path = self.save_upload("restore", body.get("name") or "backup.zip", body["content_b64"])
            else:
                path = _user_path(body.get("path"), "file")
            new = self.store().restore(path, body.get("new_name") or None)
            pid = new.folder.name
            new.close()
            return self.project_detail(pid)
        if path == "project/delete":
            if body.get("confirm") is not True:
                raise ValueError("deleting a project needs explicit confirmation")
            pid = body.get("id")
            removed = self.store().delete(pid)
            return {"deleted": pid, "backup": removed}

        # ---------------------------------------------------------------- project import
        if path == "project/import-folder":
            return self._import_folder(body)
        if path == "project/import-files":
            return self._import_files(body)
        if path == "project/import-apk":
            return self._import_apk(body)
        if path == "project/file/add":
            p = self._open(body.get("id"))
            try:
                if body.get("content_b64"):
                    name = safe_filename(body.get("name") or "upload.txt", "upload.txt")
                    src = self.save_upload("project-" + p.folder.name, name, body["content_b64"])
                    rel = clean_rel(body.get("rel_path") or name, name)
                else:
                    src = _user_path(body.get("path"), "file")
                    rel = clean_rel(body.get("rel_path") or src.name, src.name)
                fmt = body.get("format") or formats.detect_format(rel)
                fid = p.add_file(src, rel, fmt)
                pid = p.folder.name
            finally:
                p.close()
            return {"file_id": fid, "project": self.project_detail(pid)}
        if path == "project/file/remove":
            p = self._open(body.get("id"))
            try:
                p.remove_file(body["file_id"])
                p.activity("file", "Removed file %s from the project" % body["file_id"])
                pid = p.folder.name
            finally:
                p.close()
            return self.project_detail(pid)
        if path == "project/file/archive":
            p = self._open(body.get("id"))
            try:
                p.archive_file(body["file_id"], bool(body.get("archived", True)))
                pid = p.folder.name
            finally:
                p.close()
            return self.project_detail(pid)

        # ---------------------------------------------------------------- lines
        if path == "project/lines":
            p = self._open(q.get("id"))
            try:
                file_id = _int(q.get("file_id")) if q.get("file_id") else None
                offset = max(0, _int(q.get("offset"), 0))
                limit = max(1, min(_int(q.get("limit"), 100) or 100, 500))
                total, rows = p.rows(q.get("filter", "all"), q.get("q", ""), file_id, offset, limit)
                return {"total": total, "offset": offset, "limit": limit, "rows": rows, "counts": p.counts()}
            finally:
                p.close()
        if path == "project/line":
            p = self._open(q.get("id"))
            try:
                row = self._line_view(p, _int(q.get("line_id")))
                return {"row": row, "counts": p.counts()}
            finally:
                p.close()
        if path == "project/line/save":
            p = self._open(body.get("id"))
            try:
                line_id = _int(body.get("line_id") if body.get("line_id") is not None else body.get("line_ids", [None])[0])
                status = body.get("status") or "edited"
                if status not in STATUSES:
                    raise ValueError("unknown status: %s" % status)
                row = p.get(line_id)
                if not row:
                    raise ValueError("line not found: %s" % line_id)
                tr = body.get("tr")
                if tr is None:
                    tr = row["tr"] or ""
                note = body.get("note") if body.get("note") is not None else (row.get("note") or "")
                if not str(tr).strip() and status in ("edited", "review", "approved", "done"):
                    p.run("UPDATE lines SET tr=NULL, status='pending', note=? WHERE id=?", (note, int(line_id)))
                else:
                    p.set_tr([line_id], str(tr), status, note)
                    p.touch()
                return {"row": self._line_view(p, line_id), "counts": p.counts()}
            finally:
                p.close()
        if path == "project/lines/status":
            p = self._open(body.get("id"))
            try:
                status = body.get("status")
                if status not in STATUSES:
                    raise ValueError("unknown status: %s" % status)
                ids = [_int(i) for i in (body.get("ids") or [])]
                if not ids:
                    raise ValueError("no lines selected")
                p.set_status(ids, status)
                p.touch()
                return {"updated": len(ids), "counts": p.counts()}
            finally:
                p.close()
        if path == "project/lines/reset":
            p = self._open(body.get("id"))
            try:
                ids = [_int(i) for i in (body.get("ids") or [])]
                if not ids:
                    raise ValueError("no lines selected")
                p.reset(ids)
                p.touch()
                return {"reset": len(ids), "counts": p.counts()}
            finally:
                p.close()
        if path == "project/line/retranslate":
            p = self._open(body.get("id"))
            try:
                c2 = copy.deepcopy(cfg)
                config._merge(c2, config._strip_empty_keys(copy.deepcopy(body.get("overrides") or {})))
                provider = providers.canonical(body.get("provider") or cfg.get("backend", "ollama"))
                providers.get_provider(provider)
                if provider == "manual":
                    raise ValueError("The manual provider does not call a model.")
                c2["backend"] = provider
                if body.get("model") and provider in ("ollama", "llamacpp", "openai"):
                    c2.setdefault(provider, {})["model"] = body["model"]
                target = p.meta("target_lang", c2["target"])
                prof = profiles.resolve(p.meta("profile", c2.get("profile", "natural")))
                model = body.get("model") or providers.model_for(c2, provider)
                tr = make_backend(c2)
                eng = engine.Engine(p, tr, self.studio_cache(), target, ctx=_int(c2.get("context"), 3), retries=1,
                                    scope=engine.cache_scope(provider, model, prof["id"], p.gl_dict()),
                                    profile=prof, provider=provider, model=model)
                val = eng.retranslate(_int(body.get("line_id")))
                return {"row": self._line_view(p, body["line_id"]), "translated": val is not None}
            finally:
                p.close()

        # ---------------------------------------------------------------- QA
        if path == "project/qa":
            p = self._open(q.get("id"))
            try:
                file_id = _int(q.get("file_id")) if q.get("file_id") else None
                limit = max(1, min(_int(q.get("limit"), 500) or 500, 5000))
                return {"latest": p.latest_qa(), "findings": p.qa_findings(q.get("severity") or None, file_id, limit),
                        "counts": p.counts()}
            finally:
                p.close()
        if path == "project/qa/run":
            p = self._open(body.get("id"))
            try:
                check = body.get("check_persian", True)
                report = p.run_qa(check_persian=bool(check))
                return {"latest": p.latest_qa(), "summary": report["summary"], "by_code": report["by_code"],
                        "total": report["total"], "findings": p.qa_findings(limit=1000)}
            finally:
                p.close()
        if path == "project/qa/fixes":
            p = self._open(body.get("id"))
            try:
                ids = [_int(i) for i in body.get("line_ids") or []] or None
                applied = p.apply_qa_fixes(line_ids=ids, apply_all=bool(body.get("apply_all")))
                return {"applied": applied, "count": len(applied), "counts": p.counts()}
            finally:
                p.close()

        # ---------------------------------------------------------------- glossary
        if path == "project/glossary":
            p = self._open(q.get("id"))
            try:
                return {"items": p.glossary_entries(), "kinds": list(GLOSSARY_KINDS)}
            finally:
                p.close()
        if path == "project/glossary/save":
            p = self._open(body.get("id"))
            try:
                kind = body.get("kind") or "preferred"
                gid = p.glossary_set(
                    body.get("term", ""), body.get("tr", ""), kind,
                    case_sensitive=bool(body.get("case_sensitive", True)),
                    note=body.get("note", ""), scope=body.get("scope", ""),
                    user=1 if str(body.get("tr") or "").strip() else 0)
                return {"glossary_id": gid, "items": p.glossary_entries()}
            finally:
                p.close()
        if path == "project/glossary/delete":
            p = self._open(body.get("id"))
            try:
                p.glossary_delete(gid=body.get("gid") if body.get("gid") is not None else None,
                                  term=body.get("term"), kind=body.get("kind"))
                return {"items": p.glossary_entries()}
            finally:
                p.close()
        if path == "project/glossary/import":
            p = self._open(body.get("id"))
            try:
                text = body.get("csv_text")
                if text is None and body.get("content_b64"):
                    text = base64.b64decode(body["content_b64"]).decode("utf-8-sig", "replace")
                if text is None and body.get("path"):
                    text = _user_path(body.get("path"), "file").read_text(encoding="utf-8-sig", errors="replace")
                if not isinstance(text, str):
                    raise ValueError("csv_text, path or an uploaded CSV file is required")
                res = p.glossary_import_csv(text)
                p.activity("glossary", "Imported glossary CSV: +%d / ~%d" % (res["added"], res["updated"]))
                return {"imported": res, "items": p.glossary_entries()}
            finally:
                p.close()
        if path == "project/glossary/extract":
            p = self._open(body.get("id"))
            try:
                sources = [r["src"] for r in p.all("SELECT DISTINCT src FROM lines")]
                found = glossary.extract(sources, max_terms=min(300, max(1, _int(body.get("max_terms"), 300))))
                added = 0
                for term, count in found:
                    if not p.one("SELECT 1 FROM glossary WHERE term=?", (term,)):
                        p.glossary_set(term, "", kind="preferred", user=0, count=count)
                        added += 1
                p.activity("glossary", "Extracted %d candidate term(s)" % added)
                return {"added": added, "found": len(found), "items": p.glossary_entries()}
            finally:
                p.close()
        if path == "project/glossary/export":
            p = self._open(body.get("id"))
            try:
                outdir = self._export_dir(p.folder)
                dest = export.export_glossary_csv_file(p, outdir / "glossary.csv")
                return {"path": str(dest.resolve())}
            finally:
                p.close()
        if path == "project/glossary/translate":
            return self._translate_job(body.get("id"), body, kind="glossary")

        # ---------------------------------------------------------------- translation memory
        if path == "project/tm":
            p = self._open(q.get("id"))
            try:
                target = p.meta("target_lang", cfg["target"])
                pid = p.folder.name
            finally:
                p.close()
            tm = self.store().tm(pid)
            try:
                limit = max(1, min(_int(q.get("limit"), 300) or 300, 2000))
                items = tm.search(q.get("q", ""), q.get("all_langs") and None or target, limit)
                return {"items": items, "stats": tm.stats(), "target": target,
                        "all_langs": bool(q.get("all_langs"))}
            finally:
                tm.close()
        if path == "project/suggest":
            p = self._open(q.get("id"))
            try:
                target = p.meta("target_lang", cfg["target"])
                row = p.get(_int(q.get("line_id")))
                if not row:
                    return {"suggestions": []}
                pid = p.folder.name
                src = row["src"]
            finally:
                p.close()
            tm = self.store().tm(pid)
            try:
                min_ratio = max(0.3, min(1.0, float(q.get("min", 0.6) or 0.6)))
                return {"suggestions": tm.suggestions(src, target, min_ratio=min_ratio,
                                                      limit=max(1, min(_int(q.get("limit"), 5) or 5, 20)))}
            finally:
                tm.close()
        if path == "project/tm/record":
            p = self._open(body.get("id"))
            tm = None
            try:
                tm = self.store().tm(p.folder.name)
                added = p.record_tm(tm, approved_only=bool(body.get("approved_only")))
                return {"added": added, "stats": tm.stats()}
            finally:
                if tm is not None:
                    tm.close()
                p.close()
        if path == "project/tm/add":
            p = self._open(body.get("id"))
            tm = None
            try:
                target = p.meta("target_lang", cfg["target"])
                tm = self.store().tm(p.folder.name)
                src, tr = (body.get("src") or "").strip(), (body.get("tr") or "").strip()
                if not src or not tr:
                    raise ValueError("both source and translation are required")
                tid = tm.add(src, tr, body.get("tgt") or target, approved=bool(body.get("approved")),
                             origin="manual", file="", line_id=None)
                return {"id": tid, "stats": tm.stats()}
            finally:
                if tm is not None:
                    tm.close()
                p.close()
        if path == "project/tm/approve":
            tm = self.store().tm(body.get("id"))
            try:
                tm.approve(_int(body.get("tm_id")), bool(body.get("approved", True)))
                return {"stats": tm.stats(), "item": tm.get(_int(body.get("tm_id")))}
            finally:
                tm.close()
        if path == "project/tm/delete":
            tm = self.store().tm(body.get("id"))
            try:
                tm.delete(_int(body.get("tm_id")))
                return {"stats": tm.stats()}
            finally:
                tm.close()
        if path == "project/tm/import":
            p = self._open(body.get("id"))
            tm = None
            try:
                if body.get("content_b64"):
                    path = self.save_upload("tm-" + p.folder.name, body.get("name") or "tm.csv", body["content_b64"])
                elif body.get("csv_text") is not None:
                    folder = self.workspace() / "uploads" / ("tm-" + p.folder.name)
                    folder.mkdir(parents=True, exist_ok=True)
                    path = folder / ("pasted-%s.csv" % time.strftime("%Y%m%d-%H%M%S"))
                    atomic_write_bytes(path, str(body["csv_text"]).encode("utf-8-sig"))
                else:
                    path = _user_path(body.get("path"), "file")
                tm = self.store().tm(p.folder.name)
                res = tm.import_csv(path, tgt=p.meta("target_lang", cfg["target"]),
                                    approved=bool(body.get("approve")), origin="import")
                return {"imported": res, "stats": tm.stats()}
            finally:
                if tm is not None:
                    tm.close()
                p.close()
        if path == "project/tm/export":
            p = self._open(body.get("id"))
            tm = None
            try:
                outdir = self._export_dir(p.folder)
                tm = self.store().tm(p.folder.name)
                dest = export.export_tm_csv_file(tm, outdir / "tm.csv")
                return {"path": str(dest.resolve()), "stats": tm.stats()}
            finally:
                if tm is not None:
                    tm.close()
                p.close()

        # ---------------------------------------------------------------- translate / manual / export
        if path == "project/translate":
            return self._translate_job(body.get("id"), body, kind="translate")
        if path == "project/manual/packets":
            p = self._open(body.get("id"))
            try:
                target = p.meta("target_lang", cfg["target"])
                packets = manual.make_packets(
                    p, target, max_chars=max(1000, min(_int(body.get("max_chars"), 7000), 30000)),
                    max_lines=max(1, min(_int(body.get("max_lines"), 60), 200)))
                return {"packets": packets[:100], "total": len(packets), "remaining": len(p.pending())}
            finally:
                p.close()
        if path == "project/manual/merge":
            p = self._open(body.get("id"))
            try:
                target = p.meta("target_lang", cfg["target"])
                rep = manual.merge(p, self.studio_cache(), target, body.get("text", ""))
                rep["counts"] = p.counts()
                return rep
            finally:
                p.close()
        if path == "project/export":
            return self._export_project(body)
        if path == "project/patch/build":
            p = self._open(body.get("id"))
            try:
                outdir = p.folder / "exports"
                outdir.mkdir(parents=True, exist_ok=True)
                dest = outdir / ("%s-%s.htpatch.zip" % (p.folder.name, time.strftime("%Y%m%d-%H%M%S")))
                n = 2
                while dest.exists():
                    dest = outdir / ("%s-%s-%d.htpatch.zip" % (p.folder.name, time.strftime("%Y%m%d-%H%M%S"), n))
                    n += 1
                file_ids = body.get("file_ids")
                built = patch.build_patch(p, dest, file_ids=file_ids, shape=bool(body.get("shape")),
                                          note=body.get("note") or "")
                info = patch.inspect_patch(built)
                return {"path": str(Path(built).resolve()), "info": info}
            finally:
                p.close()

        # ---------------------------------------------------------------- patch tools
        if path == "patch/inspect":
            if body.get("content_b64"):
                target = self.save_upload("patches", body.get("name") or "patch.zip", body["content_b64"])
            else:
                target = _user_path(body.get("path"), "file")
            info = patch.inspect_patch(target)
            info["uploaded"] = str(target) if body.get("content_b64") else None
            return info
        if path == "patch/apply":
            target = _user_path(body.get("path"), "file")
            dest = _user_path(body.get("dest"), "dir")
            return patch.apply_patch(target, dest, allow_overwrite=bool(body.get("allow_overwrite", False)),
                                     make_backup=bool(body.get("make_backup", True)))
        if path == "patch/rollback":
            dest = _user_path(body.get("dest"), "dir")
            backups = body.get("backups")
            if not isinstance(backups, list):
                raise ValueError("backups list is required")
            return patch.rollback(dest, backups)

        # ---------------------------------------------------------------- Persian / fonts / OCR / APK
        if path == "persian/check":
            text = body.get("text", "")
            if not isinstance(text, str):
                raise ValueError("text must be a string")
            target = body.get("target") or cfg.get("target", "fa")
            if body.get("lines"):
                return {"lines": [persian.report(x, target) for x in text.splitlines() if x.strip()],
                        "target": target}
            return persian.report(text[:50000], target)
        if path == "persian/fix":
            text = body.get("text", "")
            if not isinstance(text, str):
                raise ValueError("text must be a string")
            fixed, applied = persian.autofix(text[:50000])
            return {"text": fixed, "applied": applied,
                    "report": persian.report(fixed, body.get("target") or cfg.get("target", "fa"))}
        if path == "fonts/scan":
            folder = _user_path(q.get("path"), "dir")
            return fonts.scan_fonts(folder)
        if path == "fonts/check":
            if body.get("content_b64"):
                name = safe_filename(body.get("name") or "font.ttf", "font.ttf")
                if not name.lower().endswith((".ttf", ".otf", ".ttc")):
                    raise ValueError("supported font types: .ttf, .otf, .ttc (WOFF is not supported)")
                target = self.save_upload("fonts", name, body["content_b64"], max_bytes=64 * 1024 * 1024)
            else:
                target = _user_path(body.get("path"), "file")
            return fonts.font_info(target)
        if path == "ocr/status":
            avail = ocr.available()
            out = {"available": avail, "path": ocr.tesseract_path() or "", "languages": [], "lang_map": ocr.DEFAULT_LANGS}
            if avail:
                try:
                    out["languages"] = ocr.list_languages()
                except ocr.OcrUnavailable as e:
                    out["error"] = str(e)
            return out
        if path == "ocr/recognize":
            lang = body.get("lang") or cfg.get("ocr", {}).get("lang", "eng")
            psm = max(0, min(_int(body.get("psm"), 6), 13))
            if body.get("content_b64"):
                name = safe_filename(body.get("name") or "image.png", "image.png")
                if Path(name).suffix.lower() not in ocr.IMAGE_EXT:
                    raise ValueError("unsupported image type: %s" % Path(name).suffix)
                target = self.save_upload("ocr", name, body["content_b64"], max_bytes=ocr.MAX_IMAGE_BYTES + 1024)
            else:
                target = _user_path(body.get("path"), "file")
            try:
                res = ocr.recognize_detailed(target, lang=lang, psm=psm)
            except ocr.OcrUnavailable as e:
                raise ValueError(str(e))
            res["image"] = str(target)
            res["report"] = persian.report(res.get("text", ""), "fa") if body.get("analyze_persian") else None
            return res
        if path == "android/inspect":
            src = body if method == "POST" else q
            if src.get("content_b64"):
                name = safe_filename(src.get("name") or "game.apk", "game.apk")
                if not name.lower().endswith((".apk", ".xapk", ".apks", ".zip")):
                    raise ValueError("expected an .apk file")
                apk = self.save_upload("apk", name, src["content_b64"])
            else:
                apk = _user_path(src.get("path") or src.get("apk_path"), "file")
            scan = android.scan_apk(apk)
            scan["apk_path"] = str(Path(apk).resolve())
            scan["uploaded"] = bool(src.get("content_b64"))
            return scan

        raise ValueError("unknown endpoint: %s" % path)

    # ================================================================ studio multi-step helpers
    def _export_dir(self, project_folder):
        base = project_folder / "exports"
        base.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest = base / stamp
        n = 2
        while dest.exists():
            dest = base / ("%s-%d" % (stamp, n))
            n += 1
        dest.mkdir(parents=True)
        return dest

    def _export_project(self, body):
        p = self._open(body.get("id"))
        try:
            kind = body.get("kind", "all")
            shape = bool(body.get("shape"))
            outdir = self._export_dir(p.folder)
            saved = []
            if kind == "file":
                fid = body.get("file_id")
                if fid is None:
                    raise ValueError("file_id is required for a single file export")
                saved.append(str(p.export_file(_int(fid), outdir, shape=shape).resolve()))
            elif kind in ("files", "all"):
                for f in p.files():
                    saved.append(str(p.export_file(f["id"], outdir, shape=shape).resolve()))
            if kind in ("texts", "all"):
                saved.append(str(export.export_project_texts_csv(p, outdir / "texts.csv").resolve()))
            if kind in ("glossary", "all"):
                saved.append(str(export.export_glossary_csv_file(p, outdir / "glossary.csv").resolve()))
            if kind in ("qa-json", "all"):
                saved.append(str(export.export_qa_report(p, outdir / "qa.json", "json").resolve()))
            if kind == "qa-csv":
                saved.append(str(export.export_qa_report(p, outdir / "qa.csv", "csv").resolve()))
            if kind in ("tm", "all"):
                tm = self.store().tm(p.folder.name)
                try:
                    saved.append(str(export.export_tm_csv_file(tm, outdir / "tm.csv").resolve()))
                finally:
                    tm.close()
            if not saved:
                raise ValueError("unknown export kind: %s" % kind)
            p.activity("export", "Exported %s (%d file(s))" % (kind, len(saved)))
            return {"saved": saved, "dir": str(outdir.resolve())}
        finally:
            p.close()

    def _import_folder(self, body):
        folder = _user_path(body.get("folder"), "dir")
        det = engines.detect_folder(folder)
        scan = engines.scan_folder(folder)
        wanted = None
        if body.get("files"):
            wanted = {clean_rel(x, "") for x in body["files"] if str(x).strip()}
        limit = max(1, min(_int(body.get("limit"), 500) or 500, 2000))
        chosen = [f for f in scan["files"] if wanted is None or f["path"] in wanted][:limit]

        pid = body.get("project_id")
        created = False
        if pid:
            proj = self._open(pid)
        else:
            name = (body.get("name") or folder.name).strip()
            profile_id = body.get("profile") or self.cfg.get("profile", "natural")
            if profile_id not in {x["id"] for x in profiles.list_profiles()}:
                raise ValueError("unknown profile: %s" % profile_id)
            proj = self.store().create(
                name, game_name=body.get("game_name") or name, platform=body.get("platform") or "windows",
                engine=body.get("engine") or det["engine"], source_lang=body.get("source_lang") or "auto",
                target_lang=body.get("target_lang") or self.cfg.get("target", "fa"), profile=profile_id,
                engine_info={"detection": det, "scan": {"count": scan["count"], "root": scan["root"]}})
            created = True
        imported, skipped = [], []
        try:
            for f in chosen:
                try:
                    fid = proj.add_file(folder / f["path"], f["path"], f["format"])
                    imported.append({"id": fid, "path": f["path"], "format": f["format"]})
                except Exception as e:  # one bad file must not lose the others
                    skipped.append({"path": f["path"], "error": str(e)[:300]})
            info = self.project_detail(proj.folder.name)
        finally:
            proj.close()
        return {"project": info, "imported": imported, "skipped": skipped, "detection": det,
                "scan": {"count": scan["count"], "files": scan["files"][:limit], "truncated": scan.get("truncated"),
                         "skipped": scan.get("skipped", [])}, "created": created}

    def _import_files(self, body):
        p = self._open(body.get("id"))
        imported, skipped = [], []
        try:
            files = body.get("files")
            if not isinstance(files, list) or not files:
                raise ValueError("files list is required")
            if len(files) > 300:
                raise ValueError("too many files in one request (limit 300)")
            for idx, item in enumerate(files):
                name = safe_filename(item.get("name") or ("file-%d.txt" % (idx + 1)))
                try:
                    rel = clean_rel(item.get("rel_path") or name, name)
                    if item.get("content_b64"):
                        src = self.save_upload("project-" + p.folder.name, name, item["content_b64"])
                    elif item.get("path"):
                        src = _user_path(item["path"], "file")
                    else:
                        raise ValueError("no file content")
                    fmt = item.get("format") or formats.detect_format(rel)
                    fid = p.add_file(src, rel, fmt)
                    imported.append({"id": fid, "path": rel, "format": fmt})
                except Exception as e:
                    skipped.append({"name": name, "error": str(e)[:300]})
            pid = p.folder.name
        finally:
            p.close()
        return {"project": self.project_detail(pid), "imported": imported, "skipped": skipped}

    def _import_apk(self, body):
        if body.get("content_b64"):
            upload_name = body.get("file_name") or body.get("filename") or body.get("name") or "game.apk"
            upload_name = safe_filename(upload_name, "game.apk")
            if not upload_name.lower().endswith((".apk", ".xapk", ".apks", ".zip")):
                upload_name += ".apk"
            apk = self.save_upload("apk", upload_name, body["content_b64"])
        else:
            apk = _user_path(body.get("apk_path") or body.get("path"), "file")
        scan = android.scan_apk(apk)
        decode = bool(body.get("full") or body.get("decode"))
        locales = body.get("locales")
        if not locales:
            locales = ["default"]
        if decode and not tools.which("apktool"):
            raise ValueError("apktool is not installed, so the APK cannot be decoded into text resources. "
                             "Install apktool separately or import the plain-text XML files directly.")
        name = (body.get("name") or Path(apk).stem).strip()
        profile_id = body.get("profile") or self.cfg.get("profile", "natural")
        if profile_id not in {x["id"] for x in profiles.list_profiles()}:
            raise ValueError("unknown profile: %s" % profile_id)
        proj = self.store().create(
            name, game_name=body.get("game_name") or name, platform="android", engine="android",
            source_lang=body.get("source_lang") or "auto",
            target_lang=body.get("target_lang") or self.cfg.get("target", "fa"), profile=profile_id,
            engine_info={"apk": scan})
        pid, folder = proj.folder.name, proj.folder
        imported, skipped, extra = [], [], {}
        try:
            if decode:
                decoded = folder / "decoded"
                proj.close()
                try:
                    android.apktool_decode(apk, decoded)
                except Exception:
                    shutil.rmtree(folder, ignore_errors=True)
                    raise
                proj = self.store().open(pid)
                wanted = {str(x).strip().lower() for x in locales if str(x).strip()}
                for p in sorted((decoded / "res").glob("values*/*.xml")) if (decoded / "res").is_dir() else []:
                    locale = "default" if p.parent.name == "values" else p.parent.name[len("values-"):]
                    if locale.lower() not in wanted:
                        continue
                    rel = p.relative_to(decoded).as_posix()
                    try:
                        raw = p.read_bytes()
                        check = android.validate_resource_xml(raw)
                        if not check["ok"]:
                            skipped.append({"path": rel, "error": "; ".join(check["errors"])[:200]})
                            continue
                        fid = proj.add_file(p, rel, "xml")
                        imported.append({"id": fid, "path": rel, "format": "xml", "strings": check["strings"]})
                    except Exception as e:
                        skipped.append({"path": rel, "error": str(e)[:200]})
                extra["decoded_dir"] = str(decoded.resolve())
                if imported:
                    proj.set_meta("decoded_dir", str(decoded.resolve()))
            else:
                outdir = folder / "extracted"
                ext = android.extract_strings(apk, outdir, locales=locales)
                for rec in ext["files"]:
                    try:
                        fid = proj.add_file(Path(rec["dest"]), rec["path"], "xml")
                        imported.append({"id": fid, "path": rec["path"], "format": "xml", "strings": rec["strings"]})
                    except Exception as e:
                        skipped.append({"path": rec["path"], "error": str(e)[:200]})
                for s in ext["skipped"]:
                    skipped.append(s)
                extra["extracted_dir"] = str(outdir.resolve())
                if not imported:
                    proj.close()
                    shutil.rmtree(folder, ignore_errors=True)
                    raise ValueError("No plain-text string resources were found in this APK. Compiled APKs keep "
                                     "resources binary; install apktool to decode the APK and import its text "
                                     "resources, or extract the XML files yourself.")
            proj.activity("import", "Imported APK %s (%d file(s))" % (Path(apk).name, len(imported)))
            proj.touch()
            info = self.project_detail(pid)
        finally:
            try:
                proj.close()
            except Exception:
                pass
        return {"project": info, "imported": imported, "skipped": skipped, "scan": scan, **extra}


APP = App()


# ==================================================================== HTTP handler
class Handler(BaseHTTPRequestHandler):
    server_version = "HomiTranslate"

    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype="application/json; charset=utf-8", extra=None):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0].strip().lower()
        if host not in ("127.0.0.1", "localhost"):
            return False
        origin = self.headers.get("Origin")
        if origin:
            if urlparse(origin).hostname not in ("127.0.0.1", "localhost"):
                return False
        return True

    def _token_ok(self):
        return secrets.compare_digest(self.headers.get("X-HT-Token") or "", APP.token)

    def _csp(self):
        return {"Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                           "img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; "
                                           "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"}

    def _drain(self, cap=4 * 1024 * 1024):
        """Consume a small request body before an early error reply.

        Closing a socket that still has unread request bytes makes Windows send TCP RST,
        which can hide the 4xx response from the client. Oversized bodies are not drained
        (the connection is closed instead) to avoid wasting memory/time on hostile input.
        """
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self.close_connection = True
            return
        if n <= 0:
            return
        if n > cap:
            self.close_connection = True
            return
        try:
            self.rfile.read(n)
        except OSError:
            self.close_connection = True

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        u = urlparse(self.path)
        path = u.path
        if path in ("/", "/index.html"):
            try:
                html = UI_PATH.read_text(encoding="utf-8").replace("{{TOKEN}}", APP.token)
            except OSError:
                return self._send(500, {"error": "UI files are missing"})
            return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8", self._csp())
        if path.startswith("/assets/"):
            name = path[len("/assets/"):]
            if name not in ASSETS:
                return self._send(404, {"error": "not found"})
            try:
                data = (UI_DIR / name).read_bytes()
            except OSError:
                return self._send(404, {"error": "not found"})
            return self._send(200, data, ASSETS[name])
        if path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        if path.startswith(STUDIO_PREFIX):
            if not self._token_ok():
                return self._send(403, {"error": "forbidden"})
            name = path[len(STUDIO_PREFIX):]
            if name not in STUDIO_GET:
                if name in STUDIO_POST:
                    return self._send(405, {"error": "use POST"})
                return self._send(404, {"error": "unknown endpoint: %s" % name})
            return self._dispatch(lambda q, b: APP.studio("GET", name, q, b), u, {})
        if path not in READ_ONLY:
            return self._send(405, {"error": "use POST"})
        self._api(u, {})

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-HT") != "1":
            self._drain()
            return self._send(403, {"error": "forbidden"})
        u = urlparse(self.path)
        path = u.path
        studio = path.startswith(STUDIO_PREFIX)
        name = path[len(STUDIO_PREFIX):] if studio else None
        if studio:
            if not self._token_ok():
                self._drain()
                return self._send(403, {"error": "forbidden"})
            if name not in STUDIO_POST:
                self._drain()
                if name in STUDIO_GET:
                    return self._send(405, {"error": "use GET"})
                return self._send(404, {"error": "unknown endpoint: %s" % name})
            limit = MAX_UPLOAD_JSON if name in UPLOAD_ROUTES else MAX_BODY
        else:
            limit = MAX_UPLOAD_JSON if path == "/api/open" else MAX_BODY
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self.close_connection = True
            return self._send(400, {"error": "bad Content-Length"})
        if n < 0:
            self.close_connection = True
            return self._send(400, {"error": "bad Content-Length"})
        if n > limit:
            self._drain(cap=limit)
            self.close_connection = True
            return self._send(413, {"error": "request body too large (limit %d MB)" % (limit // 1048576)})
        try:
            raw = self.rfile.read(n) if n else b"{}"
            body = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return self._send(400, {"error": "bad json"})
        if not isinstance(body, dict):
            return self._send(400, {"error": "request body must be a JSON object"})
        if studio:
            return self._dispatch(lambda q, b: APP.studio("POST", name, q, b), u, body)
        self._api(u, body)

    def _dispatch(self, fn, u, body):
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            res = fn(q, body)
            self._send(200, res if res is not None else {"ok": True})
        except KeyError as e:
            self._send(400, {"error": "missing field: %s" % (e.args[0] if e.args else e)})
        except (ValueError, BackendError, OSError) as e:
            self._send(400, {"error": str(e)})
        except Exception as e:  # never kill the server on a bad request
            self._send(500, {"error": "%s: %s" % (type(e).__name__, e)})

    # ---------------------------------------------------------------- legacy API
    def _api(self, u, body):
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            res = self.route(u.path, q, body)
            self._send(200, res if res is not None else {"ok": True})
        except KeyError as e:
            self._send(400, {"error": "missing field: %s" % (e.args[0] if e.args else e)})
        except (ValueError, BackendError, OSError) as e:
            self._send(400, {"error": str(e)})
        except Exception as e:
            self._send(500, {"error": "%s: %s" % (type(e).__name__, e)})

    def route(self, path, q, body):
        A = APP
        if path == "/api/state":
            return A.state()
        if path == "/api/job":
            r = dict(A.job)
            if A.proj:
                r["counts"] = A.proj.counts()
            return r
        if path == "/api/config":
            config.update(A.cfg, body, path=A.config_path)
            return config.public(A.cfg)
        if path == "/api/open":
            return A.open(body)
        if path == "/api/recommend":
            n = len(A.proj.pending()) if A.proj else 0
            return advisor.recommend(n, A.cfg)
        if path == "/api/speedtest":
            return A.speedtest()
        if path == "/api/pull":
            return A.pull(body)
        if path == "/api/stop":
            A.stop.set()
            return None
        p = A.need_project()
        if path == "/api/glossary":
            return {"items": p.gl_all()}
        if path == "/api/glossary/extract":
            added = 0
            for term, c in glossary.extract(A.doc.entries):
                if not p.one("SELECT 1 FROM glossary WHERE term=?", (term,)):
                    p.gl_set(term, "", count=c)
                    added += 1
            return {"added": added}
        if path == "/api/glossary/save":
            p.gl_set(body["term"], body.get("tr", ""), user=1 if body.get("tr") else 0)
            return None
        if path == "/api/glossary/delete":
            p.gl_del(body["term"])
            return None
        if path == "/api/glossary/translate":
            return A.glossary_translate()
        if path == "/api/translate":
            return A.translate(body)
        if path == "/api/lines":
            total, rows = p.page(q.get("filter", "all"), q.get("q", ""), int(q.get("offset", 0)), int(q.get("limit", 100)))
            return {"total": total, "rows": rows}
        if path == "/api/line/save":
            p.set_tr([int(body["id"])], body["tr"], "edited")
            return None
        if path == "/api/line/retranslate":
            eng = engine.Engine(p, A.translator(), A.cache(), p.meta("target"), ctx=A.cfg["context"])
            eng.retranslate(int(body["id"]))
            return p.get(int(body["id"]))
        if path == "/api/manual/packets":
            return {"packets": manual.make_packets(p, p.meta("target"), int(body.get("max_chars", 7000)))}
        if path == "/api/manual/merge":
            return manual.merge(p, A.cache(), p.meta("target"), body["text"])
        if path == "/api/export":
            return A.export(body)
        raise ValueError("unknown endpoint: %s" % path)


def serve(port=8765, open_browser=True):
    srv = None
    for pt in range(port, port + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", pt), Handler)
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit("no free port near %d" % port)
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    print("HomiTranslate Studio running at", url, "(Ctrl+C to quit)", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
