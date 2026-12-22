"""Tests for the Studio foundation: safe paths, cache scopes, adapters, engine detection,
Persian toolkit, QA rules, translation memory, multi-file projects and the job queue."""
import csv
import hashlib
import io
import json
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from htcore import engine, engines, formats, jobs, pathsafe, persian, qa, tm as tm_mod
from htcore.projects import ProjectStore
from htcore.store import Cache, fingerprint

ROOT = Path(__file__).resolve().parent.parent


class PathSafeTests(unittest.TestCase):
    def test_atomic_write_and_backup(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a" / "b.txt"
            pathsafe.atomic_write_text(p, "first")
            self.assertEqual(p.read_text(encoding="utf-8"), "first")
            bak = pathsafe.backup_file(p, Path(t) / "bak")
            self.assertTrue(bak.is_file())
            self.assertEqual(bak.read_text(encoding="utf-8"), "first")
            pathsafe.atomic_write_text(p, "second")
            self.assertEqual(p.read_text(encoding="utf-8"), "second")
            self.assertEqual(bak.read_text(encoding="utf-8"), "first")

    def test_upload_name_and_limits(self):
        self.assertEqual(pathsafe.safe_upload_name("../../etc/passwd"), "passwd")
        self.assertEqual(pathsafe.safe_upload_name("C:\\x\\..\\evil.txt"), "evil.txt")
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "big.txt"
            p.write_bytes(b"x" * 100)
            with self.assertRaises(pathsafe.UnsafePath):
                pathsafe.read_limited(p, limit=10)
            self.assertTrue(pathsafe.safe_join(t, "sub", "f.txt").is_relative_to(Path(t).resolve()))
            with self.assertRaises(pathsafe.UnsafePath):
                pathsafe.safe_join(t, "..", "escape.txt")

    def _zip(self, path, entries):
        with zipfile.ZipFile(path, "w") as zf:
            for name, data in entries.items():
                zf.writestr(name, data)

    def test_zip_traversal_and_limits(self):
        with tempfile.TemporaryDirectory() as t:
            evil = Path(t) / "evil.zip"
            self._zip(evil, {"../outside.txt": "x"})
            with self.assertRaises(pathsafe.UnsafePath):
                pathsafe.safe_extract_zip(evil, Path(t) / "out1")
            self.assertFalse((Path(t) / "outside.txt").exists())
            absolute = Path(t) / "abs.zip"
            self._zip(absolute, {"/abs.txt": "x"})
            with self.assertRaises(pathsafe.UnsafePath):
                pathsafe.safe_extract_zip(absolute, Path(t) / "out2")
            bomb = Path(t) / "bomb.zip"
            self._zip(bomb, {"a.txt": "x" * 5000})
            with self.assertRaises(pathsafe.UnsafePath):
                pathsafe.safe_extract_zip(bomb, Path(t) / "out3", max_total=1000)
            good = Path(t) / "good.zip"
            self._zip(good, {"dir/a.txt": "ok", "b.txt": "ok2"})
            written = pathsafe.safe_extract_zip(good, Path(t) / "out4")
            self.assertEqual(len(written), 2)
            self.assertEqual((Path(t) / "out4" / "dir" / "a.txt").read_text(), "ok")

    def test_binary_detection(self):
        self.assertTrue(pathsafe.looks_binary(b"\x00\x01\x02abc"))
        self.assertFalse(pathsafe.looks_binary("سلام دنیا".encode("utf-8")))
        self.assertFalse(pathsafe.looks_binary(b""))


class CacheMigrationTests(unittest.TestCase):
    def test_old_cache_is_migrated_and_scopes_are_separate(self):
        with tempfile.TemporaryDirectory() as t:
            db = Path(t) / "cache.db"
            src = "Start Game"
            h = hashlib.sha1(src.encode("utf-8")).hexdigest()
            cx = sqlite3.connect(str(db))
            cx.execute("CREATE TABLE cache(h TEXT, lang TEXT, tr TEXT, PRIMARY KEY(h, lang))")
            cx.execute("INSERT INTO cache VALUES(?,?,?)", (h, "fa", "شروع بازی"))
            cx.commit()
            cx.close()
            c = Cache(db)
            self.assertEqual(c.get(src, "fa", "legacy"), "شروع بازی")
            self.assertIsNone(c.get(src, "fa", "ollama|gemma3:4b|natural|x"))
            c.put(src, "fa", "شروع", "ollama|gemma3:4b|natural|x", "ollama", "gemma3:4b")
            self.assertEqual(c.get(src, "fa", "ollama|gemma3:4b|natural|x"), "شروع")
            self.assertEqual(c.get(src, "fa", "legacy"), "شروع بازی")
            self.assertEqual(c.stats()["total"], 2)
            c.close()
            # reopening must not migrate again or lose data
            c2 = Cache(db)
            self.assertEqual(c2.get(src, "fa", "legacy"), "شروع بازی")
            c2.close()

    def test_fingerprint_is_stable(self):
        self.assertEqual(fingerprint(["a", 1]), fingerprint(["a", 1]))
        self.assertNotEqual(fingerprint(["a", 1]), fingerprint(["a", 2]))


ANDROID_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">My Game</string>
    <string name="skip_me" translatable="false">Player_ID</string>
    <string name="welcome">Welcome, <b>%1$s</b>! You have %2$d coins &amp; more.</string>
    <string name="hint">Use &lt;b&gt;tag&lt;/b&gt; &amp; go</string>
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

RPG_SYSTEM = {"gameTitle": "My Game", "currencyUnit": "Gold", "title1Name": "Title",
              "terms": {"basic": ["Level", "Lv"], "commands": ["Fight", "Run"]}}
RPG_ACTORS = [{"id": 1, "name": "Hero", "nickname": "", "profile": "A brave soul",
               "faceName": "Actor1", "characterName": "Hero", "note": "<hp:10>"}]
RPG_MAP = {"events": [{"id": 1, "name": "EV001", "pages": [{"list": [
    {"code": 401, "indent": 0, "parameters": ["Hello world"]},
    {"code": 102, "indent": 0, "parameters": [["Yes", "No"], 1, 0, 2, 0]},
    {"code": 402, "indent": 0, "parameters": [0, "Yes"]},
    {"code": 355, "indent": 0, "parameters": ["console.log('do not translate')"]},
    {"code": 0, "indent": 0, "parameters": []},
]}]}]}

RENPY_TL = '''# Ren'Py translation file
translate persian strings:

    # game/script.rpy:10
    old "Start Game"
    new ""

    old "Options"
    new ""

translate persian start_1:

    # e "Hello there"
    e "Hello there"

    # "Go back"
    "Go back"
'''


class FormatAdapterTests(unittest.TestCase):
    def test_android_xml_roundtrip(self):
        doc = formats.load("res/values/strings.xml", ANDROID_XML.encode("utf-8"), "xml")
        self.assertEqual(doc.entries[0], "My Game")
        self.assertTrue(any("Welcome" in e for e in doc.entries))
        self.assertIn("Use <b>tag</b> & go", doc.entries)
        self.assertNotIn("Player_ID", doc.entries)
        self.assertIn("Mercury", doc.entries)
        self.assertIn("%d songs", doc.entries)
        self.assertEqual(len(doc.entries), 7)
        trans = {i: "T%d" % i for i in range(len(doc.entries))}
        trans[0] = "بازی < من"
        trans[1] = "خوش آمدی <b>%1$s</b>! & بیشتر"
        trans[2] = "از <b>برچسب</b> & برو استفاده کن"
        out = doc.render(trans).decode("utf-8")
        import xml.etree.ElementTree as ET
        root = ET.fromstring(out.split("?>", 1)[1])
        strings = {el.get("name"): "".join(el.itertext()) for el in root if el.tag == "string"}
        self.assertEqual(strings["app_name"], "بازی < من")
        self.assertEqual(strings["skip_me"], "Player_ID")   # translatable=false preserved
        self.assertEqual(strings["welcome"], "خوش آمدی %1$s! & بیشتر")
        self.assertEqual(strings["hint"], "از برچسب & برو استفاده کن")
        self.assertIn("&lt;", out)          # a raw '<' that is not markup is escaped
        self.assertIn("<b>%1$s</b>", out)   # inline markup is kept as markup
        self.assertIn("&amp;", out)
        plurals = [el for el in root if el.tag == "plurals"]
        self.assertEqual(len(list(plurals[0])), 2)
        self.assertTrue(out.startswith("<?xml"))

    def test_android_xml_rejects_other_xml(self):
        with self.assertRaises(ValueError):
            formats.load("x.xml", b"<html><body>x</body></html>", "xml")
        with self.assertRaises(ValueError):
            formats.load("x.xml", b"<resources><string>unclosed</resources>", "xml")

    def test_rpgmaker_only_translates_display_text(self):
        with tempfile.TemporaryDirectory() as t:
            for name, data in (("System.json", RPG_SYSTEM), ("Actors.json", RPG_ACTORS), ("Map001.json", RPG_MAP)):
                p = Path(t) / name
                p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            sysdoc = formats.load(str(Path(t) / "System.json"), fmt="rpgmaker")
            self.assertEqual(sysdoc.entries, ["My Game", "Gold", "Level", "Lv", "Fight", "Run"])
            actdoc = formats.load(str(Path(t) / "Actors.json"), fmt="rpgmaker")
            self.assertEqual(actdoc.entries, ["Hero", "A brave soul"])
            mapdoc = formats.load(str(Path(t) / "Map001.json"), fmt="rpgmaker")
            self.assertEqual(mapdoc.entries, ["Hello world", "Yes", "No", "Yes"])
            rendered = json.loads(mapdoc.render({0: "سلام دنیا", 1: "بله", 2: "نه", 3: "بله"}).decode("utf-8"))
            cmds = rendered["events"][0]["pages"][0]["list"]
            self.assertEqual(cmds[0]["parameters"][0], "سلام دنیا")
            self.assertEqual(cmds[1]["parameters"][0], ["بله", "نه"])
            self.assertEqual(cmds[2]["parameters"][1], "بله")
            self.assertEqual(cmds[3]["parameters"][0], "console.log('do not translate')")
            self.assertEqual(rendered["events"][0]["name"], "EV001")   # editor id untouched
            rendered_actor = json.loads(actdoc.render({0: "قهرمان", 1: "دلیر"}).decode("utf-8"))
            self.assertEqual(rendered_actor[0]["faceName"], "Actor1")
            self.assertEqual(rendered_actor[0]["characterName"], "Hero")
            self.assertEqual(rendered_actor[0]["note"], "<hp:10>")

    def test_renpy_tl_only_changes_quoted_text(self):
        doc = formats.load("game/tl/persian/script.rpy", RENPY_TL.encode("utf-8"), "renpy")
        self.assertEqual(doc.entries, ["Start Game", "Options", "Hello there", "Go back"])
        out = doc.render({0: "شروع بازی", 1: "گزینه‌ها", 2: "سلام", 3: "بازگشت"}).decode("utf-8")
        self.assertIn('old "Start Game"', out)
        self.assertIn('new "شروع بازی"', out)
        self.assertIn('e "سلام"', out)
        self.assertIn('"بازگشت"', out)
        self.assertIn("# game/script.rpy:10", out)
        self.assertIn("translate persian start_1:", out)
        # a quote inside a translation is escaped again
        out2 = doc.render({0: 'Say "hi"', 1: "x", 2: "y", 3: "z"}).decode("utf-8")
        self.assertIn('new "Say \\"hi\\""', out2)

    def test_adapter_registry_describes_adapters(self):
        ids = {a["id"] for a in formats.describe_adapters()}
        self.assertTrue({"json", "rpgmaker", "csv", "po", "txt", "kv", "xml", "renpy"} <= ids)
        self.assertEqual(formats.detect_format("a.xml"), "xml")
        self.assertEqual(formats.detect_format("game/tl/fa/x.rpy"), "renpy")


class EngineDetectTests(unittest.TestCase):
    def _touch(self, root, rel, content="x"):
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def test_renpy(self):
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "game/script.rpy", 'label start:\n    e "Hi"\n')
            self._touch(t, "game/tl/persian/script.rpy", RENPY_TL)
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "renpy")
            self.assertEqual(r["confidence"], "high")
            self.assertIn("game/tl/persian/script.rpy", r["resources"])
            scan = engines.scan_folder(t)
            paths = [f["path"] for f in scan["files"]]
            self.assertIn("game/tl/persian/script.rpy", [p.replace("\\", "/") for p in paths])
            self.assertNotIn("game/script.rpy", [p.replace("\\", "/") for p in paths])
            skipped = {s["path"].replace("\\", "/"): s["reason"] for s in scan["skipped"]}
            self.assertIn("game/script.rpy", skipped)

    def test_rpgmaker_mv_and_mz(self):
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "www/js/rpg_core.js", "// mv")
            self._touch(t, "www/data/System.json", json.dumps(RPG_SYSTEM))
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "rpgmaker-mv")
            self.assertEqual(r["confidence"], "high")
            scan = engines.scan_folder(t)
            self.assertEqual(scan["files"][0]["format"], "rpgmaker")
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "js/rmmz_core.js", "// mz")
            self._touch(t, "data/System.json", json.dumps(RPG_SYSTEM))
            self.assertEqual(engines.detect_folder(t)["engine"], "rpgmaker-mz")
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "Game.rgss3a", "binary")
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "rpgmaker-legacy")
            self.assertFalse(r["supported"])

    def test_unity_godot_unreal(self):
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "MyGame_Data/globalgamemanagers", "binary")
            self._touch(t, "UnityPlayer.dll", "binary")
            self._touch(t, "MyGame_Data/StreamingAssets/lang_en.txt", "Hello\nWorld\n")
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "unity")
            self.assertIn("MyGame_Data/StreamingAssets/lang_en.txt", [p.replace("\\", "/") for p in r["resources"]])
            self.assertTrue(any("binary" in l.lower() or "asset" in l.lower() for l in r["limitations"]))
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "project.godot", "config_version=5")
            self._touch(t, "translations.csv", "keys,en\nHELLO,Hello\n")
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "godot")
            self.assertTrue(r["supported"])
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "MyGame/Content/Paks/pakchunk0-WindowsNoEditor.pak", "binary")
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "unreal")
            self.assertFalse(r["supported"])

    def test_unknown_folder_and_binary_skips(self):
        with tempfile.TemporaryDirectory() as t:
            self._touch(t, "notes.txt", "Hello\n")
            self._touch(t, "blob.bin", "\x00\x01binary")
            self._touch(t, "page.xml", "<html></html>")
            r = engines.detect_folder(t)
            self.assertEqual(r["engine"], "unknown")
            self.assertTrue(r["supported"])
            scan = engines.scan_folder(t)
            self.assertEqual([f["path"] for f in scan["files"]], ["notes.txt"])


