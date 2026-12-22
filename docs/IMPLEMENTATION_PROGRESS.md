# Implementation progress

- **Date:** 2026-12-22
- **Version:** 0.2.0
- **Branch:** `feat/studio-v2` (based on `e869044`)
- **Test command:** `python -m unittest discover -s tests`
- **Test result:** **84 tests passed** (0 failures, 0 errors) in ~17 s
- **UI smoke test:** all 16 routes rendered in Chromium with **0 console errors**; real screenshots
  saved under `docs/screenshots/`.

## What is implemented

### Core library (`htcore/`)

- `pathsafe.py` — safe joins, atomic writes, zip extraction limits.
- `config.py` — defaults, atomic save, secret redaction, workspace path, frozen-exe aware
  `app_dir()`/`bundle_dir()` (user data beside the exe, read-only UI from `_MEIPASS`).
- `store.py` — legacy cache/project with in-place cache scope migration.
- `engine.py` — batching, prompts, placeholder protection, retries, cache scope, pause/stop.
- `backends.py` / `providers.py` / `profiles.py` — Ollama, llama.cpp/OpenAI-compatible, Argos,
  manual, mock; provider registry, model listing, connection test; 5 style profiles.
- `formats.py` — txt, csv/tsv, po/pot, kv, json, Android XML, Ren'Py tl, RPG Maker MV/MZ; metadata
  registry.
- `projects.py` — multi-file projects, lines, glossary, QA, TM recording, exports, backups,
  restore, duplicate, archive, delete-with-backup, activity log.
- `qa.py` — deterministic QA with severities, stable codes, auto-fix preview/apply.
- `tm.py` — exact/fuzzy search, approval, CSV import/export.
- `persian.py` / `shaper.py` — Persian/RTL analysis, normalization, safe fixes, optional shaping.
- `fonts.py` — stdlib sfnt parser: Persian coverage, GSUB shaping, OS/2 fsType, license metadata.
- `ocr.py` — optional Tesseract wrapper with detailed word confidences.
- `android.py` — read-only APK inspection, plain-text `strings.xml` extraction, optional
  apktool/signing wrappers, XML validation.
- `engines.py` / `analyze.py` — engine detection and folder scan.
- `manual.py` — manual packet builder and answer merge.
- `patch.py` — `.htpatch.zip` build/inspect/apply/rollback with SHA-256 verification and backups.
- `jobs.py` — cooperative job manager (pause/resume/cancel, max 1 running).
- `tools.py` — optional external tool detection with versions and hints.
- `cli.py` — legacy commands plus `serve`, `project`, `tm`, `detect`, `scan`, `tools`, `fonts`,
  `persian`, `apk`.

### Server (`htcore/server.py`)

- Loopback-only `ThreadingHTTPServer`; per-process token; `X-HT` header; Host/Origin checks; CSP and
  security headers; method routing; body/upload limits; static asset whitelist.
- Studio API under `/api/studio/*` and legacy API preserved.
- Background jobs for translation and glossary translation; uploads saved under workspace.

### UI (`htcore/ui/`)

- `index.html`, `app.css`, `favicon.svg`, `core.js`, `pages-home.js`, `pages-editor.js`,
  `pages-qa.js`, `pages-tools.js`, `pages-system.js`, `app.js`.
- Pages: dashboard, projects, project workspace (editor, TM, glossary, QA, manual packets, export &
  patch, info), Persian & RTL, font studio, OCR studio, patch tools, providers & settings, tools
  status, help.
- RTL-first Persian default, English switch, dark/light themes, responsive layout, inline SVG icons,
  no external assets.
- Real screenshots (captured from the running app with a demo project):
  `docs/screenshots/dashboard.png`, `editor.png`, `qa.png`, `glossary.png`, `persian.png`,
  `providers.png`.

### Tests

- `tests/test_homitranslate.py`, `tests/test_stage2.py` — legacy behavior.
- `tests/test_studio_core.py` — path safety, cache migration, adapters, engine detection, Persian,
  QA, TM, projects, jobs.
- `tests/test_studio_tools.py` — fonts, config, providers, tools/OCR, Android, patch, CLI.
- `tests/test_studio_server.py` — 6 end-to-end Studio server tests (security/static, config/
  providers/tools, project import/edit/translate, QA/glossary/manual/export/patch, Android/Persian/
  fonts/OCR, legacy API).
- `tests/test_studio_ui.py` — 6 static UI smoke tests (all whitelisted assets exist, `index.html`
  loads exactly the served scripts, no inline/external scripts or CSS imports, CSP has no unsafe
  script sources, `node --check` on every UI script when Node is available).

## What is verified vs unverified

| Area | Status | Evidence |
|------|--------|----------|
| Core modules, formats, QA, TM, projects, jobs | Implemented and tested | Unit tests pass. |
| Studio server API and security headers | Implemented and tested | End-to-end tests pass. |
| UI rendering and navigation | Implemented and tested | Chromium smoke test: 16 routes, 0 console errors; real screenshots; static UI tests in `tests/test_studio_ui.py`. |
| Real LLM translation quality (Ollama/llama.cpp/OpenAI-compatible/Argos) | Implemented but unverified | Tested against stub servers only; no real model evaluation yet. |
| OCR with real Tesseract | Implemented but unverified | Tesseract was not installed in the test environment; wrapper tested with fake tool output. |
| APK decode/rebuild/sign with real apktool | Implemented but unverified | Wrappers unit-tested with fake tools; not run on a real APK. |
| Binary engine formats (Unity/Unreal/Godot) | Planned | Not implemented. |
| Standalone Windows exe (one-file PyInstaller build) | Implemented and tested | `dist/HomiTranslate.exe` (built 2026-12-22, unsigned) launched from a separate folder: `serve --no-browser --port 8799` served `/`, `/assets/core.js`, `/assets/pages-system.js` (200) and created config/workspace beside the exe via the Studio API. |
| Installer / code signing | Planned | No `.msi`/installer and no Authenticode signature yet. |

## Notes and known issues

- A demo project (`Eldoria: Shattered Crown`) was created in the local git-ignored workspace
  `.homitranslate/` to verify the UI and capture screenshots. It can be deleted from the Projects
  page; it is not part of the repository.
- The UI provider descriptions are currently English even in Persian mode (provider metadata is
  English-only); labels and controls are bilingual.
- The UI was smoke-tested at 1440×1000 and 800×600; very small screens rely on the responsive
  sidebar toggle.
- `node --check` passes for all UI JavaScript files.
- Image-generation tooling was unavailable during this milestone ("Invalid credential"); the
  screenshots in `docs/screenshots/` are real captures from the running application, not mockups.

## Next steps

1. Real-model evaluation and prompt tuning (M5).
2. Real APK + Tesseract validation.
3. Installer/code signing (M6 follow-up) and binary engine format research (M7).
