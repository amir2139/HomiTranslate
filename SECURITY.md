# Security Policy

## Scope

HomiTranslate Studio is a **single-user, local-only** desktop tool served on `127.0.0.1`. It is not designed to be exposed to a network or run on a shared/untrusted machine. The full threat model and known limitations are documented in [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md).

In scope:

- The local HTTP server (`htcore/server.py`): auth, Host/Origin checks, CSP, request limits, static asset whitelist.
- Path handling, zip/APK/patch/font/image upload parsing (`htcore/pathsafe.py`, `htcore/android.py`, `htcore/patch.py`, `htcore/fonts.py`, `htcore/ocr.py`).
- Secret handling in `htcore/config.py`.
- Anything that could cause the tool to write outside user-chosen destinations or modify source game files.

Out of scope:

- Attacks that require local access to the user's machine or browser profile while the server is running (there is no multi-user auth).
- Vulnerabilities in optional external tools (`apktool`, `tesseract`, `adb`, `msgfmt`, Java, Ollama, ...) or optional Python packages (Argos) — report those upstream.
- DRM/anti-cheat circumvention (not supported by policy).
- Online games being modified by the user and resulting account actions.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Report privately to the repository maintainer (for example via GitHub's private vulnerability reporting / Security tab on the repository). Include:

- HomiTranslate version and OS/Python version.
- A minimal reproduction (request/route, file type, steps).
- Impact and any suggested fix.

You can expect an acknowledgement within a few days. Please give the maintainer reasonable time to fix the issue before public disclosure.

## Hardening tips for users

- Keep the server on `127.0.0.1`; do not put it behind a reverse proxy or port-forward it.
- Use a clean browser profile if you are concerned about extensions reading the page token.
- Only open projects and files you trust; the tool validates structure but does not virus-scan APKs or patches.
- Use local Ollama/llama.cpp or manual mode if game text must never leave your machine; cloud providers receive the text you translate with them.
- Keep `config.local.json` private; it may contain API keys.