class PersianTests(unittest.TestCase):
    def test_issues_and_autofix(self):
        s = "می روم به كتاب\nسلام  دنیا"
        rep = persian.report(s)
        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("arabic_kaf", codes)
        self.assertIn("zwnj_after_prefix", codes)
        self.assertIn("double_space", codes)
        fixed, applied = persian.autofix(s, {"arabic_kaf", "zwnj_after_prefix", "double_space"})
        self.assertIn("می\u200cروم", fixed)
        self.assertIn("کتاب", fixed)
        self.assertNotIn("  ", fixed)
        self.assertIn("zwnj_after_prefix", applied)

    def test_digits_and_direction(self):
        self.assertEqual(persian.to_persian_digits("Level 42"), "Level ۴۲")
        self.assertEqual(persian.to_latin_digits("۴۲"), "42")
        rep = persian.report("سلام {0} player")
        self.assertTrue(rep["rtl"] and rep["ltr"])
        self.assertIn("bidi_mixed", {i["code"] for i in rep["issues"]})
        self.assertTrue(any(r["dir"] == "R" for r in rep["runs"]))
        self.assertFalse(persian.has_persian("Hello world"))

    def test_arabic_yeh_kaf_and_punctuation(self):
        issues = {i["code"] for i in persian.find_issues("علي گفت, كجا؟")}
        self.assertIn("arabic_yeh", issues)
        self.assertIn("arabic_kaf", issues)
        self.assertIn("ascii_punctuation", issues)


