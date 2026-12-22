"""Tests for Studio tools: fonts, providers/backends, config, tools, OCR, Android, patches, CLI."""
import contextlib
import io
import json
import struct
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from htcore import (android, backends, cli, config, engine, engines, export, fonts, formats, ocr,
                    patch, persian, profiles, providers, tools)
from htcore.projects import ProjectStore
from htcore.tm import TranslationMemory

ROOT = Path(__file__).resolve().parent.parent

ANDROID_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">My Game</string>
    <string name="skip_me" translatable="false">Player_ID</string>
    <string name="welcome">Welcome, <b>%1$s</b>! You have %2$d coins &amp; more.</string>
    <string-array name="planets">
        <item>Mercury</item>
        <item>Venus</item>
    </string-array>
    <plurals name="songs">
        <item quantity="one">%d song</item>
        <item quantity="other">%d songs</item>
    </plurals>
</resources>
"""

RPG_SYSTEM = {"gameTitle": "My Game", "currencyUnit": "Gold",
              "terms": {"basic": ["Level", "Lv"], "commands": ["Fight", "Run"]}}


# ---------------------------------------------------------------- synthetic TTF builder
def _pad4(b):
    return b + b"\0" * ((4 - len(b) % 4) % 4)


def _name_table(entries):
    records, strings = b"", b""
    for nid, text in entries.items():
        raw = text.encode("utf-16-be")
        records += struct.pack(">6H", 3, 1, 0x409, nid, len(raw), len(strings))
        strings += raw
    return struct.pack(">3H", 0, len(entries), 6 + len(records)) + records + strings


def _cmap_fmt4(mapping):
    segs = sorted(mapping.items()) + [(0xFFFF, 0)]
    n = len(segs)
    ends = [cp for cp, _ in segs]
    starts = [cp for cp, _ in segs]
    deltas = []
    for cp, gid in segs:
        d = (gid - cp) & 0xFFFF
        deltas.append(d - 0x10000 if d >= 0x8000 else d)
    length = 16 + 8 * n
    sub = struct.pack(">7H", 4, length, 0, n * 2, 0, 0, 0)
    sub += struct.pack(">%dH" % n, *ends) + struct.pack(">H", 0)
    sub += struct.pack(">%dH" % n, *starts)
    sub += struct.pack(">%dh" % n, *deltas)
    sub += struct.pack(">%dH" % n, *([0] * n))
    return struct.pack(">HHHHI", 0, 1, 3, 1, 12) + sub


def _gsub():
    header = struct.pack(">IHHH", 0x00010000, 10, 22, 34)
    scripts = struct.pack(">H4sH", 1, b"arab", 8) + struct.pack(">HH", 4, 0)
    features = struct.pack(">H4sH", 1, b"init", 8) + struct.pack(">HH", 0, 0)
    lookups = struct.pack(">H", 0)
    return header + scripts + features + lookups


def _sfnt(tables):
    tags = sorted(tables)
    n = len(tags)
    sel = n.bit_length() - 1
    search_range = (2 ** sel) * 16
    header = struct.pack(">IHHHH", 0x00010000, n, search_range, sel, n * 16 - search_range)
    off = 12 + 16 * n
    dirs, blobs = b"", b""
    for tag in tags:
        data = tables[tag]
        dirs += struct.pack(">4sIII", tag.encode("ascii"), 0, off, len(data))
        blobs += _pad4(data)
        off += len(_pad4(data))
    return header + dirs + blobs


def make_font(chars="", family="Test Persian", license_text="OFL 1.1", fs_type=0, gsub=True):
    mapping = {ord(c): i + 1 for i, c in enumerate(chars)}
    if not mapping:
        mapping = {ord("A"): 1}
    head = bytearray(54)
    struct.pack_into(">IIIIHH", head, 0, 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0, 1000)
    maxp = struct.pack(">IH", 0x00005000, len(mapping) + 1)
    os2 = bytearray(96)
    struct.pack_into(">H", os2, 0, 4)
    struct.pack_into(">HHH", os2, 4, 400, 5, fs_type)
    os2[58:62] = b"TEST"
    entries = {1: family, 2: "Regular", 4: family + " Regular", 5: "Version 1.000", 6: "TestFont-Regular"}
    if license_text:
        entries[13] = license_text
        entries[14] = "https://example.org/license"
    tables = {"head": bytes(head), "maxp": maxp, "OS/2": bytes(os2), "name": _name_table(entries),
              "cmap": _cmap_fmt4(mapping)}
    if gsub:
        tables["GSUB"] = _gsub()
    return _sfnt(tables)


class FontTests(unittest.TestCase):
    def test_persian_coverage_license_and_shaping(self):
        chars = "".join(fonts.PERSIAN_REQUIRED)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            p = Path(t) / "good.ttf"
            p.write_bytes(make_font(chars=chars, family="Vazir Test"))
            info = fonts.font_info(p)
            self.assertEqual(info["family"], "Vazir Test")
            self.assertEqual(info["format"], "ttf")
            self.assertEqual(info["subfamily"], "Regular")
            self.assertEqual(info["version"], "Version 1.000")
            self.assertIn("OFL", info["license"])
            self.assertEqual(info["license_url"], "https://example.org/license")
            self.assertEqual(info["weight_class"], 400)
            self.assertEqual(info["weight"], "Regular")
            self.assertEqual(info["embedding"], "installable")
            self.assertTrue(info["persian"]["ok"])
            self.assertEqual(info["persian"]["missing"], [])
            self.assertEqual(info["persian"]["percent"], 100.0)
            self.assertTrue(info["arabic_shaping"])
            self.assertIn("arab", info["scripts"])
            self.assertIn("init", info["features"])
            self.assertNotIn("No license metadata", " ".join(info["warnings"]))

    def test_missing_glyphs_restricted_embedding_and_warnings(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            p = Path(t) / "partial.otf"
            p.write_bytes(make_font(chars="ابپ", family="Partial", license_text="", fs_type=0x0002, gsub=False))
            info = fonts.font_info(p)
            self.assertFalse(info["persian"]["ok"])
            self.assertIn("ت", info["persian"]["missing"])
            self.assertLess(info["persian"]["percent"], 50)
            self.assertFalse(info["arabic_shaping"])
            self.assertEqual(info["embedding"], "restricted")
            joined = " ".join(info["warnings"])
            self.assertIn("license metadata", joined)
            self.assertIn("restricted", joined)
            self.assertIn("GSUB", joined)
            self.assertIn("Persian characters", joined)
            # scan folder
            scan = fonts.scan_fonts(t)
            self.assertEqual(scan["count"], 1)
            self.assertEqual(scan["fonts"][0]["rel_path"], "partial.otf")

    def test_invalid_and_woff_fonts(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            bad = Path(t) / "bad.ttf"
            bad.write_bytes(b"not a font")
            with self.assertRaises(fonts.FontError):
                fonts.font_info(bad)
            woff = Path(t) / "x.woff"
            woff.write_bytes(b"wOFF" + b"\0" * 40)
            with self.assertRaises(fonts.FontError) as cm:
                fonts.font_info(woff)
            self.assertIn("WOFF", str(cm.exception))
            with self.assertRaises(fonts.FontError):
                fonts.font_info(Path(t) / "missing.ttf")


# ---------------------------------------------------------------- config & providers
class ConfigTests(unittest.TestCase):
    def test_defaults_atomic_save_and_secret_redaction(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            path = Path(t) / "config.json"
            cfg = config.load(path)
            self.assertEqual(cfg["profile"], "natural")
            self.assertEqual(cfg["llamacpp"]["base_url"], "http://127.0.0.1:8080/v1")
            self.assertIn("studio", cfg)
            cfg["openai"]["api_key"] = "sk-secret-123"
            cfg["llamacpp"]["api_key"] = "local-secret"
            cfg["custom_unknown"] = {"keep": True}
            config.save(cfg, path)
            loaded = config.load(path)
            self.assertEqual(loaded["openai"]["api_key"], "sk-secret-123")
            self.assertTrue(loaded["custom_unknown"]["keep"])
            pub = config.public(loaded)
            self.assertEqual(pub["openai"]["api_key"], "")
            self.assertEqual(pub["llamacpp"]["api_key"], "")
            self.assertTrue(pub["openai"]["has_key"])
            self.assertTrue(pub["llamacpp"]["has_key"])
            self.assertNotIn("sk-secret-123", json.dumps(pub))
            # browser update without key keeps the saved secret
            config.update(loaded, {"openai": {"model": "new-model", "api_key": "", "has_key": True},
                                   "llamacpp": {"api_key": ""}}, path=path)
            again = config.load(path)
            self.assertEqual(again["openai"]["api_key"], "sk-secret-123")
            self.assertEqual(again["openai"]["model"], "new-model")
            self.assertEqual(again["llamacpp"]["api_key"], "local-secret")
            # old-style config files still load
            old = Path(t) / "old.json"
            old.write_text(json.dumps({"backend": "ollama", "target": "fa", "batch": 10,
                                       "ollama": {"url": "http://127.0.0.1:11434", "model": "gemma3:12b"}}),
                           encoding="utf-8")
            o = config.load(old)
            self.assertEqual(o["ollama"]["model"], "gemma3:12b")
            self.assertEqual(o["profile"], "natural")

    def test_frozen_paths_use_exe_folder_and_bundle(self):
        exe = Path(tempfile.gettempdir()) / "HomiTranslate" / "HomiTranslate.exe"
        mei = exe.parent / "mei"
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "_MEIPASS", str(mei), create=True), \
                mock.patch.object(sys, "executable", str(exe)):
            self.assertTrue(config.is_frozen())
            self.assertEqual(config.app_dir(), exe.resolve().parent)
            self.assertEqual(config.bundle_dir(), mei)
        with mock.patch.object(sys, "frozen", False, create=True):
            self.assertFalse(config.is_frozen())
            self.assertEqual(config.app_dir(), ROOT)
            self.assertEqual(config.bundle_dir(), ROOT)
        with mock.patch.object(config, "APP_DIR", exe.parent):
            ws = config.workspace({"studio": {"workspace": ".homitranslate"}})
            self.assertEqual(ws, exe.parent / ".homitranslate")
            abs_ws = Path(tempfile.gettempdir()) / "abs-ws"
            self.assertEqual(config.workspace({"studio": {"workspace": str(abs_ws)}}), abs_ws)


class StubHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _payload(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def do_GET(self):
        if self.path == "/api/tags":
            return self._json(200, {"models": [{"name": "gemma3:4b", "size": 100, "details": {"family": "gemma"}},
                                               {"name": "qwen2.5:7b", "size": 200, "details": {"family": "qwen2"}}]})
        if self.path == "/v1/models":
            if self.headers.get("Authorization") and self.headers.get("Authorization") != "Bearer test-key":
                return self._json(401, {"error": "bad key"})
            return self._json(200, {"data": [{"id": "local-a"}, {"id": "local-b"}]})
        return self._json(404, {"error": "not found"})

    def do_POST(self):
        body = self._payload()
        model = body.get("model")
        if self.path == "/api/chat":
            if model == "boom":
                return self._json(400, {"error": "boom model is broken"})
            if model == "badformat":
                return self._json(200, {"message": {"content": "I cannot answer JSON"}})
            return self._json(200, {"message": {"content": json.dumps({"items": [{"id": 1, "t": "سلام"}]})}})
        if self.path == "/v1/chat/completions":
            if self.headers.get("Authorization") == "Bearer wrong":
                return self._json(401, {"error": "bad key"})
            return self._json(200, {"choices": [{"message": {"content": json.dumps({"items": [{"id": 1, "t": "درود"}]})}}]})
        return self._json(404, {"error": "not found"})


class ProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def cfg(self):
        c = config.load(Path(tempfile.gettempdir()) / "no-such-config.json")
        c["ollama"]["url"] = "http://127.0.0.1:%d" % self.port
        c["ollama"]["model"] = "gemma3:4b"
        c["llamacpp"]["base_url"] = "http://127.0.0.1:%d/v1" % self.port
        c["llamacpp"]["model"] = "local-a"
        c["llamacpp"]["api_key"] = "test-key"
        c["openai"]["base_url"] = "http://127.0.0.1:%d/v1" % self.port
        c["openai"]["model"] = "remote-x"
        c["openai"]["api_key"] = "test-key"
        c["timeout"] = 5
        c["retries"] = 1
        return c

    def test_registry_and_profiles(self):
        ids = {p["id"] for p in providers.list_providers(self.cfg())}
        self.assertEqual(ids, {"ollama", "llamacpp", "openai", "argos", "manual", "mock"})
        meta = providers.get_provider("ollama")
        self.assertTrue(meta["offline"])
        self.assertFalse(providers.get_provider("openai")["offline"])
        self.assertTrue(providers.get_provider("llama_cpp")["offline"])
        self.assertTrue(providers.get_provider("manual")["manual"])
        listed = {p["id"]: p for p in providers.list_providers(self.cfg())}
        self.assertTrue(listed["ollama"]["active"])
        self.assertTrue(listed["ollama"]["configured"])
        self.assertIn("installed", listed["argos"])
        prof = profiles.resolve("concise")
        self.assertEqual(prof["id"], "concise")
        self.assertTrue(prof["prompt"])
        self.assertEqual(profiles.resolve("does-not-exist")["id"], "natural")
        self.assertEqual(len(profiles.list_profiles()), 5)
        with self.assertRaises(ValueError):
            providers.get_provider("nope")

    def test_model_discovery_and_connection_test(self):
        cfg = self.cfg()
        oll = providers.list_models(cfg, "ollama")
        self.assertEqual([m["id"] for m in oll], ["gemma3:4b", "qwen2.5:7b"])
        ll = providers.list_models(cfg, "llamacpp")
        self.assertEqual([m["id"] for m in ll], ["local-a", "local-b"])
        oa = providers.list_models(cfg, "openai")
        self.assertEqual([m["id"] for m in oa], ["local-a", "local-b"])
        self.assertEqual(providers.list_models(cfg, "mock"), [])
        good = providers.test_provider(cfg, "ollama")
        self.assertTrue(good["ok"], good)
        self.assertEqual(good["sample"], "سلام")
        self.assertEqual(good["provider"], "ollama")
        self.assertGreaterEqual(good["latency_ms"], 0)
        llm = providers.test_provider(cfg, "llamacpp")
        self.assertTrue(llm["ok"], llm)
        self.assertEqual(llm["sample"], "درود")
        oa_good = providers.test_provider(cfg, "openai")
        self.assertTrue(oa_good["ok"], oa_good)
        mock = providers.test_provider(cfg, "mock")
        self.assertTrue(mock["ok"])
        self.assertIn("Hello", mock["sample"])
        # misconfigured or broken providers return ok=False, never raise
        bad = dict(cfg)
        bad["ollama"] = dict(cfg["ollama"], model="boom")
        r = providers.test_provider(bad, "ollama")
        self.assertFalse(r["ok"])
        self.assertIn("400", r["error"])
        bad2 = dict(cfg)
        bad2["ollama"] = dict(cfg["ollama"], model="badformat")
        r2 = providers.test_provider(bad2, "ollama")
        self.assertFalse(r2["ok"])
        self.assertIn("JSON", r2["error"])
        bad3 = dict(cfg)
        bad3["ollama"] = dict(cfg["ollama"], url="http://127.0.0.1:1")
        r3 = providers.test_provider(bad3, "ollama")
        self.assertFalse(r3["ok"])
        self.assertIn("error", r3)
        # key is not leaked in public config or errors
        bad4 = dict(cfg)
        bad4["openai"] = dict(cfg["openai"], api_key="wrong")
        r4 = providers.test_provider(bad4, "openai")
        self.assertFalse(r4["ok"])
        self.assertNotIn("wrong", json.dumps(r4))
        self.assertEqual(providers.model_for(cfg, "ollama"), "gemma3:4b")
        self.assertEqual(providers.model_for(cfg, "llamacpp"), "local-a")
        self.assertEqual(providers.model_for(cfg, "mock"), "mock")
        with self.assertRaises(ValueError):
            providers.get_provider("unknown")

    def test_backend_factory_retries_and_argos(self):
        cfg = self.cfg()
        self.assertIsInstance(backends.make_backend(dict(cfg, backend="ollama")), backends.Ollama)
        self.assertIsInstance(backends.make_backend(dict(cfg, backend="llamacpp")), backends.OpenAICompat)
        self.assertIsInstance(backends.make_backend(dict(cfg, backend="openai")), backends.OpenAICompat)
        self.assertIsInstance(backends.make_backend(dict(cfg, backend="mock")), backends.Mock)
        self.assertIsInstance(backends.make_backend(dict(cfg, backend="argos")), backends.Argos)
        # retry: transient errors are retried, 4xx are not
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise backends.BackendError("connection failed: temporary")
            return "ok"
        self.assertEqual(backends._retry(flaky, tries=3, delay=0.01), "ok")
        self.assertEqual(calls["n"], 3)
        calls2 = {"n": 0}

        def bad():
            calls2["n"] += 1
            raise backends.BackendError("HTTP 400: bad request")
        with self.assertRaises(backends.BackendError):
            backends._retry(bad, tries=3, delay=0.01)
        self.assertEqual(calls2["n"], 1)
        argos = backends.Argos(from_code="en", target="fa")
        if not argos.available():
            with self.assertRaises(backends.BackendError) as cm:
                argos.chat("s", "### LINES\n1| Hello")
            self.assertIn("Argos", str(cm.exception))
        else:
            self.assertTrue(argos.available())


# ---------------------------------------------------------------- external tools & OCR
class ToolTests(unittest.TestCase):
    def test_detection_missing_and_require(self):
        res = tools.detect(["definitely-not-a-real-tool-xyz"], versions=False)
        self.assertEqual(res, {})     # unknown names are ignored by detect()
        out = tools.detect(["tesseract"], versions=False)
        self.assertIn("tesseract", out)
        self.assertIn("installed", out["tesseract"])
        self.assertEqual(tools.which("definitely-missing-tool-xyz"), None)
        with self.assertRaises(ValueError) as cm:
            tools.require("apktool-not-here")
        self.assertIn("not installed", str(cm.exception))
        # a known tool that is missing has an install hint
        orig = tools.which
        try:
            tools.which = lambda name, extra=None: None
            d = tools.detect(["apktool"], versions=False)["apktool"]
            self.assertFalse(d["installed"])
            self.assertTrue(d["hint"])
            with self.assertRaises(ValueError):
                tools.require("apktool")
        finally:
            tools.which = orig
        self.assertTrue(tools.TOOLS["apktool"]["purpose"])
        self.assertTrue(all(t["optional"] for t in tools.detect(list(tools.TOOLS), versions=False).values()))

    def test_ocr_language_mapping_tsv_and_errors(self):
        self.assertEqual(ocr.lang_code("fa"), "fas")
        self.assertEqual(ocr.lang_code("en"), "eng")
        self.assertEqual(ocr.lang_code("xx"), "xx")
        tsv = "\n".join([
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext",
            "5\t1\t1\t1\t1\t1\t10\t20\t30\t12\t95.0\tHello",
            "5\t1\t1\t1\t1\t2\t50\t20\t30\t12\t85.0\tworld",
            "5\t1\t1\t1\t2\t1\t10\t40\t40\t12\t70.5\tSecond",
            "4\t1\t1\t1\t2\t0\t0\t0\t0\t0\t-1\t",
        ])
        lines, words = ocr.parse_tsv(tsv)
        self.assertEqual([l["text"] for l in lines], ["Hello world", "Second"])
        self.assertEqual(lines[0]["confidence"], 90.0)
        self.assertEqual(lines[1]["confidence"], 70.5)
        self.assertEqual(len(words), 3)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            bad = Path(t) / "image.txt"
            bad.write_text("x")
            with self.assertRaises(ValueError):
                ocr.recognize(bad)
            with self.assertRaises(ValueError):
                ocr.recognize(Path(t) / "missing.png")
            img = Path(t) / "shot.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 100)
            if not ocr.available():
                with self.assertRaises(ocr.OcrUnavailable):
                    ocr.recognize(img)
                with self.assertRaises(ocr.OcrUnavailable):
                    ocr.list_languages()
            else:
                self.assertTrue(ocr.available())
                self.assertIsInstance(ocr.list_languages(), list)


# ---------------------------------------------------------------- Android
def make_apk(path, extra=None):
    entries = {
        "AndroidManifest.xml": b"\x03\x00\x08\x00stub",
        "classes.dex": b"dex\n035\0",
        "resources.arsc": b"ARSC",
        "lib/arm64-v8a/libunity.so": b"\x7fELF",
        "lib/arm64-v8a/libil2cpp.so": b"\x7fELF",
        "res/values/strings.xml": ANDROID_XML.encode("utf-8"),
        "res/values-fa/strings.xml": ANDROID_XML.encode("utf-8"),
        "res/values-fr/strings.xml": ANDROID_XML.encode("utf-8"),
        "res/drawable/icon.png": b"\x89PNG",
        "assets/bin/Data/level0": b"\0\1\2binary",
        "assets/readme.txt": b"hello",
    }
    entries.update(extra or {})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)


class AndroidTests(unittest.TestCase):
    def test_scan_extract_and_engines(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            apk = Path(t) / "game.apk"
            make_apk(apk)
            rep = android.scan_apk(apk)
            self.assertEqual(rep["primary_engine"], "unity")
            self.assertTrue(rep["has_manifest"])
            self.assertTrue(rep["has_resources"])
            self.assertEqual(rep["dex_files"], 1)
            self.assertEqual(rep["abis"], ["arm64-v8a"])
            self.assertFalse(rep["engines"][0]["supported"])
            self.assertTrue(rep["supported_xml"])
            self.assertEqual(rep["locales"], ["default", "fa", "fr"])
            self.assertEqual(len(rep["xml_entries"]), 3)
            self.assertEqual(len(rep["sha256"]), 64)
            before = apk.read_bytes()
            out = android.extract_strings(apk, Path(t) / "extracted", locales=["default"])
            self.assertEqual(len(out["files"]), 1)
            self.assertEqual(out["files"][0]["path"], "res/values/strings.xml")
            self.assertEqual(out["files"][0]["strings"], 6)
            dest = Path(out["files"][0]["dest"])
            self.assertTrue(dest.is_file())
            self.assertIn("My Game", dest.read_text(encoding="utf-8"))
            self.assertEqual(apk.read_bytes(), before)
            out_fa = android.extract_strings(apk, Path(t) / "extracted2", locales=["fa"])
            self.assertEqual([f["path"] for f in out_fa["files"]], ["res/values-fa/strings.xml"])
            self.assertTrue((Path(t) / "extracted2" / "res" / "values-fa" / "strings.xml").is_file())
            # a zip with a traversal entry is refused
            evil = Path(t) / "evil.apk"
            with zipfile.ZipFile(evil, "w") as zf:
                zf.writestr("../escape.txt", "x")
            with self.assertRaises(ValueError):
                android.scan_apk(evil)
            # non-zip
            bad = Path(t) / "bad.apk"
            bad.write_bytes(b"not a zip")
            with self.assertRaises(ValueError):
                android.scan_apk(bad)
            with self.assertRaises(ValueError):
                android.scan_apk(Path(t) / "missing.apk")

    def test_engine_detection_variants(self):
        def eng(names):
            return android.detect_engines(names)[0]["engine"]
        self.assertEqual(eng(["lib/arm64-v8a/libil2cpp.so"]), "unity")
        self.assertEqual(eng(["lib/arm64-v8a/libUE4.so", "assets/main.pak"]), "unreal")
        self.assertEqual(eng(["lib/arm64-v8a/libgodot_android.so"]), "godot")
        self.assertEqual(eng(["assets/www/js/rpg_core.js", "assets/www/data/System.json"]), "rpgmaker-mv")
        self.assertEqual(eng(["AndroidManifest.xml", "resources.arsc"]), "generic-android")
        r = android.detect_engines(["assets/renpy/main.rpyc"])
        self.assertEqual(r[0]["engine"], "renpy")

    def test_xml_validation_and_source_comparison(self):
        ok = android.validate_resource_xml(ANDROID_XML.encode("utf-8"))
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["strings"], 5)
        dup = """<resources><string name="a">1</string><string name="a">2</string></resources>"""
        r = android.validate_resource_xml(dup.encode())
        self.assertFalse(r["ok"])
        self.assertIn("Duplicate", " ".join(r["errors"]))
        bad = android.validate_resource_xml(b"<resources><string name='a'>x</resources>")
        self.assertFalse(bad["ok"])
        plural = """<resources><plurals name="p"><item>one</item></plurals></resources>"""
        r2 = android.validate_resource_xml(plural.encode())
        self.assertFalse(r2["ok"])
        self.assertIn("quantity", " ".join(r2["errors"]).lower())
        # source comparison
        good_tr = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">بازی من</string>
    <string name="skip_me" translatable="false">Player_ID</string>
    <string name="welcome">خوش آمدی <b>%1$s</b>! %2$d سکه &amp; بیشتر</string>
    <string-array name="planets"><item>عطارد</item><item>زهره</item></string-array>
    <plurals name="songs"><item quantity="one">%d آهنگ</item><item quantity="other">%d آهنگ</item></plurals>
</resources>"""
        cmp_ok = android.validate_against_source(ANDROID_XML.encode(), good_tr.encode())
        self.assertTrue(cmp_ok["ok"], cmp_ok["errors"])
        changed = good_tr.replace("Player_ID", "Changed").replace("%1$s", "").replace('name="app_name"', 'name="renamed"')
        cmp_bad = android.validate_against_source(ANDROID_XML.encode(), changed.encode())
        self.assertFalse(cmp_bad["ok"])
        msg = " ".join(cmp_bad["errors"])
        self.assertIn("translatable", msg)
        self.assertIn("Missing resources", msg)
        self.assertIn("Codes/placeholders changed in welcome", msg)

    def test_tool_wrappers_missing_and_argv(self):
        orig_path, orig_run = android.tool_path, android._run
        try:
            android.tool_path = lambda name, extra_paths=None: None
            with self.assertRaises(android.AndroidToolError) as cm:
                android.apktool_decode("a.apk", "out")
            self.assertIn("not installed", str(cm.exception))
            with self.assertRaises(android.AndroidToolError):
                android.apktool_build("folder", "out.apk")
            with self.assertRaises(android.AndroidToolError):
                android.apk_metadata("a.apk")
            calls = []
            android.tool_path = lambda name, extra_paths=None: "C:/fake/" + name

            def fake_run(cmd, timeout=900, cwd=None):
                calls.append(list(cmd))
                if "badging" in cmd:
                    return {"ok": True, "stdout": "package: name='com.x.game' versionCode='7' versionName='1.2'\n"
                                                  "sdkVersion:'21'\ntargetSdkVersion:'33'\napplication-label:'Demo'\n"
                                                  "uses-permission: name='android.permission.INTERNET'\n", "stderr": ""}
                return {"ok": True, "stdout": "", "stderr": ""}
            android._run = fake_run
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
                res = android.apktool_decode("game.apk", Path(t) / "decoded")
                self.assertEqual(res["outdir"], str((Path(t) / "decoded").resolve()))
                self.assertIn("-s", calls[0])
                self.assertEqual(calls[0][-1], "game.apk")
                (Path(t) / "decoded").mkdir()
                android.apktool_build(Path(t) / "decoded", Path(t) / "out.apk")
                self.assertEqual(calls[-1][0], "C:/fake/apktool")
                self.assertIn("b", calls[-1])
                with self.assertRaises(ValueError):
                    android.apktool_build(Path(t) / "decoded", Path(t) / "decoded" / "x.apk")
                meta = android.apk_metadata("game.apk")
                self.assertEqual(meta["package"], "com.x.game")
                self.assertEqual(meta["version_name"], "1.2")
                self.assertEqual(meta["label"], "Demo")
                self.assertEqual(meta["permissions"], ["android.permission.INTERNET"])
        finally:
            android.tool_path, android._run = orig_path, orig_run


