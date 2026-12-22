# Contributing to HomiTranslate Studio

مشارکت‌ها خوش‌آمدند! لطفاً قبل از شروع این قواعد را بخوانید.

## Ground rules

1. **MIT + stdlib only.** Application code must stay Python 3.9+ standard library only. No new runtime dependencies, no CDN assets, no build step. If a feature truly needs an external capability, make it detect an **optional** user-installed tool/package at runtime instead of adding a dependency.
2. **No GPL/AGPL/LGPL code** may be copied, linked, vendored or imported. Permissive licenses (MIT/BSD/Apache-2.0/OFL for fonts) only, and only after checking upstream terms. See `docs/OPEN_SOURCE_RESEARCH.md`.
3. **Never modify source game files.** Imports are read-only; exports and patches are separate artifacts. Never bundle proprietary assets, and never implement DRM/anti-cheat bypass.
4. **No telemetry, cloud accounts, ads or automatic uploads.**
5. **Honest status.** If something is tested only with mocks/fakes, say so in `docs/FEATURE_MATRIX.md` and the PR description. Do not claim real-model, real-APK or real-OCR validation without evidence.
6. **Local only.** The server binds `127.0.0.1`; do not add options to listen on public interfaces.

## Development

```bash
python -m unittest discover -s tests
python homitranslate.py serve --no-browser --port 8765
```

- UI JavaScript has no build step; syntax-check it with `node --check htcore/ui/*.js` if Node is available.
- Every new UI script must be listed in `htcore/server.py` (`ASSETS`) and loaded from `htcore/ui/index.html`; CSP forbids inline scripts.
- Keep legacy single-file CLI/API behavior working (`tests/test_homitranslate.py`, `tests/test_stage2.py`).
- Add or update tests for every change. Prefer fake backends/tools and synthetic fixtures over network calls.
- Never commit `config.local.json`, `.homitranslate/`, API keys or real game files.

## Language policy

- Code, identifiers, API fields and commit messages: **English**.
- UI strings: Persian and English (`fa`/`en`) via the `t()`/label helpers in `htcore/ui/core.js`.
- Docs may be Persian, English, or bilingual; keep both README languages in sync.

## Pull requests

- Keep PRs focused and small; describe what changed, which tests pass and what remains unverified.
- Update `docs/FEATURE_MATRIX.md` / `docs/IMPLEMENTATION_PROGRESS.md` when a feature changes status.
- UI changes should include a real screenshot (no mockups presented as screenshots).
- Security-sensitive changes must explain the threat model impact (see `docs/SECURITY_MODEL.md`).

## Reporting bugs and requesting features

Use the GitHub issue templates under `.github/ISSUE_TEMPLATE/`. Include the HomiTranslate version, OS, Python version, steps to reproduce and the exact error text. Never paste API keys, full `config.local.json` files or copyrighted game content you are not allowed to share.

By contributing you agree that your contributions are licensed under the MIT License.
