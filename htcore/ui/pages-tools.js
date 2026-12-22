/* HomiTranslate Studio - Persian & RTL, Font studio, OCR studio, Patch tools */
(function () {
  "use strict";
  var HT = window.HT, S = HT.state, esc = HT.esc, icon = HT.icon, L = HT.L;

  // ================================================================== Persian & RTL page
  function runsHtml(runs) {
    if (!runs || !runs.length) return '<span class="tiny faint">' + esc(L("متنی نیست", "No text")) + "</span>";
    return runs.map(function (r) {
      var d = r.dir === "R" ? "rtl" : r.dir === "L" ? "ltr" : "auto";
      var cls = r.dir === "R" ? "chip accent" : r.dir === "L" ? "chip info" : "chip";
      return '<span class="' + cls + '" dir="' + d + '" title="' + esc(r.dir) + '">' + esc(r.text) + "</span>";
    }).join(" ");
  }
  function issuesHtml(issues) {
    if (!issues || !issues.length) return '<div class="alert-strip ok" style="margin:0">' + icon("check", 18) + '<div class="grow">' + esc(L("ایرادی یافت نشد.", "No issues found.")) + "</div></div>";
    return '<div class="issue-list">' + issues.map(function (i) {
      return '<div class="issue ' + esc(i.severity) + '"><span class="sev">' + icon("alert", 14) + '</span><div class="grow">' + esc(i.message) +
        '<div class="tiny faint mono">' + esc(i.code) + (i.index != null ? " · @" + esc(i.index) : "") + (i.fixable ? " · " + esc(L("قابل اصلاح خودکار", "auto-fixable")) : "") + "</div></div></div>";
    }).join("") + "</div>";
  }
  function faSummary(rep) {
    return '<div class="row wrap gap-sm">' +
      '<span class="chip ' + (rep.persian ? "ok" : "") + '">' + esc(L("فارسی", "Persian")) + ": " + esc(rep.persian ? L("بله", "yes") : L("خیر", "no")) + "</span>" +
      '<span class="chip ' + (rep.rtl ? "accent" : "") + '">' + esc(L("راست‌به‌چپ", "RTL")) + ": " + esc(rep.rtl ? L("بله", "yes") : L("خیر", "no")) + "</span>" +
      '<span class="chip ' + (rep.ltr ? "info" : "") + '">' + esc(L("چپ‌به‌راست", "LTR")) + ": " + esc(rep.ltr ? L("بله", "yes") : L("خیر", "no")) + "</span>" +
      '<span class="chip">' + esc(L("نسبت فارسی", "Persian ratio")) + ": " + HT.num(Math.round((rep.persian_ratio || 0) * 100)) + "%</span>" +
      '<span class="chip">' + esc(L("ایرادها", "Issues")) + ": " + HT.num((rep.issues || []).length) + "</span>" +
      "</div>";
  }

  HT.pages.persian = async function (view) {
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("فارسی و RTL", "Persian & RTL")) + '</h1><div class="lead">' +
      esc(L("بررسی و اصلاح متن فارسی پیش از خروجی: نویسه‌های عربی، فاصله‌ها، نیم‌فاصله، اعداد و جهت‌نمایی. این ابزار فقط تحلیل می‌کند و چیزی را در پروژه یا بازی تغییر نمی‌دهد.", "Inspect and fix Persian text before export: Arabic characters, spaces, ZWNJ, digits and direction. This tool only analyzes text and never changes your project or game files.")) + "</div></div></div>" +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("persian", 18) + esc(L("متن ورودی", "Input text")) + "</div>" +
      '<textarea class="textarea" id="fa-input" rows="8" dir="auto" placeholder="' + esc(L("متن فارسی یا ترکیبی را اینجا بچسبانید...", "Paste Persian or mixed text here...")) + '"></textarea>' +
      '<div class="row wrap gap-sm mt">' +
      '<button type="button" class="btn primary" id="fa-check">' + icon("search", 15) + esc(L("بررسی متن", "Check text")) + "</button>" +
      '<button type="button" class="btn" id="fa-fix">' + icon("wand", 15) + esc(L("اصلاح خودکار در کادر", "Auto-fix in box")) + "</button>" +
      '<label class="check"><input type="checkbox" id="fa-each"> ' + esc(L("هر خط جداگانه بررسی شود", "Analyze each line separately")) + "</label>" +
      '<span class="grow"></span><button type="button" class="btn ghost sm" id="fa-clear">' + esc(L("پاک کردن", "Clear")) + "</button>" +
      "</div></div>" +
      '<div id="fa-out"></div></div>' +
      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("قواعد بررسی‌شده", "Rules checked")) + "</div>" +
      '<ul class="list-clean col gap-sm small muted" style="line-height:1.9">' +
      "<li>• " + esc(L("ی و ک عربی به‌جای ی و ک فارسی", "Arabic yeh/kaf instead of Persian yeh/kaf")) + "</li>" +
      "<li>• " + esc(L("فاصله‌های تکراری، فاصله اضافه در ابتدا/انتها و قبل از علائم", "Repeated spaces, leading/trailing spaces and space before punctuation")) + "</li>" +
      "<li>• " + esc(L("نیم‌فاصله (ZWNJ) و کاراکترهای کنترلی جهت‌نمایی", "ZWNJ and bidirectional control characters")) + "</li>" +
      "<li>• " + esc(L("اعداد فارسی/عربی و ارقام ترکیبی", "Persian/Arabic digits and mixed numerals")) + "</li>" +
      "<li>• " + esc(L("خطوط خالی، placeholderها و متن‌های نامعتبر", "Empty lines, placeholders and broken text")) + "</li>" +
      "</ul></div>" +
      '<div class="card"><div class="card-title">' + icon("persian", 18) + esc(L("خروجی نمونه", "Sample")) + "</div>" +
      '<div class="small muted mb">' + esc(L("متن نمونه با خطا:", "Sample text with issues:")) + '</div>' +
      '<div class="code" style="direction:rtl;text-align:right">علي  از دريا آمد!</div>' +
      '<button type="button" class="btn sm mt" id="fa-sample">' + esc(L("قرار دادن متن نمونه", "Insert sample text")) + "</button></div>" +
      "</div></div>";

    var ta = view.querySelector("#fa-input");
    var out = view.querySelector("#fa-out");
    view.querySelector("#fa-clear").addEventListener("click", function () { ta.value = ""; out.innerHTML = ""; ta.focus(); });
    view.querySelector("#fa-sample").addEventListener("click", function () { ta.value = "علي  از دريا آمد!\nسلام دنيا"; ta.focus(); });
    if (sessionStorage.getItem("ht-fa-text")) { ta.value = sessionStorage.getItem("ht-fa-text"); sessionStorage.removeItem("ht-fa-text"); }

    function showReport(rep) {
      out.innerHTML = '<div class="card"><div class="card-title">' + icon("qa", 18) + esc(L("نتیجه بررسی", "Analysis result")) + "</div>" +
        faSummary(rep) +
        '<div class="mt"><div class="label mb">' + esc(L("تقسیم‌بندی جهت‌ها", "Bidirectional runs")) + '</div><div class="row wrap gap-sm">' + runsHtml(rep.runs) + "</div></div>" +
        '<div class="mt"><div class="label mb">' + esc(L("ایرادها", "Issues")) + "</div>" + issuesHtml(rep.issues) + "</div>" +
        (rep.normalized && rep.normalized !== rep.text ? '<div class="mt"><div class="label mb">' + esc(L("متن پیشنهادی پس از اصلاح خودکار", "Suggested text after auto-fix")) +
          '</div><div class="diff"><div class="before" dir="auto">' + esc(rep.text) + '</div><div class="after" dir="auto">' + esc(rep.normalized) + "</div></div>" +
          '<button type="button" class="btn primary sm mt" id="fa-apply">' + icon("check", 14) + esc(L("اعمال در کادر", "Apply to input")) + "</button></div>" : "") +
        "</div>";
      var ap = out.querySelector("#fa-apply");
      if (ap) ap.addEventListener("click", function () { ta.value = rep.normalized; ta.focus(); });
    }

    view.querySelector("#fa-check").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var text = ta.value;
      if (!text.trim()) { HT.toast(L("متنی وارد نشده است", "Enter some text"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var each = view.querySelector("#fa-each").checked;
        var rep = await HT.api("persian/check", { body: { text: text, target: (S.cfg && S.cfg.target) || "fa", lines: each } });
        if (each) {
          out.innerHTML = '<div class="card"><div class="card-title">' + icon("qa", 18) + esc(L("نتیجه بررسی خط‌به‌خط", "Line-by-line result")) + "</div>" +
            '<div class="col gap-sm">' + (rep.lines || []).map(function (ln, i) {
              return '<div class="issue ' + esc(ln.issues && ln.issues.length ? (ln.issues[0].severity) : "info") + '"><span class="sev">' + HT.num(i + 1) + '</span><div class="grow"><div dir="auto">' + esc(ln.text) + "</div>" +
                (ln.issues && ln.issues.length ? '<div class="tiny muted mt-sm">' + ln.issues.map(function (x) { return esc(x.message); }).join(" · ") + "</div>" : '<div class="tiny faint">' + esc(L("سالم", "OK")) + "</div>") + "</div></div>";
            }).join("") + "</div></div>";
        } else showReport(rep);
      });
    });
    view.querySelector("#fa-fix").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var text = ta.value;
      if (!text.trim()) { HT.toast(L("متنی وارد نشده است", "Enter some text"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res = await HT.api("persian/fix", { body: { text: text, target: (S.cfg && S.cfg.target) || "fa" } });
        ta.value = res.text;
        showReport(res.report || { text: res.text, persian: true, rtl: true, ltr: false, persian_ratio: 1, issues: [], runs: [], normalized: res.text });
        HT.toast(res.applied && res.applied.length ? L("اصلاح شد: ", "Fixed: ") + res.applied.join(", ") : L("تغییری لازم نبود", "Nothing to fix"), "ok", 5000);
      });
    });
    ta.focus();
  };

  // ================================================================== Font studio page
  function embedChip(e) {
    var cls = e === "installable" ? "ok" : e === "restricted" ? "bad" : e === "unknown" ? "" : "warn";
    return '<span class="chip ' + cls + '">' + esc(e || "unknown") + "</span>";
  }
  function fontSummaryRow(f) {
    var p = f.persian || {};
    var pct = p.percent || 0;
    return '<tr data-font="' + esc(f.rel_path || f.path) + '" style="cursor:pointer">' +
      '<td><b>' + esc(f.family || f.file) + '</b><div class="tiny faint mono ltr">' + esc(f.rel_path || f.file) + "</div>" +
      '<div class="tiny muted">' + esc(f.file) + " · " + HT.num(Math.round((f.bytes || 0) / 1024)) + " KB</div></td>" +
      '<td><span class="chip ' + (p.ok ? "ok" : "warn") + '">' + HT.num(pct) + "%</span>" +
      (p.missing && p.missing.length ? '<div class="tiny faint">' + esc(L("کمبود", "missing")) + ": " + esc(p.missing.length) + "</div>" : "") + "</td>" +
      '<td><span class="chip ' + (f.arabic_shaping ? "ok" : "bad") + '">' + esc(f.arabic_shaping ? L("بله", "yes") : L("خیر", "no")) + "</span></td>" +
      '<td>' + embedChip(f.embedding) + "</td>" +
      '<td class="tiny muted">' + esc((f.license || "").slice(0, 70) || "-") + "</td></tr>";
  }
  function renderFontDetail(r) {
    var p = r.persian || {};
    var missing = (p.missing || []).map(function (c) {
      var cp = c.codePointAt(0).toString(16).toUpperCase();
      return '<span class="chip bad" dir="auto" title="U+' + cp + '">' + esc(c) + " U+" + cp + "</span>";
    }).join(" ");
    return '<div class="card mb"><div class="card-title">' + icon("fonts", 18) + esc(r.family || r.file) +
      '<span class="spacer"></span>' + embedChip(r.embedding) + '<span class="chip ' + (p.ok ? "ok" : "warn") + '">' + esc(L("پوشش فارسی", "Persian coverage")) + ": " + HT.num(p.percent || 0) + "%</span></div>" +
      '<div class="grid cols-2"><div><dl class="kv">' +
      "<dt>" + esc(L("فایل", "File")) + '</dt><dd class="mono ltr break">' + esc(r.file) + "</dd>" +
      "<dt>" + esc(L("فرمت", "Format")) + "</dt><dd>" + esc(r.format) + " · " + HT.num(r.bytes || 0) + " bytes</dd>" +
      "<dt>" + esc(L("نام کامل", "Full name")) + "</dt><dd>" + esc(r.full_name || "-") + "</dd>" +
      "<dt>" + esc(L("وزن", "Weight")) + "</dt><dd>" + esc(r.weight || "-") + " (" + esc(r.weight_class) + ")</dd>" +
      "<dt>" + esc(L("نسخه", "Version")) + "</dt><dd>" + esc(r.version || "-") + "</dd>" +
      "<dt>" + esc(L("سازنده / طراح", "Manufacturer / designer")) + "</dt><dd>" + esc([r.manufacturer, r.designer].filter(Boolean).join(" · ") || "-") + "</dd>" +
      "<dt>" + esc(L("مجوز", "License")) + "</dt><dd>" + esc(r.license || L("در متادیتای فونت ثبت نشده", "not embedded in font metadata")) + (r.license_url ? ' · <span class="mono ltr">' + esc(r.license_url) + "</span>" : "") + "</dd>" +
      "<dt>" + esc(L("حق جاسازی (OS/2 fsType)", "Embedding permission (OS/2 fsType)")) + "</dt><dd>" + embedChip(r.embedding) + ' <span class="mono">fsType=0x' + (Number(r.fs_type) || 0).toString(16) + "</span></dd>" +
      "</dl></div><div>" +
      '<div class="label mb">' + esc(L("پوشش حروف لازم فارسی", "Required Persian coverage")) + '</div>' +
      '<div class="progress mb"><span style="width:' + Math.max(0, Math.min(100, p.percent || 0)) + '%"></span></div>' +
      '<div class="tiny muted mb">' + HT.num(p.covered || 0) + " / " + HT.num(p.total || 0) + " " + esc(L("نویسه پوشش داده شده", "characters covered")) + "</div>" +
      '<div class="row wrap gap-sm mb"><span class="chip ' + (r.arabic_shaping ? "ok" : "bad") + '">' + esc(L("شکل‌دهی عربی/فارسی (GSUB arab)", "Arabic/Persian shaping (GSUB arab)")) + ": " + esc(r.arabic_shaping ? L("بله", "yes") : L("خیر", "no")) + "</span>" +
      '<span class="chip">' + esc(L("گلیف‌ها", "Glyphs")) + ": " + HT.num(r.num_glyphs || 0) + "</span>" +
      (r.variable ? '<span class="chip accent">' + esc(L("فونت متغیر", "Variable font")) + "</span>" : "") + "</div>" +
      (missing ? '<div class="label mb">' + esc(L("نویسه‌های پوشش‌داده‌نشده", "Missing characters")) + '</div><div class="row wrap gap-sm">' + missing + "</div>" : '<div class="note ok">' + esc(L("همه نویسه‌های لازم فارسی پوشش داده شده‌اند.", "All required Persian characters are covered.")) + "</div>") +
      '<div class="tiny muted mt-sm">Scripts: <span class="mono ltr">' + esc((r.scripts || []).join(", ") || "-") + "</span></div>" +
      '<div class="tiny muted">Features: <span class="mono ltr">' + esc((r.features || []).join(", ") || "-") + "</span></div>" +
      ((r.warnings || []).length ? '<div class="note warn mt-sm">' + r.warnings.map(esc).join("<br>") + "</div>" : "") +
      "</div></div></div>";
  }

  HT.pages.fonts = async function (view) {
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("استودیوی فونت", "Font studio")) + '</h1><div class="lead">' +
      esc(L("پوشش حروف فارسی، شکل‌دهی عربی و مجوز جاسازی فونت را بررسی کنید. HomiTranslate فونت را تغییر نمی‌دهد و فقط گزارش می‌دهد.", "Check Persian glyph coverage, Arabic shaping and font embedding permissions. HomiTranslate never modifies the font; it only reports.")) + "</div></div></div>" +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("search", 18) + esc(L("اسکن پوشه فونت‌های بازی", "Scan a game font folder")) + "</div>" +
      '<div class="row wrap gap-sm"><input class="input ltr grow" id="fn-folder" placeholder="C:\\\\Games\\\\MyGame\\\\fonts"><button type="button" class="btn primary" id="fn-scan">' + icon("search", 15) + esc(L("اسکن", "Scan")) + "</button></div>" +
      '<div class="hint">' + esc(L("فایل‌های ttf، otf و ttc تا ۲۰۰ فایل بررسی می‌شوند. WOFF/WOFF2 پشتیبانی نمی‌شود.", "ttf, otf and ttc files are inspected (up to 200 files). WOFF/WOFF2 is not supported.")) + "</div>" +
      '<div id="fn-scan-out" class="mt"></div></div>' +
      '<div id="fn-detail"></div></div>' +
      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("fonts", 18) + esc(L("بررسی یک فایل فونت", "Inspect one font file")) + "</div>" +
      '<div class="field"><label>' + esc(L("فایل فونت (ttf / otf / ttc)", "Font file (ttf / otf / ttc)")) + '</label><input type="file" id="fn-file" accept=".ttf,.otf,.ttc" class="input"></div>' +
      '<div class="field mt"><label>' + esc(L("یا مسیر فایل فونت", "Or font file path")) + '</label><input class="input ltr" id="fn-path" placeholder="C:\\\\...\\\\Vazirmatn-Regular.ttf"></div>' +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="fn-check">' + icon("search", 15) + esc(L("بررسی فونت", "Inspect font")) + "</button></div>" +
      '<div id="fn-check-out" class="mt"></div></div>' +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("نکات فارسی‌سازی", "Persian readiness notes")) + "</div>" +
      '<ul class="list-clean col gap-sm small muted" style="line-height:1.9">' +
      "<li>• " + esc(L("حروف ی و ک فارسی باید نمایش داده شوند، نه فقط ی و ک عربی.", "Persian yeh and kaf must exist, not only Arabic yeh/kaf.")) + "</li>" +
      "<li>• " + esc(L("ارقام فارسی و نیم‌فاصله (ZWNJ) باید در فونت باشند.", "Persian digits and ZWNJ should be present.")) + "</li>" +
      "<li>• " + esc(L("OS/2 fsType مجوز جاسازی را مشخص می‌کند؛ فونت restricted برای جاسازی در بازی مناسب نیست.", "OS/2 fsType describes embedding permission; restricted fonts are not suitable for embedding in a game.")) + "</li>" +
      "<li>• " + esc(L("فونت‌های فارسی خوب: Vazirmatn، Sahel، Samim، Shabnam، Estedad، Noto Sans Arabic (همه با مجوز آزاد — خودتان نصب/دانلود کنید).", "Good Persian fonts: Vazirmatn, Sahel, Samim, Shabnam, Estedad, Noto Sans Arabic (all open-licensed — download/install them yourself).")) + "</li>" +
      "</ul></div></div></div>";

    var detail = view.querySelector("#fn-detail");
    view.querySelector("#fn-scan").addEventListener("click", async function (ev) {
      var b = ev.currentTarget, folder = view.querySelector("#fn-folder").value.trim().replace(/^"|"$/g, "");
      if (!folder) { HT.toast(L("مسیر پوشه را وارد کنید", "Enter a folder path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res = await HT.api("fonts/scan", { query: { path: folder } });
        var out = view.querySelector("#fn-scan-out");
        out.innerHTML = '<div class="row wrap gap-sm mb"><span class="chip accent">' + HT.num(res.count) + " " + esc(L("فونت", "font(s)")) + '</span>' +
          (res.errors && res.errors.length ? '<span class="chip bad">' + esc(L("خطا", "errors")) + ": " + HT.num(res.errors.length) + "</span>" : "") + "</div>" +
          (res.fonts && res.fonts.length ? '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("فونت", "Font")) + "</th><th>" + esc(L("فارسی", "Persian")) + "</th><th>" + esc(L("شکل‌دهی", "Shaping")) + "</th><th>" + esc(L("جاسازی", "Embedding")) + "</th><th>" + esc(L("مجوز", "License")) + "</th></tr></thead><tbody>" +
            res.fonts.map(fontSummaryRow).join("") + "</tbody></table></div>" : '<div class="note warn">' + esc(L("فونتی در این پوشه پیدا نشد.", "No fonts found in this folder.")) + "</div>") +
          ((res.errors && res.errors.length) ? '<div class="note warn mt-sm small">' + res.errors.map(function (e) { return '<div class="mono ltr">' + esc(e.path) + " — " + esc(e.error) + "</div>"; }).join("") + "</div>" : "");
        out.querySelectorAll("tr[data-font]").forEach(function (tr) {
          tr.addEventListener("click", function () {
            var key = tr.getAttribute("data-font");
            var f = (res.fonts || []).filter(function (x) { return (x.rel_path || x.path) === key; })[0];
            if (f) { detail.innerHTML = renderFontDetail(f); window.scrollTo({ top: 0, behavior: "smooth" }); }
          });
        });
        if (res.fonts && res.fonts.length === 1) detail.innerHTML = renderFontDetail(res.fonts[0]);
      });
    });
    view.querySelector("#fn-check").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var file = (view.querySelector("#fn-file").files || [])[0];
      var path = view.querySelector("#fn-path").value.trim().replace(/^"|"$/g, "");
      if (!file && !path) { HT.toast(L("فایل فونت یا مسیر آن را مشخص کنید", "Choose a font file or enter its path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var body = {};
        if (file) {
          if (!/\.(ttf|otf|ttc)$/i.test(file.name)) throw new Error(L("فقط ttf، otf و ttc پشتیبانی می‌شوند", "Only ttf, otf and ttc are supported"));
          body.content_b64 = await HT.readFileB64(file); body.name = file.name;
        } else body.path = path;
        var res = await HT.api("fonts/check", { body: body });
        detail.innerHTML = renderFontDetail(res);
        view.querySelector("#fn-check-out").innerHTML = '<div class="alert-strip ok" style="margin:0">' + icon("check", 18) + '<div class="grow">' + esc(L("گزارش در ستون کنار نمایش داده شد.", "The report is shown in the result column.")) + "</div></div>";
      });
    });
  };

  // ================================================================== OCR studio page
  HT.pages.ocr = async function (view) {
    var status = await HT.api("ocr/status");
    var langs = Object.keys(status.lang_map || {});
    if (status.languages && status.languages.length) {
      langs = langs.filter(function (k) { return status.languages.indexOf(status.lang_map[k]) >= 0; });
    }
    var defaultLang = langs.indexOf("fa") >= 0 ? "fa" : langs[0] || "en";
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("استودیوی OCR", "OCR studio")) + '</h1><div class="lead">' +
      esc(L("متن را از تصاویر (اسکرین‌شات دیالوگ، منو یا تکسچر) استخراج کنید. این بخش به Tesseract اختیاری نیاز دارد و هیچ چیزی دانلود یا نصب نمی‌کند.", "Extract text from images (dialogue screenshots, menus, textures). This needs the optional Tesseract tool and never downloads or installs anything.")) + "</div></div></div>" +
      (status.available
        ? '<div class="alert-strip ok">' + icon("check", 18) + '<div class="grow">' + esc(L("Tesseract پیدا شد: ", "Tesseract found: ")) + '<span class="mono ltr">' + esc(status.path) + "</span> · " + esc(L("زبان‌های نصب‌شده", "installed languages")) + ": " + HT.num((status.languages || []).length) + "</div></div>"
        : '<div class="alert-strip warn">' + icon("alert", 18) + '<div class="grow">' + esc(L("Tesseract نصب نیست. OCR اختیاری است و بقیه استودیو بدون آن کار می‌کند. برای نصب دستی از winget یا بسته رسمی سیستم‌عامل استفاده کنید.", "Tesseract is not installed. OCR is optional and the rest of the studio works without it. Install it manually with winget or your OS package manager.")) + ' <span class="mono ltr">winget install UB-Mannheim.TesseractOCR</span></div></div>') +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("ocr", 18) + esc(L("تصویر ورودی", "Input image")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("فایل تصویر", "Image file")) + '</label><input type="file" id="oc-file" accept=".png,.jpg,.jpeg,.bmp,.tif,.tiff,.webp" class="input"></div>' +
      '<div class="field"><label>' + esc(L("یا مسیر تصویر", "Or image path")) + '</label><input class="input ltr" id="oc-path" placeholder="C:\\\\...\\\\screen.png"></div>' +
      '<div class="field"><label>' + esc(L("زبان OCR", "OCR language")) + '</label><select class="select" id="oc-lang">' +
      langs.map(function (k) { return '<option value="' + esc(k) + '"' + (k === defaultLang ? " selected" : "") + ">" + esc(HT.langLabel(k)) + " (" + esc(status.lang_map[k]) + ")</option>"; }).join("") + "</select></div>" +
      '<div class="field"><label>' + esc(L("حالت صفحه (PSM)", "Page segmentation (PSM)")) + '</label><select class="select" id="oc-psm">' +
      [[3, L("تشخیص خودکار", "Auto")], [6, L("بلوک متن", "Text block")], [7, L("یک خط", "Single line")], [11, L("متن پراکنده", "Sparse text")], [12, L("متن پراکنده + جهت", "Sparse + OSD")], [13, L("خط خام", "Raw line")]].map(function (p) {
        return '<option value="' + p[0] + '"' + (p[0] === 6 ? " selected" : "") + ">" + esc(p[1]) + " (psm " + p[0] + ")</option>";
      }).join("") + "</select></div></div>" +
      '<label class="check mt"><input type="checkbox" id="oc-fa" checked> ' + esc(L("بررسی قواعد فارسی روی متن خروجی", "Run Persian text checks on the output")) + "</label>" +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="oc-go"' + (status.available ? "" : " disabled") + ">" + icon("search", 15) + esc(L("استخراج متن", "Extract text")) + "</button>" +
      '<span class="tiny muted">' + esc(L("حداکثر حجم تصویر: ۲۵ مگابایت", "Max image size: 25 MB")) + "</span></div></div>" +
      '<div class="card"><div class="card-title">' + icon("file", 18) + esc(L("متن استخراج‌شده", "Extracted text")) + '<span class="spacer"></span>' +
      '<button type="button" class="btn sm" id="oc-copy" disabled>' + icon("copy", 13) + esc(L("کپی", "Copy")) + "</button>" +
      '<button type="button" class="btn sm" id="oc-fa-page" disabled>' + icon("persian", 13) + esc(L("بررسی در صفحه فارسی", "Check in Persian page")) + "</button></div>" +
      '<textarea class="textarea" id="oc-text" rows="9" dir="auto" placeholder="' + esc(L("خروجی OCR اینجا نمایش داده می‌شود و قابل ویرایش است...", "OCR output appears here and can be edited...")) + '"></textarea>' +
      '<div id="oc-meta" class="mt"></div></div>' +
      "</div>" +
      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("کیفیت OCR", "OCR quality")) + "</div>" +
      (status.available && status.languages && !status.languages.length ? '<div class="note warn">' + esc(L("هیچ بسته زبان Tesseract نصب نیست. حداقل بسته eng و برای فارسی fas (یا ara) لازم است.", "No Tesseract language data is installed. At least eng, and for Persian fas (or ara), is required.")) + "</div>" : "") +
      '<div class="small muted" style="line-height:1.9">' + esc(L("برای نتیجه بهتر: تصویر با کنتراست بالا، متن صاف و بدون افکت، بزرگ‌نمایی ۲ برابر و فونت خوانا. برای دیالوگ بازی معمولاً psm 6 و زبان فارسی (fas) یا eng+fas بهتر عمل می‌کند. Tesseract Persian را بدون نیم‌فاصله و با خطاهای ی/ک عربی برمی‌گرداند؛ از صفحه «فارسی و RTL» برای اصلاح استفاده کنید.", "For better results: high-contrast image, straight un-styled text, 2x upscale and a readable font. For game dialogue psm 6 with Persian (fas) or eng+fas usually works best. Tesseract returns Persian without ZWNJ and with Arabic yeh/kaf; use the Persian & RTL page to fix it.")) + "</div>" +
      '<div class="tiny muted mt-sm mono ltr">' + esc((status.lang_map && Object.keys(status.lang_map).map(function (k) { return k + "=" + status.lang_map[k]; }).join(" · ")) || "") + "</div>" +
      "</div></div></div>";

    var ta = view.querySelector("#oc-text");
    view.querySelector("#oc-copy").addEventListener("click", function () { HT.copy(ta.value); });
    view.querySelector("#oc-fa-page").addEventListener("click", function () {
      sessionStorage.setItem("ht-fa-text", ta.value);
      HT.navigate("#/persian");
    });
    view.querySelector("#oc-go").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var file = (view.querySelector("#oc-file").files || [])[0];
      var path = view.querySelector("#oc-path").value.trim().replace(/^"|"$/g, "");
      if (!file && !path) { HT.toast(L("فایل تصویر یا مسیر آن را مشخص کنید", "Choose an image file or enter its path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var body = { lang: view.querySelector("#oc-lang").value, psm: Number(view.querySelector("#oc-psm").value) || 6, analyze_persian: view.querySelector("#oc-fa").checked };
        if (file) { body.content_b64 = await HT.readFileB64(file); body.name = file.name; } else body.path = path;
        var res = await HT.api("ocr/recognize", { body: body });
        ta.value = res.text || "";
        view.querySelector("#oc-copy").disabled = !res.text;
        view.querySelector("#oc-fa-page").disabled = !res.text;
        var lines = res.lines || [];
        var avg = null;
        var confs = (res.words || []).map(function (w) { return Number(w.conf); }).filter(function (n) { return isFinite(n) && n >= 0; });
        if (confs.length) avg = Math.round(confs.reduce(function (a, c) { return a + c; }, 0) / confs.length);
        view.querySelector("#oc-meta").innerHTML =
          '<div class="row wrap gap-sm"><span class="chip accent">' + esc(L("زبان", "Language")) + ": " + esc(res.lang) + '</span><span class="chip">' + esc(L("خطوط", "Lines")) + ": " + HT.num(lines.length) +
          '</span><span class="chip">' + esc(L("کلمات", "Words")) + ": " + HT.num((res.words || []).length) + "</span>" +
          (avg != null ? '<span class="chip ' + (avg >= 80 ? "ok" : avg >= 60 ? "warn" : "bad") + '">' + esc(L("میانگین اطمینان", "Avg confidence")) + ": " + HT.num(avg) + "%</span>" : "") + "</div>" +
          (res.report ? '<div class="mt">' + faSummary(res.report) + "</div>" : "") +
          (res.image ? '<div class="tiny faint mono ltr mt-sm break">' + esc(res.image) + "</div>" : "");
        HT.toast(res.text ? L("متن استخراج شد", "Text extracted") : L("متنی تشخیص داده نشد", "No text was detected"), res.text ? "ok" : "warn");
      });
    });
  };

  // ================================================================== Patch tools page
  HT.pages.patch = async function (view) {
    var inspected = null;
    var lastApply = S.lastApply || null;
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("ابزار پچ", "Patch tools")) + '</h1><div class="lead">' +
      esc(L("پچ‌های .htpatch.zip را بازرسی، اعمال یا بازگردانی کنید. اعمال پچ فقط در پوشه مقصدی که انتخاب می‌کنید انجام می‌شود؛ فایل‌های موجود بدون اجازه بازنویسی نمی‌شوند و قبل از تغییر پشتیبان گرفته می‌شود.", "Inspect, apply or roll back .htpatch.zip files. Applying only writes into the destination folder you choose; existing files are never overwritten without permission and backups are taken before changes.")) + "</div></div></div>" +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("search", 18) + esc(L("بازرسی پچ", "Inspect patch")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("فایل پچ", "Patch file")) + '</label><input type="file" id="pt-file" accept=".zip,.htpatch,.htpatch.zip" class="input"></div>' +
      '<div class="field"><label>' + esc(L("یا مسیر فایل پچ", "Or patch file path")) + '</label><input class="input ltr" id="pt-path" placeholder="C:\\\\...\\\\game-20260101.htpatch.zip"></div>' +
      "</div>" +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="pt-inspect">' + icon("search", 15) + esc(L("بازرسی و اعتبارسنجی", "Inspect & verify")) + "</button>" +
      '<span class="tiny muted">' + esc(L("هیچ فایلی استخراج یا اجرا نمی‌شود؛ فقط ساختار، manifest و SHA-256 هر فایل بررسی می‌شود.", "Nothing is extracted or executed; structure, manifest and SHA-256 of every file are checked.")) + "</span></div>" +
      '<div id="pt-info" class="mt"></div></div>' +

      '<div class="card"><div class="card-title">' + icon("patch", 18) + esc(L("اعمال پچ روی پوشه مقصد", "Apply patch to a destination folder")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("مسیر پچ (از نتیجه بازرسی پر می‌شود)", "Patch path (filled from inspection)")) + '</label><input class="input ltr" id="pt-use" placeholder="' + esc(L("ابتدا پچ را بازرسی کنید", "Inspect a patch first")) + '"></div>' +
      '<div class="field"><label>' + esc(L("پوشه مقصد (مثلاً یک کپی از بازی)", "Destination folder (e.g. a copy of the game)")) + '</label><input class="input ltr" id="pt-dest" placeholder="C:\\\\Games\\\\MyGame-copy"></div>' +
      "</div>" +
      '<div class="row wrap gap-sm mt">' +
      '<label class="check"><input type="checkbox" id="pt-backup" checked> ' + esc(L("پشتیبان‌گیری از فایل‌های موجود", "Back up existing files")) + "</label>" +
      '<label class="check"><input type="checkbox" id="pt-overwrite"> ' + esc(L("اجازه بازنویسی فایل‌های موجود", "Allow overwriting existing files")) + "</label>" +
      "</div>" +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="pt-apply">' + icon("patch", 15) + esc(L("اعمال پچ", "Apply patch")) + "</button>" +
      '<span class="tiny muted">' + esc(L("پیش‌فرض: اگر فایلی از قبل وجود داشته باشد، اعمال متوقف می‌شود.", "Default: if a target file already exists, applying stops.")) + "</span></div>" +
      '<div id="pt-apply-out" class="mt"></div></div>' +

      '<div class="card" id="pt-rollback-card"><div class="card-title">' + icon("refresh", 18) + esc(L("بازگردانی آخرین اعمال", "Roll back the last apply")) + "</div>" +
      '<div id="pt-rollback-out"></div></div>' +
      "</div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("پچ چیست؟", "What is a patch?")) + "</div>" +
      '<div class="small muted" style="line-height:1.9">' + esc(L("پچ یک آرشیو zip شامل manifest.json و فایل‌های ترجمه‌شده است. manifest مسیر نسبی، حجم، SHA-256 و وضعیت کامل بودن هر فایل را نگه می‌دارد. این ابزار فقط فایل‌هایی را می‌نویسد که هش آن‌ها با manifest بخواند و هرگز مسیر بیرون از پوشه مقصد را نمی‌پذیرد.", "A patch is a zip archive with manifest.json and translated files. The manifest records the relative path, size, SHA-256 and completeness of each file. This tool only writes files whose hashes match the manifest and never accepts paths outside the destination folder.")) + "</div>" +
      '<div class="note mt-sm">' + esc(L("پشتیبان‌ها در <dest>/.homitranslate/backups/patch-... ذخیره می‌شوند و فقط از همین مسیر قابل بازگردانی هستند.", "Backups are stored under <dest>/.homitranslate/backups/patch-... and rollback only accepts files from that folder.")) + "</div></div>" +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("نکات امنیتی", "Safety notes")) + "</div>" +
      '<ul class="list-clean col gap-sm small muted" style="line-height:1.9">' +
      "<li>• " + esc(L("همیشه ابتدا پچ را روی یک کپی از بازی اعمال کنید.", "Always apply a patch to a copy of the game first.")) + "</li>" +
      "<li>• " + esc(L("پچ ساخته‌شده توسط HomiTranslate فقط فایل‌های متنی ترجمه‌شده را دارد؛ باینری‌ها را تغییر نمی‌دهد.", "A patch built by HomiTranslate only contains translated text files; it does not modify binaries.")) + "</li>" +
      "<li>• " + esc(L("برای APK، امضا و ساخت مجدد به ابزارهای اندروید نیاز است که به‌صورت اختیاری جداگانه نصب می‌شوند.", "For APKs, rebuilding and signing requires Android tools that are installed separately (optional).")) + "</li>" +
      "</ul></div></div></div>";

    function renderInspect(info) {
      var m = info.manifest || {};
      var files = info.files || [];
      view.querySelector("#pt-info").innerHTML =
        '<div class="row wrap gap-sm mb"><span class="chip ' + (info.ok ? "ok" : "bad") + '">' + esc(info.ok ? L("اعتبارسنجی سالم", "Verification OK") : L("دارای خطا", "Has errors")) + "</span>" +
        '<span class="chip ' + (info.complete ? "ok" : "warn") + '">' + esc(info.complete ? L("کامل", "Complete") : L("ناقص", "Incomplete")) + "</span>" +
        '<span class="chip">' + esc(L("فایل‌ها", "Files")) + ": " + HT.num(files.length) + "</span>" +
        (m.project ? '<span class="chip accent">' + esc(m.project) + "</span>" : "") +
        (m.note ? '<span class="chip">' + esc(m.note) + "</span>" : "") + "</div>" +
        '<dl class="kv"><dt>' + esc(L("فایل", "File")) + '</dt><dd class="mono ltr break">' + esc(info.path) + "</dd>" +
        "<dt>SHA-256</dt><dd class=\"mono ltr break\">" + esc(info.sha256) + "</dd>" +
        (m.created ? "<dt>" + esc(L("ساخته‌شده", "Created")) + "</dt><dd>" + esc(m.created) + "</dd>" : "") +
        (m.target ? "<dt>" + esc(L("زبان هدف", "Target")) + "</dt><dd>" + esc(m.target) + "</dd>" : "") + "</dl>" +
        (info.errors && info.errors.length ? '<div class="note bad mt-sm">' + info.errors.map(esc).join("<br>") + "</div>" : "") +
        (files.length ? '<div class="table-wrap mt"><table class="table"><thead><tr><th>' + esc(L("مسیر", "Path")) + "</th><th>" + esc(L("حجم", "Size")) + "</th><th>SHA-256</th><th></th></tr></thead><tbody>" +
          files.map(function (f) {
            return '<tr><td class="mono ltr">' + esc(f.path) + (!f.complete ? ' <span class="chip warn">' + esc(L("ناقص", "incomplete")) + "</span>" : "") + "</td>" +
              '<td class="num">' + HT.num(f.size || 0) + '</td><td class="mono ltr tiny break">' + esc((f.sha256 || "").slice(0, 20)) + "…</td>" +
              '<td><span class="chip ' + (f.ok ? "ok" : "bad") + '">' + esc(f.ok ? "OK" : L("نامعتبر", "bad")) + "</span></td></tr>";
          }).join("") + "</tbody></table></div>" : "");
    }

    function renderRollback() {
      var host = view.querySelector("#pt-rollback-out");
      if (!lastApply) {
        host.innerHTML = '<div class="empty"><p>' + esc(L("در این نشست هنوز پچی اعمال نشده است.", "No patch has been applied in this session yet.")) + "</p></div>";
        return;
      }
      var files = (lastApply.backups || []);
      host.innerHTML = '<dl class="kv"><dt>' + esc(L("پوشه مقصد", "Destination")) + '</dt><dd class="mono ltr break">' + esc(lastApply.dest) + "</dd>" +
        "<dt>" + esc(L("فایل‌های اعمال‌شده", "Applied files")) + "</dt><dd>" + HT.num((lastApply.applied || []).length) + "</dd>" +
        "<dt>" + esc(L("فایل‌های دارای پشتیبان", "Files with backup")) + "</dt><dd>" + HT.num(files.filter(function (b) { return b.backup; }).length) + "</dd></dl>" +
        '<div class="row wrap mt"><button type="button" class="btn" id="pt-rollback">' + icon("refresh", 15) + esc(L("بازگردانی به حالت قبل", "Roll back changes")) + "</button></div>";
      host.querySelector("#pt-rollback").addEventListener("click", async function (ev) {
        var b = ev.currentTarget;
        var ok = await HT.confirm(L("بازگردانی پچ", "Roll back patch"),
          L("فایل‌های تغییرداده‌شده به نسخه قبل برگردانده می‌شوند و فایل‌های جدید حذف می‌شوند. ادامه؟", "Changed files are restored to their previous version and newly created files are removed. Continue?"),
          { danger: true, okLabel: L("بازگردانی", "Roll back") });
        if (!ok) return;
        await HT.withBusy(b, async function () {
          var res = await HT.api("patch/rollback", { body: { dest: lastApply.dest, backups: lastApply.backups || [] } });
          HT.toast(L("بازگردانی شد: ", "Restored: ") + HT.num(res.restored) + L(" فایل", " file(s)"), "ok");
          lastApply = null; S.lastApply = null; renderRollback();
        });
      });
    }

    view.querySelector("#pt-inspect").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var file = (view.querySelector("#pt-file").files || [])[0];
      var path = view.querySelector("#pt-path").value.trim().replace(/^"|"$/g, "");
      if (!file && !path) { HT.toast(L("فایل پچ یا مسیر آن را مشخص کنید", "Choose a patch file or enter its path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var body = {};
        if (file) { body.content_b64 = await HT.readFileB64(file); body.name = file.name; } else body.path = path;
        var res = await HT.api("patch/inspect", { body: body });
        inspected = res;
        renderInspect(res);
        view.querySelector("#pt-use").value = res.uploaded || res.path || "";
      });
    });
    view.querySelector("#pt-apply").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var patchPath = view.querySelector("#pt-use").value.trim().replace(/^"|"$/g, "");
      var dest = view.querySelector("#pt-dest").value.trim().replace(/^"|"$/g, "");
      if (!patchPath) { HT.toast(L("ابتدا پچ را بازرسی کنید", "Inspect a patch first"), "warn"); return; }
      if (!dest) { HT.toast(L("مسیر پوشه مقصد را وارد کنید", "Enter the destination folder path"), "warn"); return; }
      var overwrite = view.querySelector("#pt-overwrite").checked;
      var ok = await HT.confirm(L("اعمال پچ", "Apply patch"),
        L("فایل‌های پچ داخل این پوشه نوشته می‌شوند: ", "Patch files will be written into this folder: ") + dest +
        (overwrite ? L("\nبازنویسی فایل‌های موجود مجاز است (با پشتیبان‌گیری).", "\nOverwriting existing files is allowed (with backup).") : L("\nاگر فایلی از قبل وجود داشته باشد، عملیات متوقف می‌شود.", "\nIf a target file already exists, the operation stops.")),
        { okLabel: L("اعمال", "Apply") });
      if (!ok) return;
      await HT.withBusy(b, async function () {
        var res = await HT.api("patch/apply", { body: { path: patchPath, dest: dest, allow_overwrite: overwrite, make_backup: view.querySelector("#pt-backup").checked } });
        lastApply = { dest: dest, backups: res.backups || [], applied: res.applied || [] };
        S.lastApply = lastApply;
        view.querySelector("#pt-apply-out").innerHTML =
          '<div class="alert-strip ok" style="margin:0 0 10px">' + icon("check", 18) + '<div class="grow">' + esc(L("اعمال شد: ", "Applied: ")) + HT.num(lastApply.applied.length) + L(" فایل", " file(s)") +
          (res.backup_dir ? " · " + esc(L("پشتیبان", "Backup")) + ': <span class="mono ltr">' + esc(res.backup_dir) + "</span>" : "") + "</div></div>" +
          '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("فایل", "File")) + "</th><th>" + esc(L("مقصد", "Destination")) + "</th></tr></thead><tbody>" +
          lastApply.applied.map(function (a) { return '<tr><td class="mono ltr">' + esc(a.path) + '</td><td class="mono ltr tiny break">' + esc(a.dest) + "</td></tr>"; }).join("") + "</tbody></table></div>";
        renderRollback();
        HT.toast(L("پچ اعمال شد", "Patch applied"), "ok");
      });
    });
    renderRollback();
  };
})();
