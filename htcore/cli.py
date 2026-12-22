"""Command line interface. Everything the web UI does is available here."""
import argparse
import json
import sys
import threading
from pathlib import Path

from . import (advisor, analyze, android, config, engine, engines, export, fonts, glossary, manual,
               ocr, patch, persian, profiles, providers, tools, __version__)
from .backends import BackendError, make_backend
from .projects import ProjectStore
from .store import Cache, open_project
from .tm import TranslationMemory

FORMAT_CHOICES = ["json", "csv", "po", "txt", "kv", "rpgmaker", "xml", "renpy"]


def _out(*a):
    print(*a, flush=True)


def _json(obj):
    _out(json.dumps(obj, ensure_ascii=False, indent=2))


def _common(p):
    p.add_argument("file")
    p.add_argument("--format", choices=FORMAT_CHOICES, help="default: guessed from extension")
    p.add_argument("--target", help="target language code (default from config, fa)")
    p.add_argument("--src-col", help="CSV: source column (name or number)")
    p.add_argument("--dst-col", help="CSV: destination column (name or number); created if missing")
    p.add_argument("--delimiter", help="CSV delimiter")
    p.add_argument("--out", default="out", help="output folder (default: out)")
    p.add_argument("--workdir", default=".homitranslate")


def _backend_opts(p):
    p.add_argument("--backend", choices=["ollama", "llamacpp", "openai", "argos", "mock"], help="override config backend")
    p.add_argument("--model", help="override model name")
    p.add_argument("--profile", choices=[x["id"] for x in profiles.list_profiles()], help="translation style profile")
    p.add_argument("--batch", type=int)
    p.add_argument("--shape", action="store_true", help="join Arabic letters + visual RTL order (for engines without RTL)")


def _setup(a, cfg):
    target = a.target or cfg["target"]
    opt = {}
    for k in ("src_col", "dst_col", "delimiter"):
        v = getattr(a, k, None)
        if v:
            opt[{"src_col": "src", "dst_col": "dst"}.get(k, k)] = v
    proj, doc = open_project(a.file, target, a.format, a.workdir, **opt)
    return proj, doc, target


def _translator(a, cfg):
    if getattr(a, "backend", None):
        cfg["backend"] = a.backend
    if getattr(a, "model", None):
        key = {"openai": "openai", "llamacpp": "llamacpp"}.get(cfg["backend"], "ollama")
        if key in ("openai", "llamacpp", "ollama"):
            cfg[key]["model"] = a.model
    return make_backend(cfg)


def _store(a, cfg):
    root = getattr(a, "root", None) or (config.workspace(cfg) / "projects")
    return ProjectStore(root)


def _bar(done=0, total=0, msg="", flagged=0, **_):
    if total:
        w = 30
        n = int(w * done / total)
        sys.stdout.write("\r[%s%s] %d/%d  flagged:%d %s" % ("#" * n, "." * (w - n), done, total, flagged, msg[:20]))
        sys.stdout.flush()


# ---------------------------------------------------------------- legacy single-file commands
def cmd_analyze(a, cfg):
    proj, doc, target = _setup(a, cfg)
    text = Path(a.file).read_text(encoding="utf-8", errors="ignore")
    info = analyze.analyze(a.file, doc, text)
    _out(json.dumps(info, ensure_ascii=False, indent=2))


def cmd_recommend(a, cfg):
    n = 0
    if a.file:
        proj, doc, _ = _setup(a, cfg)
        n = len(doc.entries)
    _out(json.dumps(advisor.recommend(n, cfg), ensure_ascii=False, indent=2))


def cmd_pull(a, cfg):
    _out("Downloading %s (you approved this by running the command) ..." % a.model)
    advisor.pull_model(a.model, lambda status="", done=0, total=0: _bar(done, total, status))
    _out("\ndone")


