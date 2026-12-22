# Feature matrix (honest status)

Status labels used across the project:

- **Implemented and tested** — code exists and automated tests pass against it.
- **Implemented but unverified** — code exists and tests pass with mocks/offline fixtures, but it has
  not been validated against real models, real games or real external tools in this milestone.
- **In progress** — partially implemented; not ready for general use.
- **Planned** — designed/roadmapped, not implemented.
- **Blocked** — cannot proceed without an external decision/dependency.
- **Unsupported** — intentionally not supported (with reason).

Last updated: 2026-12-22, version 0.2.0, branch `feat/studio-v2`.

## File formats

| Format | Extensions | Status | Notes |
|--------|------------|--------|-------|
| Plain text (line by line) | `.txt` | Implemented and tested | Each non-empty line is a segment; original line endings preserved on export. |
| CSV / TSV | `.csv`, `.tsv` | Implemented and tested | Source/target column selection; header handling. |
| gettext PO/POT | `.po`, `.pot` | Implemented and tested | msgid/msgstr round trip; `msgfmt` optional for validation. |
| key=value | `.ini`, `.kv`, `.properties`, `.lang`, `.cfg` | Implemented and tested | XUnity.AutoTranslator style dumps; comments preserved. |
| JSON (nested strings) | `.json` | Implemented and tested | Only string values are translated; structure preserved. |
| RPG Maker MV/MZ data | `.json` | Implemented and tested | Whitelisted display fields + Show Text/Show Choices commands only. |
| Android string resources | `res/values*/strings.xml` | Implemented and tested | Round trip for plain-text XML; rejects non-string-resource XML. |
| Ren'Py translation files | `game/tl/<lang>/*.rpy` | Implemented and tested | Only quoted `old`/`new` strings are changed. |
| Unity AssetBundle / assets | binary | Planned | Not edited directly; use XUnity.AutoTranslator dumps or external tools. |
| Unreal `.locres` / `.pak` | binary | Planned | Not edited directly in this milestone. |
| Godot `.pck` / binary `.translation` | binary | Planned | CSV/PO workflows work; binary extraction not implemented. |
| WOFF / WOFF2 fonts | `.woff`, `.woff2` | Unsupported | Font studio supports TTF/OTF/TTC only. |

## Game engines and platforms

