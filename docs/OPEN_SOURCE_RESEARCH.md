# Open-source research

This document records the open-source projects reviewed while designing **HomiTranslate Studio**
(version 0.2.0, December 2026). The goal was to learn from mature tools without compromising the
project's constraints:

- HomiTranslate is **MIT-licensed** and its core is **Python 3 standard library only**.
- **No GPL/AGPL code is copied, linked, vendored or imported** into the application. GPL tools are
  only mentioned as optional external programs the user may install separately.
- No proprietary assets, no DRM/anti-cheat bypass, no telemetry, no cloud requirement.
- External tools (`apktool`, `aapt`, `adb`, `tesseract`, `msgfmt`, ...) are **detected only**; they
  are never bundled or auto-installed.

> Licenses below were recorded from each project's public repository/package metadata at review
> time. Before bundling or redistributing any third-party component, re-check the upstream license.
> Where a license is marked "verify upstream", it was not re-verified during this milestone.

## Summary table (22 projects)

| # | Project | Category | License | What we learned / adopted | How it is used in HomiTranslate |
|---|---------|----------|---------|---------------------------|----------------------------------|
| 1 | [Ollama](https://github.com/ollama/ollama) | A. Local LLM runtime | MIT | Local HTTP API (`/api/chat`, `/api/tags`) and model listing; keep model downloads explicit | Optional external provider (`ollama` backend). No code linked. |
| 2 | [llama.cpp](https://github.com/ggml-org/llama.cpp) | A. Local LLM runtime | MIT | OpenAI-compatible local server pattern (`/v1/chat/completions`, `/v1/models`) | Optional external provider (`llamacpp` backend). No code linked. |
| 3 | [Argos Translate](https://github.com/argosopentech/argos-translate) | A. Offline NMT | MIT | Offline neural translation as a free baseline; explicit package check before use | Optional Python package detected at runtime (`argos` backend). Not bundled. |
| 4 | [LibreTranslate](https://github.com/LibreTranslate/LibreTranslate) | A. Translation API | AGPL-3.0 | API shape and language-code ideas only | **Not used or linked** (AGPL). |
| 5 | [OpenNMT-py](https://github.com/OpenNMT/OpenNMT-py) | A. NMT research | MIT | Batch translation and token preservation concepts | Not integrated; research reference only. |
| 6 | [Apertium](https://github.com/apertium/apertium) | A. Rule-based MT | GPL-2.0 | Language-pair pipeline ideas | **Not used or linked** (GPL). |
| 7 | [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) | C. OCR | Apache-2.0 | CLI invocation, TSV word confidences, language packs, PSM modes | Optional external tool (`ocr` studio). Never bundled. |
| 8 | [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | C. OCR | Apache-2.0 | Confidence reporting and multi-language layout ideas | Not integrated (heavy dependency); research reference. |
| 9 | [EasyOCR](https://github.com/JaidedAI/EasyOCR) | C. OCR | Apache-2.0 | Simple image-to-text UX ideas | Not integrated; research reference. |
| 10 | [Vazirmatn](https://github.com/rastikerdar/vazirmatn) | C. Persian font | OFL-1.1 | Persian glyph coverage checklist (ی/ک فارسی، ZWNJ، ارقام) | Recommended font in docs/UI only; not bundled. |
| 11 | [Noto Sans Arabic](https://github.com/notofonts/arabic) | C. Fonts | OFL-1.1 | Arabic-script shaping features (`GSUB arab`) and coverage checks | Font studio checks these properties; font not bundled. |
| 12 | [HarfBuzz](https://github.com/harfbuzz/harfbuzz) | C. Text shaping | MIT | Arabic joining/shaping concepts and OpenType feature names | Not linked; our optional shaper is a small stdlib implementation. |
| 13 | [arabic-reshaper](https://github.com/mpcabd/python-arabic-reshaper) | C. Shaping | MIT | Presentation-form mapping approach for engines without shaping | Not linked; inspired `htcore/shaper.py` (independent implementation). |
| 14 | [python-bidi](https://github.com/MehdiValikhani/python-bidi) | C. Bidi | LGPL (verify upstream) | Visual reordering ideas for RTL output | Not linked; our shaper handles simple visual order itself. |
| 15 | [FontTools](https://github.com/fonttools/fonttools) | C. Font parsing | MIT | sfnt table inspection (OS/2 fsType, GSUB, cmap) | Not linked; `htcore/fonts.py` is a minimal stdlib parser. |
| 16 | [Apktool](https://github.com/iBotPeaches/Apktool) | B. Android | Apache-2.0 | Decode/rebuild APK resources; keep optional | Optional external tool; detected only. |
| 17 | [Android build-tools](https://developer.android.com/tools/releases/build-tools) (`aapt`, `apksigner`, `zipalign`) | B. Android | Apache-2.0 | APK metadata, signing and alignment steps | Optional external tools; detected only. |
| 18 | [XUnity.AutoTranslator](https://github.com/bbepis/XUnity.AutoTranslator) | B. Unity | MIT (verify upstream) | `key=value` dump format for Unity text | Format inspiration (`kv` adapter); no code linked. |
| 19 | [Ren'Py](https://github.com/renpy/renpy) | B. Engine | MIT | `game/tl/<lang>/*.rpy` translation file structure | `renpy` adapter reads/writes `old`/`new` strings. Engine not bundled. |
| 20 | [Godot](https://github.com/godotengine/godot) | B. Engine | MIT | CSV/PO translation workflows; `.pck`/`.translation` are binary | CSV/PO adapters work; binary `.pck` extraction is planned. |
| 21 | [Weblate](https://github.com/WeblateOrg/weblate) | D. Localization platform | GPL-3.0 | Review states (needs review / approved), glossary and TM concepts | **Not used or linked**; workflow ideas only. |
| 22 | [LanguageTool](https://github.com/languagetool-org/languagetool) | D. QA | LGPL-2.1 | Rule-based QA categories (severity, fixable findings) | **Not linked**; our QA is a small stdlib rule engine. |
| 23 | [gettext](https://www.gnu.org/software/gettext/) | B. Format/tooling | GPL/LGPL | PO/POT format; `msgfmt` validation | PO adapter is our own parser; `msgfmt` optional external tool. |
| 24 | [SQLite](https://www.sqlite.org/) | D. Storage | Public domain | Single-file local database, WAL, transactions | Used through Python's stdlib `sqlite3`. |

(24 entries; the requirement was at least 15.)

## Category A — translation engines and providers

**Findings**

- Local-first LLM runtimes (Ollama, llama.cpp) expose simple HTTP APIs and are the best default for
  privacy: text never leaves the machine. Both can be detected and tested without bundling them.
- OpenAI-compatible endpoints are a de-facto standard; supporting one adapter covers local servers
  (llama.cpp, LM Studio, vLLM) and remote services the user explicitly configures.
- Argos Translate is a useful offline baseline when no LLM is available, but it is an optional
  Python package with its own model downloads; it must never be installed automatically.
- AGPL/GPL translation servers (LibreTranslate, Apertium) were deliberately **not** integrated to
  keep the MIT application free of copyleft obligations.

**Adopted design**

- Provider registry (`htcore/providers.py`) with honest metadata: offline/network, manual/needs
  model, setup hint, privacy note.
- Explicit "test provider" action with latency and sample translation.
- Model listing is read-only; downloading a model is never automatic.
- Manual packets mode works with **no** model at all.

## Category B — game engines, formats and Android

**Findings**

- Game text lives in many formats: plain text, CSV/TSV, PO, JSON (including RPG Maker data),
  `key=value` dumps, Ren'Py `.rpy` translation files and Android `strings.xml`.
- Structure preservation matters more than clever rewriting: comments, ordering, encodings and
  placeholders must survive a round trip.
- Android APKs are the hardest target: plain-text `res/values*/strings.xml` can be extracted
  read-only, but compiled/binary resources need `apktool` (optional, Apache-2.0) and rebuilding
  needs signing tools. This is clearly marked as partial/optional in the UI and docs.
- Binary engine containers (Unity AssetBundle, Unreal `.locres`/`.pak`, Godot `.pck`) are **not**
  edited directly in this milestone; pretending otherwise would be dishonest.

**Adopted design**

- Adapter registry with honest metadata (`verified`, `roundtrip`, `notes`) exposed in the UI/docs.
- Read-only folder scan and engine detection (`htcore/engines.py`, `htcore/analyze.py`).
- APK inspection/extraction without modifying the APK (`htcore/android.py`).
- Optional external tools are detected with versions and install hints (`htcore/tools.py`).

## Category C — Persian, RTL, fonts and OCR

**Findings**

- Persian quality is mostly about details: Arabic ي/ك vs Persian ی/ک, ZWNJ (نیم‌فاصله), Persian
  digits, punctuation, bidi control characters and mixed Latin/Persian runs.
- Many game engines do not shape Arabic script or render RTL; a visual shaper is needed only for
  those engines and must be optional because it breaks searchable text.
- Fonts must be checked for Persian glyph coverage, Arabic shaping (`GSUB arab`) and embedding
  permission (`OS/2 fsType`). OFL fonts such as Vazirmatn and Noto Sans Arabic are good
  recommendations but are not bundled.
- OCR quality for Persian is limited; Tesseract output usually needs the same Persian clean-up
  rules. OCR must stay optional and local.

**Adopted design**

- `htcore/persian.py`: deterministic checks, direction runs, normalization and safe auto-fixes.
- `htcore/shaper.py`: optional presentation-form shaping for engines that need it.
- `htcore/fonts.py`: stdlib sfnt parser reporting coverage, shaping, license and embedding flags.
- `htcore/ocr.py`: optional Tesseract wrapper with language/PSM selection and word confidences.

## Category D — localization workflow, QA and storage

**Findings**

- Mature localization tools separate **translation memory**, **glossary**, **QA** and **review
  states** (pending / translated / needs review / approved).
- Rule-based QA catches the cheap, high-impact mistakes (missing placeholders, broken markup,
  forbidden terms, empty translations) without calling a model.
- A single-file SQLite database per project is simple, portable and easy to back up.
- Copyleft platforms (Weblate, OmegaT, LanguageTool) were used as workflow references only.

**Adopted design**

- Project store (`htcore/projects.py`) with per-project SQLite, files, exports, backups and
  activity log.
- QA engine (`htcore/qa.py`) with severities, stable codes, auto-fixable findings and a fix preview.
- Translation memory (`htcore/tm.py`) with exact/fuzzy search, approval and CSV import/export.
- Glossary with kinds (preferred/forbidden/character/location/item/skill/ui), candidate extraction
  and CSV import/export.
- Manual packets (`htcore/manual.py`) for a zero-API workflow.

## License policy for this repository

1. Application code: **MIT**.
2. No GPL/AGPL/LGPL code is linked or copied. Optional external tools keep their own licenses and
   are invoked only as separate processes when the user installs them.
3. Fonts, models and OCR language data are **not** distributed with HomiTranslate.
4. Any future dependency must be stdlib-only or clearly justified, permissively licensed and
   optional; the default install must remain `python homitranslate.py`.
