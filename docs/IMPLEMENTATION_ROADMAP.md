# Implementation roadmap

This roadmap tracks the evolution of HomiTranslate into **HomiTranslate Studio** on branch
`feat/studio-v2`. Milestones are incremental; each one keeps the legacy CLI/API working and adds
tests before moving on.

## Guiding constraints

- MIT license; Python 3 standard library only; no CDN/build step; local-only server.
- Never modify source game files; never bundle or auto-install external tools.
- No GPL/AGPL code linked; no DRM/anti-cheat bypass; no telemetry.
- Honest status reporting: "implemented and tested" vs "unverified" vs "planned".
- No push/merge/publish without explicit approval.

## Milestones

### M0 — Foundation and safety (done)

- Path safety helpers, atomic writes, zip-slip/zip-bomb guards.
- Config with secret redaction and workspace resolution.
- Cache scope migration (`legacy` scope preserved).
- Job manager with cooperative pause/resume/cancel.
- **Acceptance:** unit tests for path safety, cache migration, jobs. ✅

### M1 — Studio core and formats (done)

- `ProjectStore` / `StudioProject` with per-project SQLite, files, lines, glossary, QA, TM, exports,
  activity, backups, restore, duplicate, archive, delete-with-backup.
- New adapters: Android XML, Ren'Py `.rpy`, RPG Maker MV/MZ JSON; adapter metadata registry.
- Engine detection and read-only folder scan.
- Translation memory with exact/fuzzy search and CSV import/export.
- QA engine with severities, stable codes, auto-fix preview.
- Persian/RTL analysis and optional shaper.
- **Acceptance:** round-trip tests for every adapter; project flow tests; QA/TM/Persian tests. ✅

### M2 — Tools and Android (done, some unverified)

- Font studio (stdlib sfnt parser: coverage, shaping, embedding, license).
- OCR wrapper (optional Tesseract; status, languages, detailed TSV confidences).
- Android read-only APK inspection and plain-text `strings.xml` extraction; optional apktool/signing
  wrappers.
- Patch build/inspect/apply/rollback with SHA-256 manifest and backups.
- Provider registry, model listing, connection test, profiles.
- **Acceptance:** tests with synthetic fonts, APKs, patches, stub HTTP servers. ✅
- **Open:** real APK + apktool and real Tesseract runs are **unverified** (see progress doc).

### M3 — Studio server and UI (done)

- Local HTTP server with token auth, origin checks, CSP, body/upload limits, static asset whitelist.
- Studio API for projects, lines, QA, glossary, TM, manual packets, exports, patches, fonts, OCR,
  Persian, providers, tools, jobs.
- Single-page RTL-first UI split into `core.js`, `pages-home.js`, `pages-editor.js`, `pages-qa.js`,
  `pages-tools.js`, `pages-system.js`, `app.js`.
- Real-browser smoke test of all routes with zero console errors; real screenshots captured.
- **Acceptance:** 6 end-to-end server tests; full suite passing (84 tests after the exe/paths addition); UI route smoke test. ✅

### M4 — Documentation, community files, CI (done)

- `docs/OPEN_SOURCE_RESEARCH.md` (24 projects), `ARCHITECTURE.md`, `SECURITY_MODEL.md`,
  `FEATURE_MATRIX.md`, `IMPLEMENTATION_ROADMAP.md`, `IMPLEMENTATION_PROGRESS.md`.
- Bilingual README, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `CODE_OF_CONDUCT.md`.
- Issue/PR templates and a GitHub Actions CI workflow template at `docs/github-actions-ci.yml`
  (tests on Windows/Linux, Python 3.9 and 3.12, JS syntax and external-asset checks). It is not
  active yet: enabling it needs a push of `.github/workflows/ci.yml` with a token that has the
  `workflow` scope (`gh auth refresh -h github.com -s workflow`).
- Automated static UI smoke test (`tests/test_studio_ui.py`).
- Updated `config.example.json`.
- **Acceptance:** docs reviewed for honesty; CI workflow template is valid YAML; activation pending
  workflow-scoped GitHub auth. ⏳

### M5 — Real-world validation (next, planned)

- Evaluate translation quality with real local models (Ollama/llama.cpp) on sample games; tune
  prompts and batch sizes; document results honestly.
- End-to-end APK test with real `apktool` + signing on a test APK; document limitations.
- Real Tesseract Persian OCR evaluation and cleanup workflow.
- **Acceptance:** documented evaluation report with real outputs and known failure modes.

### M6 — Packaging and distribution (in progress)

- ✅ One-file Windows executable (`HomiTranslate.exe`) built with PyInstaller from
  `HomiTranslate.spec` (unsigned, no bundled models or tools); `Start-HomiTranslate.bat` for source.
- ✅ Run/troubleshooting guide (`docs/RUNNING_GUIDE.md`).
- ⏳ Optional installer and code signing (unsigned exe triggers SmartScreen).
- ⏳ First-run sample project; clean-machine test on a fresh Windows 10/11 VM.
- **Acceptance:** clean-machine test on Windows 10/11, both with the exe and with Python 3.9+.

### M7 — Binary engine formats (planned, research)

- Unity AssetBundle / Unreal `.locres`/`.pak` / Godot `.pck` extraction/injection.
- Requires careful format research and licensing review; no DRM/anti-cheat support.
- **Acceptance:** per-format round-trip tests and honest compatibility notes.

## Non-goals (permanent)

- Cloud account system, telemetry, ads, paid tiers.
- Bundling GPL/AGPL code or proprietary assets.
- DRM/anti-cheat bypass or online-game cheating.
- Multi-user server mode or exposing the UI beyond `127.0.0.1`.
