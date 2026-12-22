# Architecture

HomiTranslate Studio is a **local-first, single-user localization workbench**. It has three
layers:

1. **Core library (`htcore/`)** — Python 3.9+ standard library only. No third-party imports, no
   network calls except to the provider the user configures.
2. **Local HTTP server (`htcore/server.py`)** — serves the UI and a JSON API on `127.0.0.1` only.
3. **Single-page UI (`htcore/ui/`)** — plain HTML/CSS/ES5-style JavaScript, no build step, no CDN,
   RTL-first Persian by default with English available.

```
┌──────────────────────────── browser (127.0.0.1) ────────────────────────────┐
│  index.html + app.css + core.js + pages-*.js + app.js                       │
│  state · i18n · API client (X-HT-Token) · router · job bar · modals         │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │ JSON /api/studio/*  (token + X-HT + same-origin)
┌───────────────────────────────▼─────────────────────────────────────────────┐
│ htcore/server.py  (ThreadingHTTPServer, 127.0.0.1)                          │
│  auth/CSP/limits · static assets · Studio routes · legacy routes            │
│  JobManager (max_running=1) · uploads · workspace                           │
└───────┬───────────────────────┬───────────────────────┬─────────────────────┘
        │                       │                       │
┌───────▼────────┐   ┌──────────▼─────────┐   ┌─────────▼──────────────┐
│ projects.py    │   │ engine.py          │   │ tools / ocr / fonts /  │
│ ProjectStore   │   │ Engine, prompts,   │   │ android / patch /      │
│ StudioProject  │   │ cache scope, pause │   │ persian / qa / tm /    │
│ SQLite per     │   │                    │   │ manual / export        │
│ project        │   │ backends.py        │   │                        │
└───────┬────────┘   │ providers.py       │   └────────────────────────┘
        │            └──────────┬─────────┘
┌───────▼────────┐   ┌──────────▼─────────┐
│ formats.py     │   │ Ollama / llama.cpp │
│ adapters       │   │ OpenAI-compatible  │
│ txt csv po kv  │   │ Argos / manual /   │
│ json xml renpy │   │ mock               │
│ rpgmaker       │   └────────────────────┘
└────────────────┘
```

## Module map

| Module | Responsibility |
|--------|----------------|
| `htcore/pathsafe.py` | Safe path joins, atomic writes, zip extraction limits (zip-slip / zip-bomb guards). |
| `htcore/config.py` | `config.local.json` load/save, defaults, secret redaction (`public()`), workspace resolution. |
| `htcore/store.py` | Legacy per-file SQLite cache/project (`Project`, `open_project`). Cache rows carry a `scope`. |
| `htcore/engine.py` | Batch translation engine: prompts, placeholder protection, retries, cache scope, pause/stop hooks. |
| `htcore/backends.py` | HTTP backends: Ollama, OpenAI-compatible (llama.cpp / cloud), Argos, mock. |
| `htcore/providers.py` | Provider registry, privacy metadata, `test_provider`, `list_models`. |
| `htcore/profiles.py` | Style profiles (`natural`, `formal`, `concise`, `cinematic`, `friendly`). |
| `htcore/lang.py` | Language table (codes, English/Persian names). |
| `htcore/formats.py` | Format adapters with `load`/`render` round trips and honest `ADAPTERS` metadata. |
| `htcore/glossary.py` | Legacy glossary extraction/translation helpers. |
| `htcore/tm.py` | Translation memory: SQLite, exact/fuzzy search, approval, CSV import/export. |
| `htcore/qa.py` | Deterministic QA rules, severity summary, auto-fix preview/apply. |
| `htcore/persian.py` | Persian/RTL analysis: runs, issues, normalization, safe auto-fix. |
| `htcore/shaper.py` | Optional visual shaping (presentation forms) for engines without Arabic shaping. |
| `htcore/fonts.py` | Stdlib sfnt parser: Persian coverage, GSUB shaping, OS/2 fsType, license metadata. |
| `htcore/ocr.py` | Optional Tesseract wrapper: status, languages, detailed recognition with confidences. |
| `htcore/android.py` | Read-only APK inspection and plain-text `strings.xml` extraction; optional apktool helpers. |
| `htcore/engines.py` | Read-only engine detection and folder scanning. |
| `htcore/analyze.py` | File statistics and engine guess for the legacy CLI. |
| `htcore/manual.py` | Manual packet builder and answer parser/merger. |
| `htcore/patch.py` | `.htpatch.zip` build/inspect/apply/rollback with manifest SHA-256 verification. |
| `htcore/export.py` | Legacy exporters (`file`, `texts`, `glossary`, `prompt`). |
| `htcore/projects.py` | `ProjectStore` / `StudioProject`: multi-file projects, lines, glossary, QA, TM, exports, backups. |
| `htcore/jobs.py` | Cooperative `JobManager` with pause/resume/cancel and snapshots. |
| `htcore/tools.py` | Optional external tool detection with versions and install hints. |
| `htcore/advisor.py` | GPU/Ollama recommendation for the legacy CLI. |
| `htcore/cli.py` | CLI entry point (`serve`, `project`, `tm`, `fonts`, `persian`, `apk`, legacy commands). |
| `htcore/server.py` | Local HTTP server, auth, static assets, Studio API, legacy API, uploads. |
| `htcore/ui/*` | Single-page Studio UI (see below). |

## Project storage

