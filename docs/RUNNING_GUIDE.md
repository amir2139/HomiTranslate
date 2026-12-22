# راهنمای کامل اجرای HomiTranslate Studio

این راهنما برای کسانی نوشته شده که تازه می‌خواهند برنامه را اجرا کنند و ممکن است با خطاهایی مثل
`git is not recognized`، `Cannot find path`، `python is not recognized` یا
`can't open file '...\\homitranslate.py'` روبه‌رو شوند.

> خلاصه: **سه راه** برای اجرا وجود دارد — فایل `HomiTranslate.exe` (بدون نیاز به نصب چیزی)،
> دانلود ZIP و اجرای سورس با پایتون (بدون Git)، یا `git clone` (نیازمند Git).
> هیچ‌کدام به `pip install`، Node.js، دسترسی Administrator یا اینترنت برای رابط کاربری نیاز ندارند.

## کدام روش را انتخاب کنم؟

| روش | نیازها | مناسب برای |
|---|---|---|
| **۱. فایل `HomiTranslate.exe`** | فقط ویندوز ۱۰/۱۱ (64 بیتی) | ساده‌ترین راه؛ بدون نصب پایتون، Git یا هیچ چیز دیگر |
| **۲. دانلود ZIP سورس** | Python 3.9+ | اگر Git ندارید یا نمی‌خواهید نصب کنید |
| **۳. Git clone** | Git + Python 3.9+ | توسعه‌دهنده‌ها و کسانی که Git دارند |

---

## روش ۱ — اجرای فایل `HomiTranslate.exe` (ساده‌ترین)

1. وارد صفحه‌ی Releases شوید:
   <https://github.com/amir2139/HomiTranslate/releases/latest>
2. فایل **`HomiTranslate.exe`** را دانلود کنید.
3. یک پوشه‌ی معمولی و قابل‌نوشتن بسازید؛ مثلاً `D:\HomiTranslate` یا `Documents\HomiTranslate`.
   فایل exe را **از داخل ZIP اجرا نکنید** و آن را در `C:\Program Files` نگذارید (آنجا اجازه‌ی
   ساخت فایل تنظیمات و پروژه‌ها را ندارد).
4. روی `HomiTranslate.exe` دوبار کلیک کنید. پنجره‌ی مشکی (Console) باز می‌شود که چیزی شبیه این
   نشان می‌دهد:

   ```
   HomiTranslate Studio running at http://127.0.0.1:8765/ (Ctrl+C to quit)
   ```

   و مرورگر شما به‌طور خودکار باز می‌شود. اگر باز نشد، همان آدرس چاپ‌شده را در مرورگر کپی کنید.
5. **تا وقتی از برنامه استفاده می‌کنید، پنجره‌ی Console را باز نگه دارید.** برای بستن برنامه، در
   همان پنجره `Ctrl+C` بزنید یا پنجره را ببندید.

نکته‌ها:

- ویندوز ممکن است بار اول هشدار **Windows protected your PC** (SmartScreen) نشان دهد، چون فایل
  امضای دیجیتال تجاری ندارد. اگر آن را از همین صفحه‌ی رسمی Releases دانلود کرده‌اید:
  `More info` → `Run anyway`. اگر از منبع دیگری گرفته‌اید، اجرا نکنید.
- کنار exe دو چیز ساخته می‌شود: `config.local.json` (تنظیمات و کلید API) و پوشه‌ی
  `.homitranslate` (پروژه‌ها، آرشیوها، کش). این دو را می‌توانید کپی/پشتیبان‌گیری کنید.
  اگر exe را جابه‌جا کنید، این دو را هم همراهش ببرید.
- exe نسخه‌ی `0.2.0` است و هم رابط وب و هم دستورات خط فرمان را دارد، مثلاً:
  `HomiTranslate.exe --help` یا `HomiTranslate.exe project list`.