# ---------------------------------------------------------------- patch packages
class PatchTests(unittest.TestCase):
    def make_project(self, t):
        store = ProjectStore(Path(t) / "projects")
        src = Path(t) / "src"
        src.mkdir()
        (src / "strings.xml").write_text(ANDROID_XML, encoding="utf-8")
        (src / "System.json").write_text(json.dumps(RPG_SYSTEM, indent=2), encoding="utf-8")
        proj = store.create("Patch Game", game_name="Patch Game", platform="android", engine="unity",
                            target_lang="fa", profile="natural")
        self.xml_id = proj.add_file(src / "strings.xml", "res/values/strings.xml", "xml")
        self.json_id = proj.add_file(src / "System.json", "data/System.json", "rpgmaker")
        self.src = src
        return store, proj

    def test_build_inspect_apply_rollback_and_tamper(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            store, proj = self.make_project(t)
            try:
                first = proj.rows(file_id=self.xml_id, limit=1)[1][0]["id"]
                proj.set_tr([first], "بازي من", "approved")   # deliberately Arabic yeh, accepted as-is
                out = Path(t) / "patch.zip"
                built = patch.build_patch(proj, out, note="test patch")
                self.assertEqual(built, out)
                self.assertTrue(out.is_file())
                info = patch.inspect_patch(out)
                self.assertTrue(info["ok"], info["errors"])
                self.assertFalse(info["complete"])
                self.assertEqual(info["manifest"]["total_files"], 2)
                self.assertEqual(info["manifest"]["project"]["target_lang"], "fa")
                self.assertEqual(info["manifest"]["note"], "test patch")
                by_path = {f["path"]: f for f in info["files"]}
                self.assertIn("res/values/strings.xml", by_path)
                self.assertIn("data/System.json", by_path)
                self.assertTrue(by_path["res/values/strings.xml"]["ok"])
                self.assertFalse(by_path["res/values/strings.xml"]["complete"])
                # export record written
                exp = proj.one("SELECT * FROM exports WHERE kind='patch'")
                self.assertIsNotNone(exp)
                self.assertIn("sha256", json.loads(exp["manifest"]))
                # apply: existing files require explicit overwrite
                dest = Path(t) / "game"
                (dest / "res" / "values").mkdir(parents=True)
                original = ANDROID_XML.replace("My Game", "ORIGINAL").encode("utf-8")
                (dest / "res" / "values" / "strings.xml").write_bytes(original)
                with self.assertRaises(ValueError) as cm:
                    patch.apply_patch(out, dest)
                self.assertIn("already exists", str(cm.exception))
                self.assertEqual((dest / "res" / "values" / "strings.xml").read_bytes(), original)
                applied = patch.apply_patch(out, dest, allow_overwrite=True)
                self.assertEqual(len(applied["applied"]), 2)
                self.assertEqual(len(applied["backups"]), 2)
                existing = [b for b in applied["backups"] if b.get("backup")]
                self.assertEqual(len(existing), 1)
                new_xml = (dest / "res" / "values" / "strings.xml").read_text(encoding="utf-8")
                self.assertIn("بازي من", new_xml)
                self.assertIn("Player_ID", new_xml)
                self.assertNotIn("ORIGINAL", new_xml)
                self.assertTrue((dest / "data" / "System.json").is_file())
                bak = Path(existing[0]["backup"])
                self.assertTrue(bak.is_file())
                self.assertEqual(bak.read_bytes(), original)
                self.assertIn(".homitranslate", applied["backup_dir"].replace("\\", "/"))
                # source folder is untouched
                self.assertIn("My Game", (self.src / "strings.xml").read_text(encoding="utf-8"))
                # rollback restores the old file and removes the newly created one
                back = patch.rollback(dest, applied["backups"])
                self.assertEqual(back["restored"], 2)
                self.assertEqual((dest / "res" / "values" / "strings.xml").read_bytes(), original)
                self.assertFalse((dest / "data" / "System.json").exists())
                # applying to a clean folder needs no overwrite
                clean = Path(t) / "clean"
                clean.mkdir()
                res = patch.apply_patch(out, clean, make_backup=False)
                self.assertEqual(res["backup_dir"], None)
                self.assertEqual(len(res["applied"]), 2)
                self.assertTrue((clean / "data" / "System.json").is_file())
                # tampered archive is detected and refused
                tampered = Path(t) / "tampered.zip"
                with zipfile.ZipFile(out) as zin, zipfile.ZipFile(tampered, "w") as zout:
                    for item in zin.infolist():
                        data = zin.read(item.filename)
                        if item.filename.startswith("files/"):
                            data += b" "
                        zout.writestr(item, data)
                bad = patch.inspect_patch(tampered)
                self.assertFalse(bad["ok"])
                self.assertIn("hash mismatch", " ".join(bad["errors"]))
                with self.assertRaises(ValueError):
                    patch.apply_patch(tampered, clean)
                # unsafe manifest path
                unsafe = Path(t) / "unsafe.zip"
                with zipfile.ZipFile(unsafe, "w") as zf:
                    zf.writestr("manifest.json", json.dumps({
                        "format": "homitranslate-patch", "version": 1,
                        "files": [{"path": "../evil.txt", "package_path": "files/x", "sha256": "0", "size": 0}]}))
                    zf.writestr("files/x", "")
                ui = patch.inspect_patch(unsafe)
                self.assertFalse(ui["ok"])
                self.assertIn("unsafe path", " ".join(ui["errors"]))
                with self.assertRaises(ValueError):
                    patch.apply_patch(unsafe, clean)
                # not a patch / missing file
                plain = Path(t) / "plain.zip"
                with zipfile.ZipFile(plain, "w") as zf:
                    zf.writestr("a.txt", "x")
                with self.assertRaises(ValueError):
                    patch.inspect_patch(plain)
                with self.assertRaises(ValueError):
                    patch.inspect_patch(Path(t) / "nope.zip")
            finally:
                proj.close()


# ---------------------------------------------------------------- CLI smoke
class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(list(args))
        return rc, buf.getvalue()

    def test_cli_detect_tools_persian_fonts_and_project_flow(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            game = Path(t) / "game"
            (game / "www" / "js").mkdir(parents=True)
            (game / "www" / "data").mkdir(parents=True)
            (game / "www" / "js" / "rpg_core.js").write_text("// mv", encoding="utf-8")
            (game / "www" / "data" / "System.json").write_text(json.dumps(RPG_SYSTEM), encoding="utf-8")
            rc, out = self.run_cli("detect", str(game))
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["engine"], "rpgmaker-mv")
            rc, out = self.run_cli("tools", "apktool", "--no-versions")
            self.assertEqual(rc, 0)
            self.assertIn("apktool", json.loads(out))
            rc, out = self.run_cli("persian", "سلام دنيا 123")
            self.assertEqual(rc, 0)
            rep = json.loads(out)
            codes = {i["code"] for i in rep["issues"]}
            self.assertIn("arabic_yeh", codes)
            self.assertIn("latin_digits_in_fa", codes)
            self.assertTrue(rep["rtl"])
            fontp = Path(t) / "f.ttf"
            fontp.write_bytes(make_font(chars="".join(fonts.PERSIAN_REQUIRED)))
            rc, out = self.run_cli("fonts", str(fontp))
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(out)["persian"]["ok"])
            proj_root = Path(t) / "projects"
            rc, out = self.run_cli("project", "--root", str(proj_root), "import", str(game), "--name", "CLI Game")
            self.assertEqual(rc, 0)
            imp = json.loads(out)
            pid = imp["project"]["id"]
            self.assertEqual(imp["project"]["engine"], "rpgmaker-mv")
            self.assertEqual(imp["project"]["target_lang"], "fa")
            self.assertEqual(len(imp["imported"]), 1)
            self.assertEqual(imp["project"]["counts"]["total"], 6)
            rc, out = self.run_cli("project", "--root", str(proj_root), "list")
            ids = [p["id"] for p in json.loads(out)]
            self.assertIn(pid, ids)
            rc, out = self.run_cli("project", "--root", str(proj_root), "translate", pid, "--backend", "mock",
                                   "--workdir", str(Path(t) / "wd"))
            self.assertEqual(rc, 0)
            tr = json.loads(out)
            self.assertEqual(tr["stats"]["done"], 6)
            # glossary keys are technical? RPG system has no glossary entries, so all six lines translate.
            rc, out = self.run_cli("project", "--root", str(proj_root), "qa", pid)
            self.assertEqual(rc, 0)
            self.assertIn("summary", json.loads(out))
            rc, out = self.run_cli("project", "--root", str(proj_root), "export", pid, "--out", str(Path(t) / "out"), "--all")
            self.assertEqual(rc, 0)
            saved = json.loads(out)["saved"]
            self.assertTrue(any(p.endswith("System.json") for p in saved))
            self.assertTrue(any(p.endswith("qa.json") for p in saved))
            rc, out = self.run_cli("project", "--root", str(proj_root), "patch", pid, "--out", str(Path(t) / "p.zip"))
            self.assertEqual(rc, 0)
            pinfo = json.loads(out)
            self.assertEqual(pinfo["info"]["manifest"]["total_files"], 1)
            rc, out = self.run_cli("project", "--root", str(proj_root), "tm", pid)
            self.assertEqual(rc, 0)
            self.assertGreaterEqual(json.loads(out)["added"], 1)
            # delete without --yes is refused
            rc, out = self.run_cli("project", "--root", str(proj_root), "delete", pid)
            self.assertEqual(rc, 1)
            self.assertIn("Refusing", out)


if __name__ == "__main__":
    unittest.main()