def cmd_glossary(a, cfg):
    proj, doc, target = _setup(a, cfg)
    if a.import_file:
        data = json.loads(Path(a.import_file).read_text(encoding="utf-8"))
        for k, v in data.items():
            proj.gl_set(k, v or "", user=1 if v else 0)
    if a.extract or not proj.gl_all():
        for term, c in glossary.extract(doc.entries):
            if not proj.one("SELECT 1 FROM glossary WHERE term=?", (term,)):
                proj.gl_set(term, "", count=c)
    if a.translate:
        engine.translate_glossary(proj, _translator(a, cfg), target, lambda **k: _bar(**k))
        _out("")
    for g in proj.gl_all():
        _out("%4d  %-40s => %s" % (g["count"], g["term"], g["tr"]))
    if a.export:
        _out("saved", export.export_glossary(proj, a.out))


def cmd_translate(a, cfg):
    proj, doc, target = _setup(a, cfg)
    tr = _translator(a, cfg)
    profile_id = getattr(a, "profile", None) or cfg.get("profile", "natural")
    cache = Cache(Path(a.workdir) / ("mock-cache.db" if cfg["backend"] == "mock" else "cache.db"))
    if not proj.gl_all() and not a.no_glossary:
        for term, c in glossary.extract(doc.entries):
            proj.gl_set(term, "", count=c)
    scope = engine.cache_scope(cfg["backend"], providers.model_for(cfg, cfg["backend"]), profile_id, proj.gl_dict())
    stop = threading.Event()
    try:
        if not a.no_glossary and any(not g["tr"] and not g["user"] for g in proj.gl_all()):
            _out("Translating glossary first ...")
            engine.translate_glossary(proj, tr, target, lambda **k: _bar(**k), stop)
            _out("")
        eng = engine.Engine(proj, tr, cache, target, batch=a.batch or cfg["batch"], ctx=cfg["context"],
                            progress=_bar, stop=stop, scope=scope, profile=profiles.resolve(profile_id),
                            provider=cfg["backend"], model=providers.model_for(cfg, cfg["backend"]))
        stats = eng.run()
    except KeyboardInterrupt:
        stop.set()
        _out("\nStopped. Run the same command again to resume.")
        return 1
    except BackendError as e:
        _out("\nBackend error: %s\nProgress is saved; run the same command again to resume." % e)
        return 1
    _out("\n%s" % json.dumps(stats))
    dest = export.export_file(proj, doc, a.out, a.shape or cfg["shape"])
    _out("saved", dest)
    c = proj.counts()
    _out("report: done=%d cached=%d skipped=%d flagged=%d" % (c["done"], stats["cached"], c["skip"], c["flagged"]))


def cmd_manual(a, cfg):
    proj, doc, target = _setup(a, cfg)
    cache = Cache(Path(a.workdir) / "cache.db")
    if a.merge:
        rep = manual.merge(proj, cache, target, Path(a.merge).read_text(encoding="utf-8"))
        _out(json.dumps(rep, ensure_ascii=False))
        if rep["remaining"]:
            _out("%d lines still need translation: run --packets again." % rep["remaining"])
        else:
            _out("saved", export.export_file(proj, doc, a.out, a.shape or cfg["shape"]))
        return
    outdir = Path(a.out) / "packets"
    outdir.mkdir(parents=True, exist_ok=True)
    pk = manual.make_packets(proj, target, a.max_chars)
    for n, p in enumerate(pk, 1):
        (outdir / ("packet_%03d.txt" % n)).write_text(p["prompt"], encoding="utf-8")
    _out("%d packets written to %s" % (len(pk), outdir))


def cmd_export(a, cfg):
    proj, doc, target = _setup(a, cfg)
    kind = a.kind
    if kind == "file":
        _out("saved", export.export_file(proj, doc, a.out, a.shape or cfg["shape"]))
    elif kind == "texts":
        _out("saved", export.export_texts_csv(proj, a.out))
    elif kind == "glossary":
        _out("saved", export.export_glossary(proj, a.out))
    elif kind == "prompt":
        _out("saved", export.export_prompt(proj, target, a.out))


# ---------------------------------------------------------------- Studio commands
def cmd_serve(a, cfg):
    from . import server
    server.serve(port=a.port, open_browser=not a.no_browser)


def cmd_detect(a, cfg):
    _json(engines.detect_folder(a.folder))


def cmd_scan(a, cfg):
    _json(engines.scan_folder(a.folder))


