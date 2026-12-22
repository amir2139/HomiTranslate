# Changelog

All notable changes to HomiTranslate are documented here. The project follows a simple milestone
versioning scheme while Studio is under active development.

## [0.2.0] — 2026-12-22 (branch `feat/studio-v2`, unreleased)

HomiTranslate Studio milestone: multi-file projects, local Studio UI, QA/TM/glossary workflow,
Persian/font/OCR studios, Android inspection, patch tooling and documentation.

### Added

- **Studio core**: `ProjectStore`/`StudioProject` with per-project SQLite, files, lines, glossary,
  QA reports, exports, activity log, backups, restore, duplicate, archive and delete-with-backup.
- **Formats**: Android `strings.xml`, Ren'Py `.rpy` translation files, RPG Maker MV/MZ JSON, plus a
  format metadata registry (`verified`, `roundtrip`, `notes`).
- **Engine detection & read-only folder scan**: Ren'Py, Unity, Unreal, Godot, RPG Maker, Android,
  gettext.
- **Translation memory**: exact/fuzzy search, approval, CSV import/export.
- **QA engine**: deterministic checks for placeholders, markup, escaping, empty/untranslated lines,
  forbidden/required glossary terms, duplicate conflicts and Persian/RTL rules; severities and
  auto-fix preview/apply.
- **Persian & RTL**: analysis, normalization, safe fixes, bidi run report, optional shaper.
- **Font studio**: stdlib sfnt parser for coverage, Arabic shaping (`GSUB`), `OS/2 fsType`
  embedding and license metadata.
- **OCR studio**: optional Tesseract wrapper with status, languages and detailed word confidences.
- **Android**: read-only APK inspection, plain-text `strings.xml` extraction, optional
  apktool/signing wrappers, XML validation.
- **Patch tooling**: `.htpatch.zip` build/inspect/apply/rollback with SHA-256 manifest, overwrite
  protection and automatic backups.
- **Providers**: providers for Ollama, llama.cpp/OpenAI-compatible, OpenAI-compatible cloud, Argos,
  manual and mock; model listing, connection test, 5 style profiles.
- **Cooperative job manager** with pause/resume/cancel.
- **Studio local server** (`/api/studio/*`): per-process token, `X-HT` write header, Host/Origin
  checks, strict CSP and security headers, body/upload limits, static asset whitelist, legacy API
  preserved.
- **Studio UI** (`htcore/ui/`): RTL-first Persian/English single-page app with dark/light themes:
  dashboard, projects, project workspace (editor, TM, glossary, QA, manual packets, export/patch,
  info), Persian & RTL, font studio, OCR studio, patch tools, providers/settings, tools, help.
- **CLI**: `serve`, `project` (`list/create/import/info/qa/translate/export/patch/tm/backup/delete`),
  `tm`, `detect`, `scan`, `tools`, `fonts`, `persian`, `apk`.
- **Documentation**: `docs/OPEN_SOURCE_RESEARCH.md` (24 projects), `ARCHITECTURE.md`,
  `SECURITY_MODEL.md`, `FEATURE_MATRIX.md`, `IMPLEMENTATION_ROADMAP.md`,
  `IMPLEMENTATION_PROGRESS.md`, `RUNNING_GUIDE.md` (Windows run & troubleshooting),
  `AUTHOR.md` (author, sites and products), bilingual README, real screenshots in
  `docs/screenshots/`.
- **Author & products**: «سازنده و محصولات» card in the Help page with verified links to the
  author's site, project hub, GitHub, Telegram and products; sidebar footer link.
- **Windows packaging**: `HomiTranslate.spec`, `packaging/version_info.txt`, icon in
  `assets/HomiTranslate.ico`, `scripts/build_exe.ps1` (isolated build venv) producing the
  standalone one-file `dist/HomiTranslate.exe`; frozen-aware paths keep `config.local.json` and
  `.homitranslate` next to the exe while loading UI assets from the bundle.
- **Source launcher**: `Start-HomiTranslate.bat` (double-click, checks Python and working folder).
- **Community/CI**: `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `CODE_OF_CONDUCT.md`,
  issue/PR templates, GitHub Actions CI workflow template (`docs/github-actions-ci.yml`; enable by
  copying it to `.github/workflows/ci.yml` and pushing with a token that has the `workflow` scope).
- **Tests**: 84 automated tests (`tests/test_studio_core.py`, `tests/test_studio_tools.py`,
  `tests/test_studio_server.py`, `tests/test_studio_ui.py` plus legacy suites).

### Changed

- `serve` is the default command and starts the Studio UI.
- `config.example.json` documents profile, llama.cpp, studio and OCR settings.
- Cache rows carry a `scope`; existing databases are migrated in place to scope `legacy`.
- Engine accepts pause/stop hooks and cache scope; `htcore/__init__.py` version is `0.2.0`.
- Legacy `Project` API and CLI commands are preserved; `project translate` defaults to the
  configured backend and supports `--workdir`.

### Security

- API keys are redacted from all API responses; saving an empty key preserves the stored key.
- Zip extraction rejects zip-slip and enforces entry/size limits.
- Patch apply refuses to overwrite by default and validates rollback paths.

### Known limitations / unverified

- Real-model translation quality (Ollama, llama.cpp, cloud, Argos) has **not** been evaluated on
  real games yet; backends are tested against stub servers only.
- Real Tesseract OCR and real apktool decode/rebuild/sign flows are **unverified** (tested with
  fake tool output).
- Binary engine formats (Unity AssetBundle, Unreal `.locres`/`.pak`, Godot `.pck`) are not
  implemented.
- No installer or code-signed build yet; use the standalone one-file `HomiTranslate.exe` from
  Releases (unsigned) or run from source with Python 3.9+.

## [0.1.0] — earlier

- Initial single-file assistant: `analyze`, `recommend`, `pull`, `glossary`, `translate`, `manual`,
  `export`, local web wizard, SQLite cache/resume, `key=value`/JSON/CSV/PO/TXT formats, placeholder
  locking, manual packets, shaper, MIT license.
