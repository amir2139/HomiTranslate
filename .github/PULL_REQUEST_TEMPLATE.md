## What changed

<!-- Brief summary of the change and why. Link related issues: Fixes #... -->

## Tests

- [ ] `python -m unittest discover -s tests` passes locally (include the count).
- [ ] `node --check htcore/ui/*.js` passes (if UI scripts changed).
- [ ] New behavior has automated tests (fake backends/tools/synthetic fixtures, no real network calls).

## Honest status

<!-- Mark anything that is only tested with mocks/fakes as "implemented but unverified". -->

- [ ] Updated `docs/FEATURE_MATRIX.md` and/or `docs/IMPLEMENTATION_PROGRESS.md` if status changed.
- [ ] UI changes include a real screenshot (not a mockup) if visual.
- [ ] Commands/docs accurate for what was actually run.

## Policy checklist

- [ ] Python stdlib only; no new runtime dependencies, CDN assets or build step.
- [ ] No GPL/AGPL/LGPL code copied/linked; no proprietary assets; no DRM/anti-cheat bypass.
- [ ] Source game files are never modified; uploads/paths validated (`htcore/pathsafe.py`, `clean_rel`).
- [ ] No telemetry, no secrets in logs/API, keys stay in `config.local.json` and are redacted.
- [ ] Server remains loopback-only (`127.0.0.1`) with token + `X-HT` + Host/Origin checks.
- [ ] New UI scripts are added to both `ASSETS` in `htcore/server.py` and `index.html` (no inline scripts).
- [ ] Legacy single-file CLI/API still works.

## Security impact

<!-- For security-sensitive changes: what could an attacker-controlled upload/request do now? -->