- exe روی ویندوز ۱۰/۱۱ ۶۴ بیتی ساخته شده و **بدون امضای دیجیتال** است. اگر سازمان شما اجرای
  فایل‌های بدون امضا را مسدود می‌کند، از روش ۲ یا ۳ (اجرای سورس با پایتون) استفاده کنید.

---

## روش ۲ — دانلود ZIP بدون نیاز به Git

اگر Git ندارید یا خطای `git : The term 'git' is not recognized...` گرفته‌اید، اصلاً به Git نیاز
ندارید:

1. صفحه‌ی مخزن را باز کنید: <https://github.com/amir2139/HomiTranslate>
2. روی دکمه‌ی سبز **Code** بزنید → **Download ZIP**.
3. فایل ZIP را از حالت فشرده خارج کنید (راست‌کلیک → Extract All). پوشه‌ای که باز می‌شود باید شامل
   فایل `homitranslate.py` و پوشه‌ی `htcore` باشد.
4. **Python 3.9 یا جدیدتر** را نصب کنید (بخش [نصب پایتون](#نصب-پایتون) را ببینید).
5. ساده‌ترین راه: روی **`Start-HomiTranslate.bat`** در همان پوشه دوبار کلیک کنید.

   یا اگر می‌خواهید از ترمینال اجرا کنید: در همان پوشه (نه در `C:\Windows\System32`!) PowerShell
   یا CMD باز کنید و بزنید:

   ```powershell
   python homitranslate.py serve
   ```

   اگر دستور `python` کار نکرد، `py -3 homitranslate.py serve` را امتحان کنید.
6. مرورگر روی `http://127.0.0.1:8765/` باز می‌شود. اگر پورت ۸۷۶۵ مشغول باشد، برنامه خودکار پورت
   آزاد بعدی را انتخاب می‌کند؛ آدرس چاپ‌شده در پنجره را ببینید.

### چطور ترمینال را در پوشه‌ی درست باز کنم؟

- در File Explorer وارد پوشه‌ای شوید که `homitranslate.py` در آن است.
- در نوار آدرس Explorer کلیک کنید، تایپ کنید `powershell` و Enter بزنید؛ یا
  `Shift` + راست‌کلیک در فضای خالی پوشه → **Open PowerShell window here**.
- یا در PowerShell مسیر دقیق را `cd` کنید (اگر فاصله دارد داخل کوتیشن بگذارید):

  ```powershell
  cd "D:\Games\HomiTranslate"
  Get-ChildItem homitranslate.py   # باید فایل را نشان دهد
  python homitranslate.py serve
  ```

---

## روش ۳ — Git clone (برای کسانی که Git دارند)

1. Git for Windows را از <https://git-scm.com/download/win> نصب کنید (گزینه‌های پیش‌فرض کافی است).
2. **پنجره‌ی PowerShell را ببندید و دوباره باز کنید** تا PATH به‌روز شود، سپس بررسی کنید:

   ```powershell
   git --version
   ```

   اگر هنوز `git is not recognized` می‌گوید، Git را دوباره نصب کنید و مطمئن شوید گزینه‌ی
   «Git from the command line and also from 3rd-party software» انتخاب شده است.
3. پوشه‌ای برای پروژه انتخاب کنید و دستورها را **خط‌به‌خط** اجرا کنید:

   ```powershell
   cd D:\Games
   git clone https://github.com/amir2139/HomiTranslate.git
   cd HomiTranslate
   python homitranslate.py serve
   ```

4. اگر خطای `python` گرفتید، به بخش بعد بروید. اگر Git ندارید یا نصبش سخت است، همان روش ۲ (ZIP)
   یا روش ۱ (exe) را انتخاب کنید.

---

## نصب پایتون

1. از <https://www.python.org/downloads/windows/> نسخه‌ی **Python 3.12 (64-bit)** یا هر نسخه‌ی
   `3.9` یا بالاتر را دانلود کنید (نسخه‌های 3.9 تا 3.14 پشتیبانی می‌شوند).
2. در صفحه‌ی اول نصب، **حتماً تیک `Add python.exe to PATH` را بزنید** و بعد `Install Now`.
3. ترمینال را ببندید و دوباره باز کنید و بررسی کنید:

   ```powershell
   python --version
   ```

   اگر این دستور کار نکرد:

   ```powershell
   py --version
   ```

   اگر `py` کار کرد، در همه‌ی دستورهای این راهنما به‌جای `python` از `py -3` استفاده کنید
   (مثلاً `py -3 homitranslate.py serve`).

### اگر `python` پنجره‌ی Microsoft Store را باز کرد

این کار «میان‌بر ساختگی» ویندوز است. یکی از این کارها را انجام دهید:

- پایتون را از python.org نصب کنید و تیک `Add python.exe to PATH` را بزنید؛ یا
- `py -3` را به‌جای `python` استفاده کنید؛ یا
- در ویندوز: **Settings → Apps → Advanced app settings → App execution aliases**، دو گزینه‌ی
  `python.exe` و `python3.exe` را خاموش کنید.

### بررسی نهایی نصب

```powershell
python --version        # باید Python 3.9+ را نشان دهد
python -c "import sys; print(sys.version)"
```

نیازی به `pip install` هیچ بسته‌ای نیست. HomiTranslate فقط از کتابخانه‌ی استاندارد پایتون استفاده
می‌کند.

---

## بعد از اجرا

- آدرس پیش‌فرض: `http://127.0.0.1:8765/` — اگر این پورت مشغول باشد، برنامه پورت بعدی را می‌گیرد و
  آدرس در پنجره‌ی Console چاپ می‌شود.
- برای بستن: در پنجره‌ی Console `Ctrl+C` بزنید یا پنجره را ببندید.
- گزینه‌های `serve`:

  ```powershell
  python homitranslate.py serve --no-browser          # مرورگر را خودکار باز نکن
  python homitranslate.py serve --port 9000           # پورت دلخواه
  ```

- برای کار با هوش مصنوعی، **Ollama** یا یک سرویس سازگار با OpenAI را جداگانه نصب/تنظیم کنید، یا
  از حالت **دستی (Manual packets)** بدون مدل استفاده کنید. اجرای رابط کاربری و ویرایشگر، QA،
  واژه‌نامه و حافظه‌ی ترجمه بدون نصب هیچ مدلی کار می‌کند.
- ابزارهای اختیاری مثل `apktool`، `tesseract` و `adb` را فقط در صورت نیاز جداگانه نصب کنید؛ برنامه
  هیچ‌وقت خودش چیزی دانلود یا نصب نمی‌کند.

### داده‌ها کجا ذخیره می‌شوند؟

- در حالت سورس: `config.local.json` و پوشه‌ی `.homitranslate` در همان پوشه‌ی پروژه (کنار
  `homitranslate.py`).
- در حالت exe: `config.local.json` و پوشه‌ی `.homitranslate` کنار `HomiTranslate.exe`.
- فایل‌های اصلی بازی هرگز تغییر نمی‌کنند؛ خروجی‌ها در `.homitranslate/projects/<project>/exports`
  یا مقصدی که خودتان انتخاب می‌کنید نوشته می‌شوند.
- کلید API فقط در `config.local.json` می‌ماند و این فایل در `.gitignore` است.

---

## رفع خطاهای رایج (مخصوصاً روی ویندوز)

| پیام خطا یا مشکل | علت | راه‌حل |
|---|---|---|
| `git : The term 'git' is not recognized as the name of a cmdlet...` | Git نصب نیست یا در PATH نیست | یا Git for Windows را از git-scm.com نصب کنید و ترمینال را دوباره باز کنید، یا **اصلاً به Git نیاز ندارید**: ZIP دانلود کنید (روش ۲) یا از exe استفاده کنید (روش ۱). |
| `cd : Cannot find path 'C:\WINDOWS\system32\HomiTranslate' because it does not exist.` | اول `git clone` شکست خورده و پوشه ساخته نشده؛ یا مسیر اشتباه است | ابتدا clone یا Extract ZIP را کامل انجام دهید، سپس با `cd` به مسیر واقعی همان پوشه بروید. با `Get-ChildItem` مطمئن شوید `homitranslate.py` را می‌بینید. |
| `python.exe: can't open file 'C:\WINDOWS\system32\homitranslate.py': [Errno 2] No such file or directory` | دستور را در پوشه‌ی اشتباه اجرا کرده‌اید (پوشه‌ی پروژه باز نیست) | اول `cd "مسیر\پوشه\HomiTranslate"` سپس `python homitranslate.py serve`. یا در Explorer داخل پوشه‌ی پروژه PowerShell باز کنید، یا `Start-HomiTranslate.bat` را دوبار کلیک کنید. |
| `python : The term 'python' is not recognized...` | پایتون نصب نیست یا `Add to PATH` زده نشده | پایتون را از python.org با تیک `Add python.exe to PATH` نصب کنید، یا `py -3` را امتحان کنید، یا از exe استفاده کنید. |
| تایپ `python` پنجره‌ی Microsoft Store را باز می‌کند | میان‌بر ساختگی ویندوز | پایتون واقعی را نصب کنید، `py -3` را امتحان کنید، یا App execution aliases را خاموش کنید (بخش نصب پایتون). |
| `No module named 'htcore'` یا خطای مشابه | فایل `homitranslate.py` را از پوشه‌ی پروژه جدا کرده‌اید یا داخل ZIP اجرا می‌کنید | کل پوشه (شامل `htcore`) را از حالت فشرده خارج کنید و از همان پوشه اجرا کنید. |
| مرورگر باز نمی‌شود | مرورگر پیش‌فرض باز نشد یا پنجره‌ی Console بسته شده | Console باید باز بماند؛ آدرس چاپ‌شده مثل `http://127.0.0.1:8765/` را دستی در مرورگر باز کنید. |
| `Address already in use` یا پورت مشغول | برنامه‌ی دیگری روی ۸۷۶۵ است | برنامه خودش پورت آزاد بعدی را می‌گیرد؛ آدرس چاپ‌شده را باز کنید یا `--port 8766` بدهید. |
| هشدار SmartScreen / آنتی‌ویروس برای exe | exe امضای دیجیتال تجاری ندارد | اگر از صفحه‌ی رسمی Releases دانلود کرده‌اید: More info → Run anyway. در غیر این صورت اجرا نکنید. می‌توانید از سورس با پایتون اجرا کنید. |
| خطای دسترسی / نمی‌تواند `config.local.json` بسازد | پوشه‌ی برنامه فقط‌خواندنی است (مثل Program Files) | پوشه را به مسیر قابل‌نوشتن مثل `D:\HomiTranslate` یا Documents منتقل کنید. Administrator لازم نیست. |
| `ollama` connection refused یا خطای اتصال مدل | Ollama نصب/روشن نیست یا آدرس اشتباه است | یا Ollama را جداگانه نصب و اجرا کنید و مدل را `ollama pull` کنید، یا در Providers & settings سرویس دیگری تنظیم کنید، یا از **Manual packets** استفاده کنید. |
| اجرای اسکریپت PowerShell مسدود است | ExecutionPolicy | برای ساخت exe: `powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1`. برای اجرای برنامه نیازی به اسکریپت PowerShell نیست؛ از `python homitranslate.py serve` یا `Start-HomiTranslate.bat` استفاده کنید. |
| متن فارسی در پنجره‌ی CMD/PowerShell قدیمی به‌هم‌ریخته است | کدپیج کنسول | خروجی اصلی برنامه در مرورگر است؛ برای خط فرمان می‌توانید `chcp 65001` بزنید یا از Windows Terminal / PowerShell 7 استفاده کنید. |

### چرا پیام‌های بالا را دیدم؟ (خلاصه‌ی تصویر خطا)

تصویری که خطای `git is not recognized` و سپس `Cannot find path` و
`can't open file 'C:\WINDOWS\system32\homitranslate.py'` را نشان می‌دهد، دقیقاً به این معناست که:

1. Git نصب نبوده، پس `git clone` هیچ پوشه‌ای نساخته؛
2. در نتیجه `cd HomiTranslate` شکست خورده و هنوز در `C:\WINDOWS\system32` هستید؛
3. در نتیجه `python homitranslate.py` به‌دنبال فایلی در `system32` می‌گردد.

راه‌حل: یا **exe** را از Releases بگیرید، یا **ZIP** را دانلود و Extract کنید و بعد در همان پوشه
`Start-HomiTranslate.bat` را اجرا کنید (یا `python homitranslate.py serve` بزنید)، یا Git و Python
را نصب کنید و مراحل روش ۳ را دقیقاً دنبال کنید.

---

## ساخت exe از سورس (برای توسعه‌دهنده‌ها)

اگر می‌خواهید خودتان exe بسازید:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

- اسکریپت یک محیط مجازی موقت در `%TEMP%\homitranslate-build-venv` می‌سازد و PyInstaller را فقط
  داخل همان نصب می‌کند (هیچ چیزی در پایتون سیستمی نصب نمی‌شود).
- خروجی: `dist\HomiTranslate.exe` (تک‌فایل، شامل پایتون و رابط کاربری؛ نیاز به نصب پایتون روی
  سیستم مقصد ندارد).
- فایل `HomiTranslate.spec` مشخص می‌کند چه فایل‌هایی (پوشه‌ی `htcore/ui`) داخل exe قرار بگیرند.
- PyInstaller فقط ابزار build است؛ کد برنامه همچنان MIT و فقط استاندارد پایتون است.
- exe بدون امضای دیجیتال ساخته می‌شود.

---

## تست‌ها و بررسی سلامت نصب

```powershell
python -m unittest discover -s tests
python homitranslate.py tools
```

- تست‌ها با مترجم و سرور ساختگی اجرا می‌شوند و به اینترنت یا کلید API نیاز ندارند.
- `tools` نشان می‌دهد کدام ابزارهای اختیاری (apktool، tesseract، ...) روی سیستم شما پیدا شده‌اند.

---

## Quick guide (English)

1. **Easiest:** download `HomiTranslate.exe` from the
   [latest release](https://github.com/amir2139/HomiTranslate/releases/latest), put it in a writable
   folder such as `D:\HomiTranslate`, and double-click it. A console window opens the app in your
   browser at `http://127.0.0.1:8765/`. Keep the console open; close it (or Ctrl+C) to stop.
   The exe is unsigned, so SmartScreen may ask for **More info → Run anyway**.
2. **No Git:** on GitHub use **Code → Download ZIP**, extract it, install Python 3.9+ from
   python.org with **"Add python.exe to PATH"** checked, then run `Start-HomiTranslate.bat` or open a
   terminal in the extracted folder (the one containing `homitranslate.py`) and run
   `python homitranslate.py serve` (or `py -3 homitranslate.py serve`).
3. **With Git:** install Git for Windows and Python, reopen PowerShell, then:

   ```powershell
   git clone https://github.com/amir2139/HomiTranslate.git
   cd HomiTranslate
   python homitranslate.py serve
   ```

4. **Common errors:**
   - `git is not recognized` → install Git **or skip Git** and use the exe / ZIP.
   - `Cannot find path ...\HomiTranslate` → the clone/extract did not happen; do step 1 or 2 first.
   - `can't open file ...\homitranslate.py` → your terminal is in the wrong folder. `cd` into the
     folder that contains `homitranslate.py`, or use `Start-HomiTranslate.bat`.
   - `python is not recognized` / Microsoft Store opens → install Python with PATH enabled or use
     `py -3`; or just use the exe.
5. No `pip install`, Node.js, admin rights or internet connection is required to run the app.