| Capability | Status | Notes |
|------------|--------|-------|
| Engine detection from folder layout (Ren'Py, Unity, Unreal, Godot, RPG Maker, Android, gettext) | Implemented and tested | Read-only heuristics with confidence values. |
| Read-only folder scan for translatable resources | Implemented and tested | Skips binaries and huge files. |
| Windows game folders (text resources) | Implemented and tested | Only text files are copied/imported; originals untouched. |
| Android APK inspection (read-only) | Implemented and tested | Lists entries, ABIs, engines, XML resources, limitations. |
| APK plain-text `strings.xml` extraction | Implemented and tested | Extracts `res/values*/strings.xml` only. |
| APK decode/rebuild with `apktool` | Implemented but unverified | Wrappers exist and are unit-tested with fake tools; not validated on real APKs. Requires optional `apktool` + Java. |
| APK signing/alignment (`apksigner`, `zipalign`) | Implemented but unverified | Optional external tools; not validated on a real device. |
| Compiled/binary APK resources without `apktool` | Unsupported | Clearly reported in the UI. |
| DRM/anti-cheat bypass or binary patching | Unsupported | Out of scope by policy. |

## Translation providers

| Provider | Status | Notes |
|----------|--------|-------|
| Ollama (local HTTP) | Implemented but unverified | Registry, model listing, test, batching, retries tested against stub servers; not evaluated on real models/games. |
| llama.cpp / OpenAI-compatible local server | Implemented but unverified | Same as above. |
| OpenAI-compatible remote API (DeepSeek, OpenRouter, Gemini, ...) | Implemented but unverified | User-configured endpoint; UI warns text leaves the device. Keys stored locally only. |
| Argos Translate (optional package) | Implemented but unverified | Detected if installed; not bundled; not evaluated on real games. |
| Manual packets (no model) | Implemented and tested | Build numbered prompts, copy, paste answers, merge with validation. |
| Mock (demo/tests) | Implemented and tested | Deterministic fake translator used by tests. |

## Studio features

| Feature | Status | Notes |
|---------|--------|-------|
| Local web UI on `127.0.0.1` (RTL-first Persian, English, dark/light) | Implemented and tested | Smoke-tested in Chromium; 77 automated tests include server/API. |
| Dashboard, projects list, project shell with tabs | Implemented and tested | Real screenshots in `docs/screenshots/`. |
| Project create/edit/archive/duplicate/delete-with-backup/backup/restore | Implemented and tested | Restore creates a new project; original untouched. |
| Import game folder / files / APK / add file | Implemented and tested | Folder import copies only supported text resources. |
| Translation editor (filters, search, pagination, bulk status, reset, notes, placeholders, QA issues, TM suggestions) | Implemented and tested | API tested; UI smoke-tested. |
| Retranslate single line | Implemented and tested | Uses active provider; keeps previous translation if model returns nothing. |
| Background jobs with pause/resume/cancel | Implemented and tested | Cooperative `JobManager`, max 1 running. |
| Translation memory (exact/fuzzy search, approve, add, delete, CSV import/export, record from project) | Implemented and tested | Per-project `tm.db`. |
| Glossary (7 kinds, case sensitivity, notes, CSV import/export, candidate extraction, AI translate empty terms) | Implemented and tested | AI glossary translation uses active provider (unverified with real models). |
| QA center (placeholders, markup, empty/untranslated, forbidden/glossary terms, Persian rules, duplicate conflicts) | Implemented and tested | Deterministic, offline; severities and auto-fix. |
| QA auto-fix with preview | Implemented and tested | Safe Persian fixes only; source files untouched. |
| Manual packets tab | Implemented and tested | Packet size limits, merge report. |
| Export (files, texts.csv, glossary.csv, qa.json, qa.csv, tm.csv, full) | Implemented and tested | Writes under project `exports/`; optional shaping. |
| Patch build `.htpatch.zip` | Implemented and tested | Manifest with SHA-256; verification. |
| Patch inspect/apply/rollback | Implemented and tested | Refuses overwrite by default; backups; rollback path validation. |
| Persian & RTL studio (check, line mode, auto-fix, direction runs) | Implemented and tested | Offline. |
| Font studio (coverage, shaping, embedding, license, scan folder) | Implemented and tested | Stdlib sfnt parser; synthetic fonts in tests. |
| OCR studio (Tesseract status, languages, detailed recognition, Persian analysis) | Implemented but unverified | Tesseract is optional and was not installed in the test environment; tested with fake tool output. |
| Tools status page (detect optional tools + versions) | Implemented and tested | Never installs anything. |
| Providers & settings page (test provider, list models, save config) | Implemented and tested | Secrets redacted; empty key keeps saved key. |
| Help page with honest feature status | Implemented and tested | Mirrors this matrix. |
| Author & products card (Help page, sidebar link) | Implemented and tested | Links open in a new tab; no external assets or scripts are loaded. |
| Standalone Windows exe (`HomiTranslate.exe`, one-file) | Implemented and tested | Unsigned PyInstaller build from `HomiTranslate.spec`; smoke-tested from a separate folder; config and workspace are stored beside the exe. No installer yet. |
| Legacy single-file CLI/API (`translate`, `manual`, `export`, `glossary`, ...) | Implemented and tested | Kept for compatibility. |

## CLI

| Command | Status | Notes |
|---------|--------|-------|
| `serve` | Implemented and tested | Starts Studio on `127.0.0.1:8765` (next free port if busy). |
| `project list/create/import/info/qa/translate/export/patch/tm/backup/delete` | Implemented and tested | Multi-file Studio projects from the terminal. |
| `tm stats/search/export/import/add` | Implemented and tested | Global or `--project` TM. |
| `detect`, `scan`, `tools`, `fonts`, `persian`, `apk` | Implemented and tested | Read-only analysis commands. |
| `analyze`, `recommend`, `pull`, `glossary`, `translate`, `manual`, `export` | Implemented and tested | Original single-file workflow. |

## Known gaps and next steps

- Real-model quality evaluation on actual games (translation quality, prompt tuning) — **not done**.
- Binary engine formats (Unity/Unreal/Godot) — **planned**.
- Real APK decode/rebuild/sign end-to-end test with `apktool` — **unverified**.
- Real Tesseract Persian OCR evaluation — **unverified**.
- Installer and code signing — **planned**; a one-file unsigned `HomiTranslate.exe` is available from Releases, and the app still runs from source with Python 3.9+.
- Multi-user/server mode — **unsupported** by design.