def cmd_tools(a, cfg):
    _json(tools.detect(a.names or None, versions=not a.no_versions))


def cmd_fonts(a, cfg):
    out = []
    for target in a.paths:
        p = Path(target)
        try:
            if p.is_dir():
                out.append(fonts.scan_fonts(p))
            else:
                out.append(fonts.font_info(p))
        except (fonts.FontError, ValueError, OSError) as e:
            out.append({"path": str(p), "error": str(e)})
    _json(out[0] if len(out) == 1 else out)


def cmd_persian(a, cfg):
    text = a.text
    if a.file:
        text = Path(a.file).read_text(encoding="utf-8", errors="replace")
    if text is None:
        raise SystemExit("give TEXT or --file FILE")
    target = a.target or cfg["target"]
    if a.lines:
        _json([persian.report(line, target) for line in text.splitlines() if line.strip()])
    else:
        _json(persian.report(text, target))


def cmd_apk(a, cfg):
    if a.apk_cmd == "inspect":
        _json(android.scan_apk(a.apk))
    elif a.apk_cmd == "extract":
        _json(android.extract_strings(a.apk, a.out, locales=a.locale))
    elif a.apk_cmd == "decode":
        _json(android.apktool_decode(a.apk, a.out))
    elif a.apk_cmd == "build":
        _json(android.apktool_build(a.folder, a.out))
    elif a.apk_cmd == "validate-xml":
        data = Path(a.apk).read_bytes()
        _json(android.validate_resource_xml(data))
    elif a.apk_cmd == "zipalign":
        _json(android.zipalign_verify(a.apk))
    elif a.apk_cmd == "signature":
        _json(android.apksigner_verify(a.apk))
    elif a.apk_cmd == "metadata":
        _json(android.apk_metadata(a.apk))
    else:
        raise SystemExit("unknown apk command")


def _project(a, cfg):
    return _store(a, cfg).open(a.project)