Workspace defaults to `<app>/.homitranslate` (configurable via `studio.workspace`, relative or
absolute; git-ignored). Layout:

```
.homitranslate/
  projects/<project-id>/
    project.db          # SQLite: meta, files, lines, glossary, qa, exports, activity
    tm.db               # translation memory (SQLite)
    exports/            # exported files, CSVs, QA reports, patches
    backups/            # project zip backups
  uploads/              # uploaded files (APKs, patches, fonts, images, project files)
  deleted-backups/      # zip copies kept when a project is deleted
  cache/                # optional shared caches
```

- `files` rows keep the original `abs_path` (read-only reference) and a SHA-256; the source file is
  **never written**. Exports render from the database into `exports/`.
- `lines` rows: `(id, file_id, idx, src, tr, status, note)`; statuses are `pending`, `done`,
  `edited`, `review`, `approved`, `skip`, `flagged`, `failed`.
- `glossary` rows: term, translation, kind (`preferred`, `forbidden`, `character`, `location`,
  `item`, `skill`, `ui`), case sensitivity, note, scope, user flag, count.
- `meta` stores project settings (`name`, `game_name`, `platform`, `engine`, `source_lang`,
  `target_lang`, `profile`, `archived`, timestamps, `engine_info`).
- `exports` records every export/backup path; `activity` is an audit trail shown in the UI.

### Cache scope

`engine.cache_scope(provider, model, profile, glossary)` produces a stable key so translations are
only reused for the same provider/model/profile/glossary. Legacy cache rows are migrated in place to
scope `legacy`; existing data is preserved.

## Translation pipeline

1. UI calls `POST /api/studio/project/translate` with `{id, provider?, model?, overrides?}`.
2. Server starts a `JobManager` job (`max_running=1`); the response returns the job snapshot.
3. The job opens the project, builds an `Engine` with the selected backend, and translates pending
   lines in batches (`batch`, `context` lines of context, glossary terms, style profile).
4. Placeholders/tags are locked; missing or changed placeholders trigger retries, then the line is
   flagged and the original text is kept.
5. Progress is reported through `Job.progress()`; pause/resume/cancel are cooperative via
   `Control` events checked between batches/lines.
6. Results are written to `lines` and cached; the UI polls `/api/studio/jobs` and refreshes.

## HTTP API (Studio)

All Studio routes live under `/api/studio/` and require the per-process token header
`X-HT-Token`; mutating requests also require `X-HT: 1` and a same-origin `Host`/`Origin`.
GET routes: `bootstrap`, `tools`, `jobs`, `job`, `engines/detect`, `engines/scan`, `projects`,
`project`, `project/lines`, `project/line`, `project/qa`, `project/glossary`, `project/tm`,
`project/suggest`, `ocr/status`, `fonts/scan`, `android/inspect`, `providers/models`.

POST routes cover config, providers, project CRUD/import/export, line editing, QA, glossary, TM,
manual packets, patch build/inspect/apply/rollback, Persian check/fix, font check, OCR recognize,
APK inspect, and job control. Legacy routes (`/api/state`, `/api/lines`, ...) remain for
compatibility with the original single-file workflow.

## UI architecture

No framework, no bundler, no external assets. Scripts load in order from `index.html`:

| File | Contents |
|------|----------|
| `core.js` | State, i18n helpers (`HT.L`), icons (inline SVG), API client, toasts, modals/confirm, busy helpers, labels, sidebar/topbar, theme/language switch, hash router, job polling/bar, boot. |
| `pages-home.js` | Dashboard, projects list, project shell + tabs, project info tab, create/edit/translate/import/restore/add-file modals. |
| `pages-editor.js` | Translation editor (files/filter sidebar, line list, detail pane, QA issues, TM suggestions, bulk status), TM tab, glossary tab. |
| `pages-qa.js` | QA center, manual packets tab, export & patch-build tab. |
| `pages-tools.js` | Persian & RTL page, font studio, OCR studio, patch tools. |
| `pages-system.js` | Providers & settings, tools status, help/feature status. |
| `app.js` | Calls `HT.init()`. |

Routes: `#/dashboard`, `#/projects`, `#/project/<id>/<tab>` (`editor`, `tm`, `glossary`, `qa`,
`manual`, `export`, `info`), `#/persian`, `#/fonts`, `#/ocr`, `#/patch`, `#/providers`, `#/tools`,
`#/help`.

The server maps only the files listed in `ASSETS`; adding a UI script requires adding it to
`ASSETS` and to `index.html` (CSP `script-src 'self'` forbids inline scripts).

## Design decisions

- **Stdlib only** keeps installation trivial and auditable; optional capabilities shell out to
  user-installed tools or optional Python packages.
- **One project = one folder + SQLite** makes backup/restore/delete simple and portable.
- **Never write to source files**; exports and patches are separate artifacts.
- **Honest metadata** (`ADAPTERS`, provider registry, help page status table) instead of claiming
  unsupported formats work.
- **Cooperative jobs** avoid killing threads and keep the server responsive.
- **Legacy compatibility**: the original per-file `Project`/CLI/API still works; new features live
  in the Studio layer.

## Testing

`python -m unittest discover -s tests` runs 83 tests covering core modules, tools, the Studio
server API (end-to-end with a mock backend), the legacy workflow and a static UI smoke test
(asset whitelist, no inline/external scripts, `node --check` when Node is available). The UI was
also smoke-tested in a real Chromium browser against the running server (all routes, no console
errors).
