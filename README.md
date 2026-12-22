# HomiTranslate Studio

**فارسی** · [English](#english)

استودیوی ترجمه‌ی بازی برای ویندوز و APK اندروید — آفلاین، خصوصی و با پشتیبانی درجه‌یک از فارسی و راست‌به‌چپ.
فقط پایتون ۳.۹ یا بالاتر و کتابخانه‌ی استاندارد؛ بدون نصب بسته، بدون CDN، بدون build step. رابط کاربری یک صفحه‌ی وب محلی است که فقط روی `127.0.0.1` اجرا می‌شود.

> نسخه: `0.2.0` (شاخه‌ی `feat/studio-v2`) · لایسنس MIT · وضعیت واقعی هر قابلیت در [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md)

## تصاویر واقعی

تصاویر زیر اسکرین‌شات واقعی از برنامه‌ی در حال اجرا هستند (پروژه‌ی نمونه‌ی دمو، مرورگر Chromium):

| داشبورد | ویرایشگر |
|---|---|
| ![dashboard](docs/screenshots/dashboard.png) | ![editor](docs/screenshots/editor.png) |
| **کیفیت (QA)** | **واژه‌نامه** |
| ![qa](docs/screenshots/qa.png) | ![glossary](docs/screenshots/glossary.png) |
| **فارسی و RTL** | **ارائه‌دهنده‌ها** |
| ![persian](docs/screenshots/persian.png) | ![providers](docs/screenshots/providers.png) |

## چه چیزهایی دارد؟

- **پروژه‌های چندفایلی**: هر پروژه یک پوشه در فضای کاری `.homitranslate/projects/<id>/` با پایگاه‌داده‌ی SQLite (`project.db`)، حافظه‌ی ترجمه (`tm.db`)، خروجی‌ها و پشتیبان‌ها است. فایل اصلی بازی هرگز تغییر نمی‌کند.
- **ویرایشگر ترجمه**: فهرست فایل‌ها و خط‌ها، جستجو و فیلتر وضعیت، ذخیره و تأیید خط، یادداشت، وضعیت‌های گروهی، پیشنهاد حافظه‌ی ترجمه، ایرادهای QA هر خط، بازترجمه‌ی یک خط.
- **حافظه‌ی ترجمه (TM)**: جستجوی دقیق و تقریبی، تأیید، افزودن/حذف، ورود و خروج CSV، ثبت از پروژه.
- **واژه‌نامه**: هفت نوع مدخل (`preferred`, `forbidden`, `character`, `location`, `item`, `skill`, `ui`)، حساسیت به بزرگی/کوچکی، استخراج نامزدها، ترجمه‌ی خودکار مدخل‌های خالی، ورود/خروج CSV.
- **مرکز کیفیت (QA)**: قواعد قطعی و آفلاین — جای‌نگهدارها (`{0}`, `%s`, `\n`, ...)، تگ‌ها، متن خالی/ترجمه‌نشده، واژه‌های اجباری/ممنوع، قواعد فارسی، تناقض خطوط تکراری — با شدت، کد پایدار و پیش‌نمایش/اعمال اصلاح‌های خودکار.
- **بسته‌های دستی**: ساخت بسته‌های شماره‌دار برای هر سایت چت، کپی پرامپت، چسباندن جواب، ادغام با اعتبارسنجی و گزارش خط‌های باقی‌مانده.
- **خروجی و پچ**: خروجی فایل‌های برگردانده‌شده، `texts.csv`، `glossary.csv`، `qa.json`، `qa.csv`، `tm.csv`، کل پروژه، یا ساخت `.htpatch.zip`؛ بازرسی/اعمال/بازگردانی پچ با بررسی SHA-256 و پشتیبان‌گیری.
- **استودیوی فارسی و RTL**: بررسی و اصلاح خودکار (ی/ک فارسی، نیم‌فاصله، ارقام، نقطه‌گذاری، جهت‌دهی متن ترکیبی) و شکل‌دهی اختیاری حروف برای موتورهای بدون shaping.
- **استودیوی فونت**: پوشش حروف فارسی، shaping عربی (`GSUB arab`)، مجوز جاسازی (`OS/2 fsType`) و مجوز فونت — با تجزیه‌گر استاندارد و بدون کتابخانه‌ی بیرونی.
- **استودیوی OCR**: وضعیت و زبان‌های Tesseract (اختیاری)، تشخیص متن با اطمینان هر کلمه، تحلیل فارسی اختیاری.
- **ابزار پچ**: بازرسی پچ، اعمال با محافظت از بازنویسی و پشتیبان‌گیری، بازگردانی امن.
- **ارائه‌دهنده‌ها**: Ollama، llama.cpp/OpenAI-compatible، API سازگار با OpenAI (مثل DeepSeek/Gemini/OpenRouter)، Argos (اختیاری)، دستی و mock؛ تست اتصال، فهرست مدل‌ها (فقط خواندنی)، ذخیره‌ی تنظیمات با پنهان‌سازی کلیدها.
- **ابزارها**: تشخیص ابزارهای اختیاری نصب‌شده روی سیستم (`apktool`, `aapt`, `adb`, `tesseract`, `msgfmt`, `java`, ...) همراه نسخه و راهنمای نصب — هرگز دانلود یا نصب خودکار انجام نمی‌شود.
- **اندروید**: بازرسی فقط‌خواندنی APK، تشخیص موتور/ABI/منابع، استخراج `res/values*/strings.xml`؛ توابع اختیاری apktool/signing فقط در صورت نصب بودن ابزار.
- **تشخیص و اسکن پوشه‌ی بازی**: شناسایی Ren'Py، Unity، Unreal، Godot، RPG Maker، Android و gettext به‌صورت فقط‌خواندنی.
- **رابط کاربری**: فارسی راست‌به‌چپ (پیش‌فرض) و انگلیسی، تم تاریک/روشن، واکنش‌گرا، بدون منبع بیرونی.
- **سازگاری با نسخه‌ی قبلی**: CLI و API تک‌فایلی قبلی (`translate`, `manual`, `export`, `glossary`, ...) حفظ شده‌اند.

## نصب و اجرا

سه راه برای اجرا وجود دارد. راهنمای کامل قدم‌به‌قدم و رفع خطاهای ویندوز: [`docs/RUNNING_GUIDE.md`](docs/RUNNING_GUIDE.md)

1. **فایل `HomiTranslate.exe` (ساده‌ترین، بدون نیاز به پایتون یا Git)** — از [آخرین Release](https://github.com/amir2139/HomiTranslate/releases/latest) دانلود کنید، در یک پوشه‌ی قابل‌نوشتن مثل `D:\HomiTranslate` بگذارید و دوبار کلیک کنید. پنجره‌ی Console باز می‌شود و مرورگر روی `http://127.0.0.1:8765/` باز می‌شود. تا وقتی از برنامه استفاده می‌کنید Console را باز نگه دارید و برای بستن آن را ببندید یا `Ctrl+C` بزنید. exe بدون امضای دیجیتال است؛ SmartScreen ممکن است `More info` → `Run anyway` بپرسد. تنظیمات و پروژه‌ها کنار خود exe ذخیره می‌شوند.
2. **دانلود ZIP (بدون Git)** — در GitHub روی **Code → Download ZIP** بزنید، استخراج کنید، Python 3.9+ را از python.org با تیک **Add python.exe to PATH** نصب کنید و روی `Start-HomiTranslate.bat` دوبار کلیک کنید (یا در همان پوشه `python homitranslate.py serve` یا `py -3 homitranslate.py serve` را اجرا کنید).
3. **Git clone** — اگر Git دارید:

```bash
git clone https://github.com/amir2139/HomiTranslate.git
cd HomiTranslate
python homitranslate.py serve
```

مرورگر روی `http://127.0.0.1:8765` باز می‌شود (اگر پورت مشغول باشد پورت آزاد بعدی). گزینه‌ها: `--port 8765`، `--no-browser`.

> **اگر خطای `git is not recognized`، `Cannot find path ...\HomiTranslate` یا `can't open file ...\homitranslate.py` گرفتید:** Git نصب نبوده و دستورها از پوشه‌ی اشتباه (مثلاً `C:\WINDOWS\system32`) اجرا شده‌اند. یا از روش ۱ (exe) استفاده کنید، یا روش ۲ (ZIP) را انجام دهید و ترمینال را داخل همان پوشه‌ای باز کنید که `homitranslate.py` در آن است. جزئیات و همه‌ی خطاهای رایج در [`docs/RUNNING_GUIDE.md`](docs/RUNNING_GUIDE.md).

### خط فرمان

```bash
python homitranslate.py serve --no-browser --port 8765

# پروژه‌های Studio
python homitranslate.py project create mygame --game-name "My Game" --platform windows --target-lang fa
python homitranslate.py project import "D:/Games/MyGame/game/tl" --name mygame
python homitranslate.py project list
python homitranslate.py project info mygame
python homitranslate.py project translate mygame --backend ollama --model gemma3:4b --tm
python homitranslate.py project qa mygame --fix
python homitranslate.py project export mygame --out out/mygame --all
python homitranslate.py project patch mygame --out out/mygame.htpatch.zip
python homitranslate.py project backup mygame
python homitranslate.py project delete mygame --yes

# ابزارهای خواندنی
python homitranslate.py detect "D:/Games/MyGame"
python homitranslate.py scan "D:/Games/MyGame"
python homitranslate.py tools
python homitranslate.py fonts path/to/fonts
python homitranslate.py persian "متن تست"
python homitranslate.py apk inspect app.apk
python homitranslate.py apk extract app.apk --out extracted

# حافظه‌ی ترجمه
python homitranslate.py tm stats --project mygame
python homitranslate.py tm search "Hello" --project mygame
python homitranslate.py tm export --project mygame --out tm.csv
```

### روش تک‌فایلی قبلی (حفظ‌شده)

```bash
python homitranslate.py analyze samples/sample.json
python homitranslate.py recommend samples/sample.json
python homitranslate.py glossary game.json --extract --translate --export
python homitranslate.py translate game.json
python homitranslate.py translate data.csv --src-col en --dst-col fa
python homitranslate.py manual game.json --packets
python homitranslate.py manual game.json --merge answer.txt
python homitranslate.py export game.json texts
python homitranslate.py pull gemma3:12b
```

گزینه‌ها: `--target fa`، `--backend ollama|llamacpp|openai|argos|mock`، `--model`، `--batch`، `--shape`.

## روش‌های ترجمه

| روش | چه چیزی لازم است | مناسب برای |
|---|---|---|
| **محلی (Ollama)** | Ollama روی `http://127.0.0.1:11434` و کارت گرافیک | حجم زیاد، رایگان و آفلاین |
| **llama.cpp / سازگار با OpenAI** | آدرس محلی یا ابری، کلید (در صورت نیاز)، مدل | انعطاف و کیفیت |
| **Argos Translate** (اختیاری) | بسته‌ی پایتونی نصب‌شده توسط شما | ترجمه‌ی آفلاین پایه بدون LLM |
| **دستی (بدون مدل)** | یک سایت چت رایگان | حجم کم، بدون کلید |
| **Mock** | ندارد | دمو و تست خودکار |

- کلید API فقط در `config.local.json` (در `.gitignore`) ذخیره می‌شود؛ نمونه در `config.example.json`. رابط هرگز کلید ذخیره‌شده را برنمی‌گرداند.
- دانلود مدل (`ollama pull`) فقط با دستور صریح شما انجام می‌شود.
- اگر به سرور ابری وصل شوید، متن بازی از دستگاه خارج می‌شود؛ رابط این را واضح هشدار می‌دهد. برای حریم خصوصی کامل، Ollama/llama.cpp محلی یا روش دستی را انتخاب کنید.

## فرمت‌های پشتیبانی‌شده

| فرمت | پسوند | وضعیت |
|---|---|---|
| متن خط‌به‌خط | `.txt` | پیاده‌سازی و تست‌شده |
| CSV / TSV | `.csv`, `.tsv` | پیاده‌سازی و تست‌شده |
| gettext PO/POT | `.po`, `.pot` | پیاده‌سازی و تست‌شده |
| `key=value` (XUnity.AutoTranslator, ini, properties) | `.ini`, `.kv`, `.properties`, `.lang`, `.cfg` | پیاده‌سازی و تست‌شده |
| JSON تودرتو (فقط مقدارهای رشته‌ای) | `.json` | پیاده‌سازی و تست‌شده |
| RPG Maker MV/MZ | `.json` | پیاده‌سازی و تست‌شده |
| Android `strings.xml` | `res/values*/strings.xml` | پیاده‌سازی و تست‌شده |
| Ren'Py translation | `game/tl/<lang>/*.rpy` | پیاده‌سازی و تست‌شده |
| Unity AssetBundle، Unreal `.locres`/`.pak`، Godot `.pck` | باینری | برنامه‌ریزی‌شده (مستقیم ویرایش نمی‌شوند) |
| فونت WOFF/WOFF2 | `.woff`, `.woff2` | پشتیبانی نمی‌شود (TTF/OTF/TTC پشتیبانی می‌شود) |

جزئیات کامل و صادقانه‌ی هر قابلیت: [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md)

## راهنمای کوتاه موتورها

| موتور | استخراج / برگرداندن |
|---|---|
| **Unity** | XUnity.AutoTranslator متن‌ها را در فایل `key=value` می‌ریزد (پشتیبانی مستقیم)؛ برای assetها از UABEA. فونت باید حروف فارسی داشته باشد. |
| **Unreal** | `.locres` را با UnrealLocres به CSV و برگشت تبدیل کنید؛ `.pak` با repak/UnrealPak. |
| **Ren'Py** | فایل‌های `game/tl/<lang>/*.rpy` با آداپتور اختصاصی پشتیبانی می‌شوند؛ فقط متن داخل `old`/`new` عوض می‌شود. |
| **RPG Maker** | فایل‌های `www/data/*.json` مستقیم قابل ترجمه‌اند؛ کدهای `\C[1]` و `\V[1]` قفل می‌شوند. |
| **Godot** | ترجمه‌ها معمولاً CSV یا PO هستند؛ برای `.pck` از GDRE Tools استفاده کنید. |
| **Android APK** | `strings.xml` ساده‌ی متنی استخراج و ترجمه می‌شود؛ منابع کامپایل‌شده به `apktool` (اختیاری) نیاز دارند. |

اگر بازی فونت فارسی ندارد، بعد از ترجمه مربع یا علامت سؤال می‌بینید؛ فونت بازی را با فونتی که فارسی دارد (مثل Vazirmatn) عوض کنید.

## امنیت و حریم خصوصی

- سرور فقط روی `127.0.0.1` گوش می‌دهد؛ توکن تصادفی هر اجرا، هدر `X-HT` برای نوشتن، بررسی Host/Origin، CSP سخت‌گیرانه، محدودیت حجم بدنه و آپلود، و لیست سفید فایل‌های استاتیک.
- هیچ telemetry، تبلیغات، حساب کاربری یا بارگذاری خودکار وجود ندارد.
- فایل‌های بازی فقط خوانده می‌شوند؛ خروجی‌ها در پوشه‌ی `exports/` پروژه یا مقصد انتخابی شما نوشته می‌شوند.
- اعمال پچ به‌صورت پیش‌فرض از بازنویسی امتناع می‌کند و قبل از تغییر پشتیبان می‌گیرد.
- این برنامه برای یک کاربر روی دستگاه خودش است، نه سرویس عمومی. جزئیات و محدودیت‌ها: [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md)

## هشدار

دست‌کاری فایل‌های **بازی‌های آنلاین** ممکن است به **بن شدن حساب** بینجامد. این ابزار عمداً هیچ پشتیبانی برای دور زدن DRM یا ضدتقلب ندارد. قوانین و شرایط استفاده‌ی سازنده‌ی بازی را رعایت کنید و فقط روی بازی‌هایی کار کنید که اجازه‌ی تغییر فایل دارید. مسئولیت استفاده با خود شماست.

## تست و مستندات

```bash
python -m unittest discover -s tests
```

تست‌ها از مترجم ساختگی و سرورهای ساختگی استفاده می‌کنند و هیچ API واقعی صدا زده نمی‌شود (84 تست).

- [`docs/RUNNING_GUIDE.md`](docs/RUNNING_GUIDE.md) — راهنمای کامل اجرا و رفع خطاهای ویندوز (فارسی + خلاصه‌ی انگلیسی)
- [`docs/AUTHOR.md`](docs/AUTHOR.md) — سازنده، سایت‌ها و محصولات
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — معماری، ماژول‌ها، ذخیره‌سازی، API
- [`docs/OPEN_SOURCE_RESEARCH.md`](docs/OPEN_SOURCE_RESEARCH.md) — بررسی ۲۴ پروژه‌ی متن‌باز و سیاست لایسنس
- [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) — مدل امنیتی و محدودیت‌ها
- [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md) — وضعیت صادقانه‌ی هر قابلیت
- [`docs/IMPLEMENTATION_ROADMAP.md`](docs/IMPLEMENTATION_ROADMAP.md) — نقشه‌ی راه
- [`docs/IMPLEMENTATION_PROGRESS.md`](docs/IMPLEMENTATION_PROGRESS.md) — گزارش پیشرفت و موارد تأییدنشده
- [`CONTRIBUTING.md`](CONTRIBUTING.md) · [`SECURITY.md`](SECURITY.md) · [`CHANGELOG.md`](CHANGELOG.md)

## سازنده و محصولات

HomiTranslate Studio ساخته‌ی **امیر همایون اسمعیلی** (امیر همایون اسماعیلی) است — برنامه‌نویس و مهندس نرم‌افزار: اپلیکیشن دسکتاپ، اندروید و وب، طراحی بازی و سئوی فنی. کارت «سازنده و محصولات» با همین پیوندها در صفحه‌ی **راهنما**ی خود برنامه هم هست.

- **سایت‌ها:** [سایت شخصی](https://amirhomayoun.ir/) · [همه‌ی پروژه‌ها](https://amirhomayoun.ir/projects/) · [GitHub](https://github.com/amir2139) · [تلگرام](https://t.me/Amir_Homayoun75)
- **پلتفرم‌ها و برنامه‌ها:** [قلم برتر](https://ghalambartar.com/) · [قلم کلاس](https://class.ghalambartar.com/) · [هومی گپ](https://homigap.ghalambartar.com/) · [دفتر معلم](https://daftar.ghalambartar.com/) · [هومی‌ای‌پی‌کا](https://homiapk.ghalambartar.com/) · [هومی‌اپتیمایزر](https://homioptimizer.ghalambartar.com/) · [هومی نت](https://amirhomayoun.ir/projects/hominet/)
- **ابزارهای متن‌باز:** HomiTranslate · [HomiKey](https://amir2139.github.io/HomiKey/) · [HomiShaper](https://amir2139.github.io/HomiShaper/) · [HomiSub](https://amir2139.github.io/HomiSub/) · [HomiInvoice](https://amir2139.github.io/HomiInvoice/) · [HomiBank](https://amir2139.github.io/HomiBank/) · [HomiSort](https://amirhomayoun.ir/projects/homisort/) · [HomiPing](https://amirhomayoun.ir/projects/homiping/) · [HomiCaption](https://github.com/amir2139/HomiCaption)

فهرست کامل با توضیح هر محصول: [`docs/AUTHOR.md`](docs/AUTHOR.md)

لایسنس: MIT

---

<a id="english"></a>

# HomiTranslate Studio (English)

An offline-first, privacy-first game localization studio for Windows games and Android APKs with first-class Persian/RTL support. Python 3.9+ standard library only — no pip install, no CDN, no build step. The UI is a local single-page web app served on `127.0.0.1` only.

> Version: `0.2.0` (branch `feat/studio-v2`) · MIT license · Honest per-feature status in [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md)

## Screenshots

Real captures from the running app with a demo project (Chromium); see the Persian section above for the gallery in [`docs/screenshots/`](docs/screenshots/).

## Features

- **Multi-file projects** — one folder per project under `.homitranslate/projects/<id>/` with SQLite (`project.db`), translation memory (`tm.db`), exports and backups. Source game files are never modified.
- **Translation editor** — file/line list, search and status filters, edit/approve lines, notes, bulk status changes, TM suggestions, per-line QA issues, single-line retranslate.
- **Translation memory** — exact/fuzzy search, approval, add/delete, CSV import/export, record from project.
- **Glossary** — seven entry kinds, case sensitivity, candidate extraction, AI translation of empty terms, CSV import/export.
- **QA center** — deterministic offline rules for placeholders, markup, empty/untranslated text, required/forbidden terms, Persian rules and duplicate conflicts, with severities and auto-fix preview/apply.
- **Manual packets** — copy-ready numbered prompts for any chat site, paste answers back, merge with validation and a remaining-lines report.
- **Export & patch** — exported files, `texts.csv`, `glossary.csv`, `qa.json`, `qa.csv`, `tm.csv`, full project, or `.htpatch.zip`; inspect/apply/rollback with SHA-256 verification and backups.
- **Persian & RTL studio** — check and auto-fix Persian letters, ZWNJ, digits, punctuation, bidi runs; optional visual shaping for engines without Arabic shaping.
- **Font studio** — Persian glyph coverage, Arabic GSUB shaping, OS/2 fsType embedding and license metadata using a stdlib parser.
- **OCR studio** — optional Tesseract status/languages, detailed recognition with word confidences, optional Persian analysis.
- **Providers** — Ollama, llama.cpp/OpenAI-compatible, OpenAI-compatible cloud APIs, Argos (optional), manual and mock; connection test, read-only model listing, secret-safe settings.
- **Tools status** — detects optional user-installed tools (`apktool`, `aapt`, `adb`, `tesseract`, `msgfmt`, `java`, ...) with versions and install hints; never downloads or installs anything.
- **Android** — read-only APK inspection, engine/ABI/resource detection, plain-text `res/values*/strings.xml` extraction; optional apktool/signing wrappers when the tools exist.
- **Engine detection and folder scan** — read-only heuristics for Ren'Py, Unity, Unreal, Godot, RPG Maker, Android and gettext.
- **UI** — RTL-first Persian by default, English available, dark/light themes, responsive, no external assets.
- **Backward compatibility** — the original single-file CLI/API (`translate`, `manual`, `export`, `glossary`, ...) is kept.

## Install & run

Three ways to run it — full step-by-step Windows guide and troubleshooting: [`docs/RUNNING_GUIDE.md`](docs/RUNNING_GUIDE.md).

1. **`HomiTranslate.exe` (easiest, no Python or Git needed)** — download it from the [latest release](https://github.com/amir2139/HomiTranslate/releases/latest), put it in a writable folder such as `D:\HomiTranslate`, and double-click it. A console window opens the app at `http://127.0.0.1:8765/` in your browser. Keep the console open while using it; close it (or Ctrl+C) to stop. The exe is unsigned, so SmartScreen may ask for **More info → Run anyway**. Settings and projects are stored next to the exe.
2. **ZIP download (no Git)** — on GitHub click **Code → Download ZIP**, extract it, install Python 3.9+ from python.org with **"Add python.exe to PATH"** checked, then double-click `Start-HomiTranslate.bat` (or run `python homitranslate.py serve` / `py -3 homitranslate.py serve` in that folder).
3. **Git clone** — if you have Git:

```bash
git clone https://github.com/amir2139/HomiTranslate.git
cd HomiTranslate
python homitranslate.py serve
```

The browser opens at `http://127.0.0.1:8765` (next free port if busy). Options: `--port 8765`, `--no-browser`.

> **If you see `git is not recognized`, `Cannot find path ...\HomiTranslate` or `can't open file ...\homitranslate.py`:** Git was not installed and the commands ran from the wrong folder (for example `C:\WINDOWS\system32`). Use option 1 (exe), or download the ZIP (option 2) and open the terminal inside the extracted folder that contains `homitranslate.py`. All common errors are covered in [`docs/RUNNING_GUIDE.md`](docs/RUNNING_GUIDE.md). See the Persian section for CLI examples (`project`, `detect`, `scan`, `tools`, `fonts`, `persian`, `apk`, `tm`, and the legacy single-file commands).

## Translation methods

| Method | Needs | Best for |
|---|---|---|
| **Local (Ollama)** | Ollama at `http://127.0.0.1:11434` and a GPU | big files, free and offline |
| **llama.cpp / OpenAI-compatible** | local or cloud base URL, key if needed, model | flexibility and quality |
| **Argos Translate** (optional) | Python package installed by you | offline baseline without an LLM |
| **Manual (no model)** | any free chat site | small files, no key |
| **Mock** | nothing | demos and automated tests |

- API keys live only in `config.local.json` (git-ignored; see `config.example.json`) and are never returned by the UI/API.
- Model downloads (`ollama pull`) happen only on your explicit command.
- Cloud endpoints send game text off your machine; the UI warns clearly. Use local Ollama/llama.cpp or manual mode for full privacy.

## Supported formats

Plain text, CSV/TSV, gettext PO/POT, `key=value` (XUnity.AutoTranslator/ini/properties), nested JSON, RPG Maker MV/MZ JSON, Android `strings.xml` and Ren'Py `game/tl/<lang>/*.rpy` are implemented and tested. Binary formats (Unity AssetBundle, Unreal `.locres`/`.pak`, Godot `.pck`) are planned and not edited directly. WOFF/WOFF2 fonts are unsupported (TTF/OTF/TTC work). See [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md) for the honest matrix, including items that are implemented but unverified with real models/tools.

## Security & privacy

Loopback-only server, per-process token, `X-HT` header for writes, Host/Origin checks, strict CSP, body/upload limits and a static asset whitelist. No telemetry, ads, accounts or automatic uploads. Source files are read-only; patch apply refuses overwrites by default and creates backups. Single-user local tool, not a public service — see [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md).

## Warning

Modifying the files of **online games** can get your **account banned**. This tool intentionally has no DRM/anti-cheat bypass. Respect the game developer's terms and only modify games where file changes are allowed. Use at your own risk.

## Tests & docs

```bash
python -m unittest discover -s tests
```

Tests use fake translators/servers; no real API is called (84 tests). Documentation: [`docs/RUNNING_GUIDE.md`](docs/RUNNING_GUIDE.md), [`docs/AUTHOR.md`](docs/AUTHOR.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/OPEN_SOURCE_RESEARCH.md`](docs/OPEN_SOURCE_RESEARCH.md), [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md), [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md), [`docs/IMPLEMENTATION_ROADMAP.md`](docs/IMPLEMENTATION_ROADMAP.md), [`docs/IMPLEMENTATION_PROGRESS.md`](docs/IMPLEMENTATION_PROGRESS.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md), [`CHANGELOG.md`](CHANGELOG.md).

## Author & products

HomiTranslate Studio is built by **Amir Homayoun Esmaeili** (امیر همایون اسمعیلی), a programmer and software engineer working on desktop, Android and web apps, game design and technical SEO. The same links appear in the app's **Help** page under "Author & products".

- **Sites:** [personal site](https://amirhomayoun.ir/) · [all projects](https://amirhomayoun.ir/projects/) · [GitHub](https://github.com/amir2139) · [Telegram](https://t.me/Amir_Homayoun75)
- **Platforms & apps:** [Ghalam Bartar](https://ghalambartar.com/) · [Qalam Class](https://class.ghalambartar.com/) · [HomiGAP](https://homigap.ghalambartar.com/) · [Daftar-e Moallem](https://daftar.ghalambartar.com/) · [HomiAPK](https://homiapk.ghalambartar.com/) · [HomiOptimizer](https://homioptimizer.ghalambartar.com/) · [HomiNET](https://amirhomayoun.ir/projects/hominet/)
- **Open-source tools:** HomiTranslate · [HomiKey](https://amir2139.github.io/HomiKey/) · [HomiShaper](https://amir2139.github.io/HomiShaper/) · [HomiSub](https://amir2139.github.io/HomiSub/) · [HomiInvoice](https://amir2139.github.io/HomiInvoice/) · [HomiBank](https://amir2139.github.io/HomiBank/) · [HomiSort](https://amirhomayoun.ir/projects/homisort/) · [HomiPing](https://amirhomayoun.ir/projects/homiping/) · [HomiCaption](https://github.com/amir2139/HomiCaption)

Full product table with descriptions: [`docs/AUTHOR.md`](docs/AUTHOR.md).

License: MIT