def cmd_project(a, cfg):
    store = _store(a, cfg)
    act = a.project_cmd
    if act == "list":
        _json([{"id": p.get("id"), "name": p.get("name"), "engine": p.get("engine"), "target": p.get("target_lang"),
                "counts": p.get("counts"), "progress": p.get("progress"), "error": p.get("error")}
               for p in store.list(include_archived=a.archived)])
        return
    if act == "create":
        proj = store.create(a.name, game_name=a.game_name or a.name, platform=a.platform, engine=a.engine,
                            source_lang=a.source_lang, target_lang=a.target_lang, profile=a.profile,
                            notes=a.notes or "")
        info = proj.info()
        proj.close()
        _json(info)
        return
    if act == "import":
        folder = Path(a.folder).resolve()
        det = engines.detect_folder(folder)
        scan = engines.scan_folder(folder)
        proj = store.create(a.name or folder.name, game_name=a.game_name or folder.name, platform=a.platform,
                            engine=det["engine"], source_lang=a.source_lang, target_lang=a.target_lang,
                            profile=a.profile, engine_info={"detection": det, "scan": {
                                "count": scan["count"], "estimated_chars": scan["estimated_chars"]}})
        imported, skipped = [], []
        for f in scan["files"][:max(0, a.limit)]:
            src = folder / f["path"]
            try:
                fid = proj.add_file(src, f["path"], f["format"])
                imported.append({"id": fid, "path": f["path"], "format": f["format"]})
            except Exception as e:
                skipped.append({"path": f["path"], "error": str(e)[:200]})
        info = {"project": proj.info(), "imported": imported, "skipped": skipped, "detection": det}
        proj.close()
        _json(info)
        return
    if act == "info":
        proj = _project(a, cfg)
        info = proj.info()
        _json(info)
        proj.close()
        return
    if act == "qa":
        proj = _project(a, cfg)
        rep = proj.run_qa()
        fixed = proj.apply_qa_fixes(apply_all=True) if a.fix else []
        out = {"target": rep["target"], "total": rep["total"], "summary": rep["summary"],
               "by_code": rep["by_code"], "fixed": len(fixed)}
        proj.close()
        _json(out)
        return
    if act == "translate":
        proj = _project(a, cfg)
        provider = a.backend or cfg.get("backend", "ollama")
        c = dict(cfg)
        c["backend"] = provider
        if a.model:
            key = {"openai": "openai", "llamacpp": "llamacpp", "ollama": "ollama"}.get(provider)
            if key:
                c.setdefault(key, {})["model"] = a.model
        if provider == "manual":
            _out("The manual provider does not call a model. Use the manual packet tools from the UI or CLI.")
            proj.close()
            return 1
        profile_id = a.profile or proj.meta("profile", cfg.get("profile", "natural"))
        target = proj.meta("target", cfg["target"])
        tr = make_backend(c)
        model = a.model or providers.model_for(c, provider)
        cache = Cache(Path(a.workdir) / ("mock-cache.db" if provider == "mock" else "cache.db"))
        scope = engine.cache_scope(provider, model, profile_id,
                                   {g["term"]: g["tr"] for g in proj.glossary() if g["kind"] == "preferred" and g["tr"]})
        eng = engine.Engine(proj, tr, cache, target, batch=a.batch or cfg["batch"], ctx=cfg["context"],
                            progress=_bar if sys.stdout.isatty() else None, scope=scope,
                            profile=profiles.resolve(profile_id), provider=provider, model=model)
        try:
            stats = eng.run()
        except BackendError as e:
            _out("Backend error: %s" % e)
            _out(json.dumps({"project": proj.folder.name, "counts": proj.counts(), "error": str(e)}))
            proj.close()
            return 1
        tm_added = 0
        if a.tm:
            tm = store.tm(proj.folder.name)
            tm_added = proj.record_tm(tm, approved_only=False)
            tm.close()
        out = {"project": proj.folder.name, "stats": stats, "counts": proj.counts(), "tm_added": tm_added}
        proj.close()
        _json(out)
        return
    if act == "export":
        proj = _project(a, cfg)
        outdir = Path(a.out)
        outdir.mkdir(parents=True, exist_ok=True)
        saved = []
        for f in proj.files():
            saved.append(str(proj.export_file(f["id"], outdir, shape=a.shape)))
        if a.all:
            saved.append(str(export.export_project_texts_csv(proj, outdir / "texts.csv")))
            saved.append(str(export.export_glossary_csv_file(proj, outdir / "glossary.csv")))
            saved.append(str(export.export_qa_report(proj, outdir / "qa.json")))
            tm = store.tm(proj.folder.name)
            saved.append(str(export.export_tm_csv_file(tm, outdir / "tm.csv")))
            tm.close()
        proj.close()
        _json({"saved": saved})
        return
    if act == "patch":
        proj = _project(a, cfg)
        dest = patch.build_patch(proj, a.out, shape=a.shape, note=a.note or "")
        proj.close()
        _json({"patch": str(dest.resolve()), "info": patch.inspect_patch(dest)})
        return
    if act == "tm":
        proj = _project(a, cfg)
        tm = store.tm(proj.folder.name)
        added = proj.record_tm(tm, approved_only=a.approved) if not a.stats_only else 0
        out = {"added": added, "stats": tm.stats()}
        tm.close()
        proj.close()
        _json(out)
        return
    if act == "delete":
        if not a.yes:
            _out("Refusing to delete without --yes")
            return 1
        removed = store.delete(a.project)
        _json({"archived_backup": removed})
        return
    if act == "backup":
        _json({"backup": str(store.backup(a.project))})
        return
    raise SystemExit("unknown project command")