class QaTests(unittest.TestCase):
    GLOSSARY = [
        {"term": "Hero", "tr": "قهرمان", "kind": "preferred", "case_sensitive": True},
        {"term": "Potion", "tr": "معجون", "kind": "forbidden", "case_sensitive": True},
    ]

    def codes(self, src, tr):
        return {f["code"] for f in qa.analyze_line({"id": 1, "src": src, "tr": tr, "status": "done"}, self.GLOSSARY)}

    def test_placeholder_and_markup_rules(self):
        self.assertIn("placeholder_missing", self.codes("Hello {0}", "سلام"))
        self.assertIn("placeholder_extra", self.codes("Hello", "سلام {0}"))
        self.assertIn("placeholder_order", self.codes("{0} and {1}", "{1} و {0}"))
        self.assertIn("markup_broken", self.codes("<b>Hi</b>", "<b>سلام"))
        self.assertIn("markup_changed", self.codes("<b>Hi</b>", "سلام"))
        self.assertNotIn("numbers_changed", self.codes("You have 3 apples", "۳ سیب داری"))
        self.assertIn("newline_changed", self.codes("a\\nb", "الف ب"))
        self.assertNotIn("placeholder_missing", self.codes("Hello {0}", "سلام {0}"))
        self.assertNotIn("numbers_changed", self.codes("You have 3 apples", "۳ سیب داری"))
        self.assertNotIn("placeholder_order", self.codes("{0} and {1}", "{0} و {1}"))

    def test_empty_untranslated_length_unicode(self):
        self.assertIn("empty", self.codes("Hello", ""))
        self.assertIn("untranslated", self.codes("Hello", "Hello"))
        self.assertIn("length_long", self.codes("Start the game now", "یک متن بسیار بسیار بسیار بسیار بسیار طولانی که در جعبه جا نمی‌شود"))
        self.assertIn("invalid_unicode", self.codes("Hi", "سلام\ufffd"))
        self.assertIn("control_char", self.codes("Hi", "سلام\x07"))

    def test_glossary_and_persian_rules(self):
        self.assertIn("glossary_missing", self.codes("Hero attacks", "جنگجو حمله می‌کند"))
        self.assertNotIn("glossary_missing", self.codes("Hero attacks", "قهرمان حمله می‌کند"))
        self.assertIn("glossary_forbidden", self.codes("Potion", "Potion معجون"))
        found = self.codes("Hi", "سلام علي كجا")
        self.assertIn("fa_arabic_yeh", found)
        self.assertIn("fa_arabic_kaf", found)

    def test_summary_and_fix_preview(self):
        rows = [{"id": 1, "src": "Hello", "tr": "سلام علي", "status": "done"},
                {"id": 2, "src": "Hello", "tr": "درود", "status": "done"}]
        rep = qa.analyze_lines(rows, [], "fa")
        self.assertIn("duplicate_conflict", rep["by_code"])
        preview = qa.fix_preview(rows, [{"line_id": 1, "code": "fa_arabic_yeh", "fixable": True}])
        self.assertEqual(len(preview), 1)
        self.assertEqual(preview[0]["after"], "سلام علی")
        self.assertEqual(rows[0]["tr"], "سلام علي")   # preview never mutates input


