# Security model

HomiTranslate Studio is a **single-user, local-only** application. It is not designed to be exposed
to a network, shared between users, or run as a public web service. This document describes what is
protected, how, and what remains out of scope.

## Assets

- Game source files and folders (must never be modified).
- Project databases, translation memory, glossary and exports.
- API keys in `config.local.json`.
- The user's machine (must not be made to execute uploaded content or write outside chosen paths).
- Privacy of game text (only sent to the provider the user explicitly selects).

## Trust boundaries

| Boundary | Trust |
|----------|-------|
| Browser page served from `127.0.0.1` | Trusted UI, but still treated as a client: all input validated server-side. |
| Other websites open in the same browser | Untrusted. Cross-site requests must not reach the local API. |
| Other local processes / users on the same machine | Partially trusted; see limitations. |
| Uploaded files (APK, zip, patch, font, image, CSV) | Untrusted data. Parsed defensively, never executed. |
| External tools (`apktool`, `tesseract`, `msgfmt`, ...) | Optional, user-installed; invoked as separate processes with argument lists (no shell). |
| Remote LLM/API endpoints | Only contacted when the user configures and selects them. |

## Local server protections

1. **Loopback only** — the server binds `127.0.0.1` (never `0.0.0.0`).
2. **Host/Origin checks** — `Host` must be `127.0.0.1` or `localhost`; if an `Origin` header is
   present its hostname must also be local. Otherwise `403`.
3. **Per-process token** — a random `secrets.token_urlsafe(24)` token is generated at startup and
   embedded in the served HTML (`<meta name="ht-token">`). Every `/api/studio/*` request must send
   it in `X-HT-Token`; comparison uses `secrets.compare_digest`.
4. **Custom header on writes** — POST requests must carry `X-HT: 1`, which a cross-site HTML form
   cannot set (and cross-origin `fetch` would require CORS preflight, which is not granted).
5. **Strict method routing** — unknown routes return `404`, wrong methods return `405`.
6. **CSP and headers** — `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';
   img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri
   'none'; frame-ancestors 'none'; form-action 'none'`. No inline scripts, no CDN, no external
   resources. `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer` are sent.
7. **Static assets whitelist** — only files listed in `ASSETS` are served from `htcore/ui/`; no
   directory listing or arbitrary path reads.
8. **Request limits** — JSON bodies are capped (`MAX_BODY` 8 MB); upload routes get a larger cap
   (`MAX_UPLOAD_JSON` 140 MB) and decoded uploads are capped at 96 MB (OCR images 25 MB, fonts
   64 MB). Oversized requests are rejected with `413`.

## Input and path safety

- **Path traversal** — user-supplied relative paths go through `clean_rel` (no absolute paths, no
  drive letters, no `..`, no `:`); filesystem paths are validated with `pathsafe` helpers.
- **Zip extraction** — `safe_extract_zip` rejects zip-slip entries, caps entry count (50,000),
  per-file size (256 MB) and total size (2 GB).
- **APK inspection** — read-only zip parsing; only plain-text `res/values*/strings.xml` entries are
  extracted. No APK is modified or installed.
- **Patch archives** — `.htpatch.zip` is inspected without extraction; every file is verified
  against the manifest SHA-256 and size. Applying refuses to overwrite existing files unless
  `allow_overwrite` is explicitly set, writes only inside the chosen destination, and creates
  backups under `<dest>/.homitranslate/backups/patch-...`. Rollback only accepts backup paths from
  that folder and refuses paths outside it.
- **Fonts** — parsed by a minimal stdlib sfnt reader with size limits; malformed files produce an
  error report, not a crash.
- **OCR** — images are copied into the workspace and passed to Tesseract as a file argument; no
  shell interpolation; timeout and size limits apply.
- **CSV/PO/JSON/XML** — parsed with stdlib parsers; XML uses `defused`-style checks (no external
  entities; Android string resources are parsed with `ElementTree` and validated). Malformed input
  returns a clear error.
- **Source files** — imports only read the source file; exports write to the project `exports/`
  folder; patch apply writes only to the destination chosen by the user.

## Secrets

- API keys live only in `config.local.json` (git-ignored; `config.example.json` has empty keys).
- `config.public()` redacts secrets and exposes only `has_key` flags; the UI never receives saved
  keys. Saving with an empty key field keeps the existing key.
- Keys are never logged, embedded in HTML, or returned by API responses.
- No telemetry, analytics, crash reporting or automatic uploads exist anywhere in the codebase.

## Privacy modes

| Provider | Where text goes | Notes |
|----------|-----------------|-------|
| `ollama` | Local Ollama URL (default `127.0.0.1:11434`) | Local only if the URL is local. |
| `llamacpp` | Configured base URL (default local) | Local only if pointed at localhost. |
| `argos` | Nowhere (in-process package) | Optional Python package. |
| `manual` | Nowhere (packets copied by the user) | No model is called. |
| `mock` | Nowhere | Deterministic demo/test backend. |
| `openai` | The configured endpoint | May be a cloud service; the UI warns clearly. |

## External tools

`apktool`, `aapt`, `apksigner`, `zipalign`, `adb`, `tesseract`, `msgfmt` and Java are **optional**.
They are detected via `PATH`/known locations, never downloaded or installed automatically, and
invoked with argument lists (no shell). They keep their own licenses and security posture.

## Known limitations / out of scope

- **No multi-user authentication or authorization.** Any process or user that can read the served
  HTML/token or connect to `127.0.0.1` while the server runs could call the API. Do not run the
  server on a shared/untrusted machine or expose the port via a proxy.
- **Browser extensions** with page access can read the token; use a clean browser profile if that
  matters to you.
- **No sandboxing of external tools.** Tesseract/apktool run with your user privileges.
- **No DRM/anti-cheat bypass** and no support for modifying protected or online game binaries.
- **No automatic malware scanning** of uploaded APKs/patches; only structural validation.
- **Local files chosen by the user** (e.g. a font path or game folder) are read with the user's
  permissions; the UI is intended for the person at the keyboard.
- **Not a hardened internet service**: no TLS, no rate limiting beyond body limits, no CSRF tokens
  beyond the custom header + token + origin checks.

## Reporting a vulnerability

Please do not open a public issue for security problems. Follow `SECURITY.md` in the repository
root to report privately with reproduction details.