def cmd_tm(a, cfg):
    if a.project:
        tm_path = _store(a, cfg).folder(a.project) / "tm.db"
        if not tm_path.exists():
            _json({"total": 0, "approved": 0})
            return
    else:
        tm_path = config.workspace(cfg) / "memory.db"
    tm = TranslationMemory(tm_path)
    try:
        if a.tm_cmd == "stats":
            _json(tm.stats())
        elif a.tm_cmd == "search":
            _json(tm.suggestions(a.query, a.lang))
        elif a.tm_cmd == "export":
            _out("saved", export.export_tm_csv_file(tm, a.out))
        elif a.tm_cmd == "import":
            _json(tm.import_csv(a.out, tgt=a.lang, approve=a.approve))
        elif a.tm_cmd == "add":
            _json({"id": tm.add(a.query, a.translation, a.lang, approved=a.approve, origin="manual")})
        else:
            raise SystemExit("unknown tm command")
    finally:
        tm.close()


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="homitranslate", description="HomiTranslate Studio %s - offline-first game localization" % __version__)
    sub = ap.add_subparsers(dest="cmd")

    # ---- legacy / single-file commands
    p = sub.add_parser("serve", help="start the local web UI / Studio (default)")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.set_defaults(fn=cmd_serve)

    p = sub.add_parser("analyze", help="file statistics + engine guess")
    _common(p)
    p.set_defaults(fn=cmd_analyze)

    p = sub.add_parser("recommend", help="GPU/Ollama check and method suggestion")
    p.add_argument("file", nargs="?")
    p.add_argument("--format")
    p.add_argument("--target")
    p.add_argument("--src-col")
    p.add_argument("--dst-col")
    p.add_argument("--delimiter")
    p.add_argument("--out", default="out")
    p.add_argument("--workdir", default=".homitranslate")
    p.set_defaults(fn=cmd_recommend)

    p = sub.add_parser("pull", help="download an Ollama model (explicit command = your approval)")
    p.add_argument("model")
    p.set_defaults(fn=cmd_pull)

    p = sub.add_parser("glossary", help="extract / show / translate / import / export the glossary")
    _common(p)
    _backend_opts(p)
    p.add_argument("--extract", action="store_true")
    p.add_argument("--translate", action="store_true", help="translate empty glossary entries with the backend")
    p.add_argument("--import-file", help="JSON {term: translation} to merge in as your own values")
    p.add_argument("--export", action="store_true")
    p.set_defaults(fn=cmd_glossary)

    p = sub.add_parser("translate", help="glossary + translation + save to out/ (resumes automatically)")
    _common(p)
    _backend_opts(p)
    p.add_argument("--no-glossary", action="store_true")
    p.set_defaults(fn=cmd_translate)

    p = sub.add_parser("manual", help="method C: build packets (--packets) or merge a pasted answer (--merge FILE)")
    _common(p)
    p.add_argument("--packets", action="store_true")
    p.add_argument("--merge")
    p.add_argument("--max-chars", type=int, default=7000)
    p.add_argument("--shape", action="store_true")
    p.set_defaults(fn=cmd_manual)

    p = sub.add_parser("export", help="file | texts | glossary | prompt")
    _common(p)
    p.add_argument("kind", choices=["file", "texts", "glossary", "prompt"])
    p.add_argument("--shape", action="store_true")
    p.set_defaults(fn=cmd_export)

    # ---- Studio commands
    p = sub.add_parser("detect", help="detect the game engine of a folder (read-only)")
    p.add_argument("folder")
    p.set_defaults(fn=cmd_detect)

    p = sub.add_parser("scan", help="scan a game folder for translatable resources (read-only)")
    p.add_argument("folder")
    p.set_defaults(fn=cmd_scan)

    p = sub.add_parser("tools", help="detect optional external tools (apktool, tesseract, ...)")
    p.add_argument("names", nargs="*")
    p.add_argument("--no-versions", action="store_true")
    p.set_defaults(fn=cmd_tools)

    p = sub.add_parser("fonts", help="inspect font files or a font folder (Persian coverage + license)")
    p.add_argument("paths", nargs="+")
    p.set_defaults(fn=cmd_fonts)

    p = sub.add_parser("persian", help="analyze Persian/RTL text (digits, Arabic chars, bidi, ...)")
    p.add_argument("text", nargs="?")
    p.add_argument("--file")
    p.add_argument("--target", default="fa")
    p.add_argument("--lines", action="store_true")
    p.set_defaults(fn=cmd_persian)

    p = sub.add_parser("apk", help="inspect/extract/validate Android APK resources (optional tools)")
    asp = p.add_subparsers(dest="apk_cmd", required=True)
    q = asp.add_parser("inspect"); q.add_argument("apk")
    q = asp.add_parser("extract"); q.add_argument("apk"); q.add_argument("--out", required=True); q.add_argument("--locale", action="append")
    q = asp.add_parser("decode"); q.add_argument("apk"); q.add_argument("--out", required=True)
    q = asp.add_parser("build"); q.add_argument("folder"); q.add_argument("--out", required=True)
    q = asp.add_parser("validate-xml"); q.add_argument("apk", help="translated Android XML file")
    q = asp.add_parser("zipalign"); q.add_argument("apk")
    q = asp.add_parser("signature"); q.add_argument("apk")
    q = asp.add_parser("metadata"); q.add_argument("apk")
    p.set_defaults(fn=cmd_apk)

    p = sub.add_parser("project", help="multi-file Studio projects (list/create/import/qa/translate/export/patch/tm)")
    p.add_argument("--root", help="projects root folder (default: workspace/projects)")
    psp = p.add_subparsers(dest="project_cmd", required=True)
    q = psp.add_parser("list"); q.add_argument("--archived", action="store_true")
    q = psp.add_parser("create"); q.add_argument("name"); q.add_argument("--game-name"); q.add_argument("--platform", default="windows")
    q.add_argument("--engine", default="unknown"); q.add_argument("--source-lang", default="auto")
    q.add_argument("--target-lang", default="fa"); q.add_argument("--profile", default="natural",
                                                                   choices=[x["id"] for x in profiles.list_profiles()]); q.add_argument("--notes")
    q = psp.add_parser("import"); q.add_argument("folder"); q.add_argument("--name"); q.add_argument("--game-name")
    q.add_argument("--platform", default="windows"); q.add_argument("--source-lang", default="auto")
    q.add_argument("--target-lang", default="fa"); q.add_argument("--profile", default="natural",
                                                                   choices=[x["id"] for x in profiles.list_profiles()])
    q.add_argument("--limit", type=int, default=200)
    q = psp.add_parser("info"); q.add_argument("project")
    q = psp.add_parser("qa"); q.add_argument("project"); q.add_argument("--fix", action="store_true")
    q = psp.add_parser("translate"); q.add_argument("project"); q.add_argument("--backend", choices=["ollama", "llamacpp", "openai", "argos", "mock"])
    q.add_argument("--model"); q.add_argument("--profile", choices=[x["id"] for x in profiles.list_profiles()])
    q.add_argument("--batch", type=int); q.add_argument("--workdir", default=".homitranslate"); q.add_argument("--tm", action="store_true")
    q = psp.add_parser("export"); q.add_argument("project"); q.add_argument("--out", default="out"); q.add_argument("--shape", action="store_true"); q.add_argument("--all", action="store_true")
    q = psp.add_parser("patch"); q.add_argument("project"); q.add_argument("--out", required=True); q.add_argument("--shape", action="store_true"); q.add_argument("--note")
    q = psp.add_parser("tm"); q.add_argument("project"); q.add_argument("--approved", action="store_true"); q.add_argument("--stats-only", action="store_true")
    q = psp.add_parser("backup"); q.add_argument("project")
    q = psp.add_parser("delete"); q.add_argument("project"); q.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_project)

    p = sub.add_parser("tm", help="translation memory tools (--project ID for a project's TM)")
    p.add_argument("--project"); p.add_argument("--root")
    tsp = p.add_subparsers(dest="tm_cmd", required=True)
    tsp.add_parser("stats")
    q = tsp.add_parser("search"); q.add_argument("query"); q.add_argument("--lang", default="fa")
    q = tsp.add_parser("export"); q.add_argument("--out", required=True)
    q = tsp.add_parser("import"); q.add_argument("out"); q.add_argument("--lang", default="fa"); q.add_argument("--approve", action="store_true")
    q = tsp.add_parser("add"); q.add_argument("query"); q.add_argument("translation"); q.add_argument("--lang", default="fa"); q.add_argument("--approve", action="store_true")
    p.set_defaults(fn=cmd_tm)

    a = ap.parse_args(argv)
    if not a.cmd:
        a = ap.parse_args(["serve"])
    return a.fn(a, config.load()) or 0