class TmTests(unittest.TestCase):
    def test_exact_fuzzy_and_approved_preference(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            m = tm_mod.TranslationMemory(Path(t) / "tm.db")
            try:
                self.assertIsNone(m.add("", "x", "fa"))
                a = m.add("Start Game", "شروع بازی", "fa", provider="ollama", model="gemma3:4b",
                          profile="natural", approved=False, file="a.json", line_id=3)
                self.assertIsNotNone(a)
                self.assertEqual(m.add("Start Game", "شروع بازی", "fa"), a)      # duplicate not added
                self.assertFalse(m.exact("Start  game", "fa")["approved"])
                m.add("Start  game", "آغاز بازی", "fa", approved=True, origin="manual")
                ex = m.exact("Start Game", "fa")
                self.assertTrue(ex["approved"])
                self.assertEqual(ex["tr"], "آغاز بازی")
                self.assertIsNone(ex["provider"])                 # approved entry came from a human
                self.assertEqual(m.get(a)["provider"], "ollama")
                self.assertEqual(m.get(a)["model"], "gemma3:4b")
                self.assertEqual(m.get(a)["file"], "a.json")
                self.assertEqual(m.add("Start Game", "شروع بازی", "fa", approved=True), a)
                self.assertTrue(m.get(a)["approved"])
                self.assertEqual(m.exact("Start Game", "de"), None)             # language isolated
                fz = m.fuzzy("Start the Game", "fa", min_ratio=0.5)
                self.assertTrue(fz)
                self.assertGreaterEqual(fz[0]["score"], 0.5)
                self.assertIn(fz[0]["kind"], ("fuzzy", "exact"))
                sug = m.suggestions("Start Game", "fa")
                self.assertEqual(sug[0]["kind"], "exact")
                self.assertTrue(sug[0]["approved"])
                self.assertEqual(m.stats()["total"], 2)
                self.assertEqual(m.stats()["approved"], 2)   # approving the duplicate approves both rows
            finally:
                m.close()

    def test_csv_import_export(self):
        with tempfile.TemporaryDirectory() as t:
            m = tm_mod.TranslationMemory(":memory:")
            m.add("Hello", "سلام", "fa", approved=True)
            out = m.export_csv(Path(t) / "tm.csv")
            text = out.read_text(encoding="utf-8")
            self.assertIn("Hello,سلام", text)
            m2 = tm_mod.TranslationMemory(":memory:")
            rep = m2.import_csv(out, tgt="fa")
            self.assertEqual(rep["added"], 1)
            self.assertEqual(m2.exact("Hello", "fa")["tr"], "سلام")
            with self.assertRaises(ValueError):
                bad = Path(t) / "bad.csv"; bad.write_text("x,y\n1,2\n", encoding="utf-8")
                m2.import_csv(bad, tgt="fa")


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.t = Path(self.tmp.name)
        self.store = ProjectStore(self.t / "projects")
        self.src = self.t / "src"
        self.src.mkdir()
        (self.src / "strings.xml").write_text(ANDROID_XML, encoding="utf-8")
        (self.src / "System.json").write_text(json.dumps(RPG_SYSTEM, indent=2), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def make(self):
        proj = self.store.create("My Game", game_name="My Game", platform="android", engine="unity",
                                 source_lang="en", target_lang="fa", profile="natural")
        self.xml_id = proj.add_file(self.src / "strings.xml", "res/values/strings.xml", "xml")
        self.json_id = proj.add_file(self.src / "System.json", "data/System.json", "rpgmaker")
        return proj

    def test_full_project_flow(self):
        proj = self.make()
        self.assertEqual(proj.meta("name"), "My Game")
        self.assertEqual(proj.meta("platform"), "android")
        self.assertEqual(len(proj.files()), 2)
        c = proj.counts()
        self.assertEqual(c["total"], 13)
        self.assertEqual(c["pending"], 13)
        # rows page + per-file filter
        total, rows = proj.rows(file_id=self.xml_id, limit=50)
        self.assertEqual(total, 7)
        self.assertEqual(rows[0]["file_path"], "res/values/strings.xml")
        self.assertIn("%1$s", " ".join(rows[1]["placeholders"]))
        self.assertIn("%2$d", " ".join(rows[1]["placeholders"]))
        # editing
        first = rows[0]["id"]
        proj.set_tr([first], "بازی من", "edited")
        self.assertEqual(proj.get(first)["status"], "edited")
        proj.set_status([first], "approved")
        self.assertEqual(proj.get(first)["status"], "approved")
        # glossary
        proj.glossary_set("Gold", "طلا")
        proj.glossary_set("Potion", "معجون", kind="forbidden")
        proj.glossary_set("Hero", "قهرمان", kind="character")
        self.assertEqual(proj.gl_dict(), {"Gold": "طلا"})
        rep = proj.glossary_import_csv("term,tr,kind\nLevel,سطح,ui\nRun,دویدن,preferred\n")
        self.assertEqual(rep["added"], 2)
        exp = proj.glossary_export_csv()
        self.assertIn("Gold,طلا,preferred", exp)
        # QA
        proj.set_tr([first], "بازي من", "done")      # Arabic yeh
        report = proj.run_qa()
        self.assertGreater(report["total"], 0)
        codes = {f["code"] for f in report["findings"]}
        self.assertIn("empty", codes)                 # other lines still pending
        fixed = proj.apply_qa_fixes(line_ids=[first])
        self.assertEqual(len(fixed), 1)
        self.assertEqual(proj.get(first)["tr"], "بازی من")
        self.assertEqual(proj.qa_findings(severity="warning"), sorted(proj.qa_findings(severity="warning"), key=lambda r: r["id"]))
        # export: rendered XML is valid and source is untouched
        before = (self.src / "strings.xml").read_bytes()
        dest = proj.export_file(self.xml_id, self.t / "out")
        self.assertIn("بازی من", dest.read_text(encoding="utf-8"))
        self.assertEqual((self.src / "strings.xml").read_bytes(), before)
        self.assertTrue(proj.progress() > 0)
        # TM recording only stores translated lines
        tm = self.store.tm(self.store.root.name and proj.folder.name)
        added = proj.record_tm(tm)
        self.assertGreaterEqual(added, 1)
        self.assertEqual(tm.exact("My Game", "fa")["approved"], False)
        proj.set_status([first], "approved")
        proj.record_tm(tm, approved_only=True)
        self.assertTrue(tm.exact("My Game", "fa")["approved"])
        tm.close()
        proj.close()

    def test_backup_restore_duplicate_archive_delete(self):
        proj = self.make()
        pid = proj.folder.name
        proj.set_tr([1], "بازی من", "approved")
        proj.close()
        bak = self.store.backup(pid)
        self.assertTrue(bak.is_file())
        restored = self.store.restore(bak, new_name="Restored Copy")
        self.assertEqual(restored.meta("name"), "Restored Copy")
        self.assertNotEqual(restored.folder.name, pid)
        self.assertEqual(restored.get(1)["tr"], "بازی من")
        restored.close()
        dup = self.store.duplicate(pid, "Duplicate")
        self.assertEqual(len(dup.files()), 2)
        self.assertEqual(dup.get(1)["tr"], "بازی من")
        dup.close()
        self.store.archive(pid)
        ids = [p["id"] for p in self.store.list()]
        self.assertNotIn(pid, ids)
        self.assertEqual(len([p for p in self.store.list(include_archived=True) if p["id"] == pid]), 1)
        removed = self.store.delete(pid)
        self.assertTrue(Path(removed).is_file())
        self.assertFalse((self.store.root / pid).exists())

    def test_engine_translates_multi_file_project_with_cache_scope(self):
        proj = self.make()
        target = "fa"
        scope = engine.cache_scope("ollama", "model-a", "natural", proj.gl_dict())
        cache = Cache(self.t / "cache.db")

        class Fake:
            def __init__(self):
                self.calls = 0

            def chat(self, system, user):
                self.calls += 1
                lines = user.split("### LINES")[-1]
                items = []
                import re
                for m in re.finditer(r"^(\d+)\| ?(.*)$", lines, re.M):
                    items.append({"id": int(m.group(1)), "t": "ترجمه " + m.group(2)})
                return json.dumps({"items": items}, ensure_ascii=False)

        fake = Fake()
        eng = engine.Engine(proj, fake, cache, target, batch=50, scope=scope, provider="ollama", model="model-a")
        stats = eng.run()
        self.assertEqual(proj.counts()["pending"], 0)
        self.assertEqual(stats["done"], 13)
        self.assertEqual(stats["calls"], 1)
        # same model + same glossary -> fully cached in a brand new project
        proj.close()
        proj2 = self.make_with_new_id()
        fake2 = Fake()
        eng2 = engine.Engine(proj2, fake2, cache, target, batch=50, scope=scope, provider="ollama", model="model-a")
        eng2.run()
        self.assertEqual(fake2.calls, 0)
        self.assertEqual(eng2.stats["cached"], 13)
        # a different model must NOT reuse the old translations
        proj3 = self.make_with_new_id()
        fake3 = Fake()
        scope_b = engine.cache_scope("ollama", "model-b", "natural", proj3.gl_dict())
        eng3 = engine.Engine(proj3, fake3, cache, target, batch=50, scope=scope_b, provider="ollama", model="model-b")
        eng3.run()
        self.assertEqual(fake3.calls, 1)
        proj2.close(); proj3.close(); cache.close()

    def make_with_new_id(self):
        proj = self.store.create("Second Copy", target_lang="fa")
        proj.add_file(self.src / "strings.xml", "res/values/strings.xml", "xml")
        proj.add_file(self.src / "System.json", "data/System.json", "rpgmaker")
        return proj


class JobTests(unittest.TestCase):
    def test_queue_priority_pause_resume_cancel(self):
        jm = jobs.JobManager(max_running=1)

        def first(job):
            job.total = 4
            for i in range(4):
                job.control.wait()
                if job.control.is_set():
                    raise jobs.Stopped()
                job.progress(done=i + 1, msg="step")
                time.sleep(0.01)
            return "first-done"

        def second(job):
            job.note("second ran")
            return "second-done"

        j1 = jm.start("translate", first, "First")
        j2 = jm.start("qa", second, "Second")
        self.assertEqual(j2["state"], "queued")
        for _ in range(300):
            s = jm.get(j1["id"])
            if s["state"] in ("done", "error", "stopped"):
                break
            time.sleep(0.01)
        self.assertEqual(jm.get(j1["id"])["state"], "done")
        self.assertEqual(jm.get(j1["id"])["result"], "first-done")
        for _ in range(300):
            if jm.get(j2["id"])["state"] == "done":
                break
            time.sleep(0.01)
        self.assertEqual(jm.get(j2["id"])["state"], "done")
        self.assertEqual(jm.get(j2["id"])["result"], "second-done")
        # cancel a running job
        started = threading.Event()

        def slow(job):
            started.set()
            for _ in range(1000):
                job.control.wait()
                if job.control.is_set():
                    raise jobs.Stopped()
                time.sleep(0.01)

        j3 = jm.start("slow", slow, "Slow")
        started.wait(2)
        jm.stop(j3["id"])
        for _ in range(200):
            if jm.get(j3["id"])["state"] == "stopped":
                break
            time.sleep(0.01)
        self.assertEqual(jm.get(j3["id"])["state"], "stopped")
        # error capture
        def boom(job):
            raise RuntimeError("nope")
        j4 = jm.start("bad", boom, "Bad")
        for _ in range(200):
            if jm.get(j4["id"])["state"] == "error":
                break
            time.sleep(0.01)
        self.assertEqual(jm.get(j4["id"])["state"], "error")
        self.assertIn("nope", jm.get(j4["id"])["error"])
        jm.clear_finished()
        self.assertEqual(jm.list(), [])
        with self.assertRaises(KeyError):
            jm.stop("missing")

    def test_pause_blocks_progress_until_resume(self):
        jm = jobs.JobManager(max_running=1)
        started = threading.Event()
        progress = []

        def work(job):
            started.set()
            for i in range(6):
                job.control.wait()
                progress.append(i)
                job.progress(done=i + 1)
                time.sleep(0.02)
            return "done"

        j = jm.start("w", work, "W")
        started.wait(2)
        jm.pause(j["id"])
        self.assertEqual(jm.get(j["id"])["state"], "paused")
        time.sleep(0.1)
        snap = len(progress)
        time.sleep(0.15)
        self.assertEqual(len(progress), snap)   # no progress while paused
        jm.resume(j["id"])
        for _ in range(200):
            if jm.get(j["id"])["state"] == "done":
                break
            time.sleep(0.01)
        self.assertEqual(jm.get(j["id"])["state"], "done")
        self.assertEqual(len(progress), 6)


if __name__ == "__main__":
    unittest.main()
