/* HomiTranslate Studio - providers & settings, tools status, help */
(function () {
  "use strict";
  var HT = window.HT, S = HT.state, esc = HT.esc, icon = HT.icon, L = HT.L;

  var OCR_LANGS = [["eng", "English"], ["fas", "Persian"], ["ara", "Arabic"], ["deu", "German"], ["fra", "French"], ["spa", "Spanish"],
    ["ita", "Italian"], ["rus", "Russian"], ["tur", "Turkish"], ["jpn", "Japanese"], ["kor", "Korean"], ["chi_sim", "Chinese (simplified)"],
    ["por", "Portuguese"], ["nld", "Dutch"], ["pol", "Polish"], ["ukr", "Ukrainian"], ["ces", "Czech"], ["swe", "Swedish"]];

  // Official products and websites of the author (see docs/AUTHOR.md).
  var AUTHOR_LINKS = [
    ["https://amirhomayoun.ir/", "سایت شخصی", "Personal site"],
    ["https://amirhomayoun.ir/projects/", "همه محصولات", "All projects"],
    ["https://github.com/amir2139", "GitHub", "GitHub"],
    ["https://t.me/Amir_Homayoun75", "تلگرام", "Telegram"]
  ];
  var AUTHOR_PRODUCTS = [
    ["قلم برتر", "Ghalam Bartar", "https://ghalambartar.com/"],
    ["قلم کلاس", "Qalam Class", "https://class.ghalambartar.com/"],
    ["هومی گپ", "HomiGAP", "https://homigap.ghalambartar.com/"],
    ["دفتر معلم", "Daftar-e Moallem", "https://daftar.ghalambartar.com/"],
    ["هومی‌ای‌پی‌کا", "HomiAPK", "https://homiapk.ghalambartar.com/"],
    ["هومی‌اپتیمایزر", "HomiOptimizer", "https://homioptimizer.ghalambartar.com/"],
    ["هومی نت", "HomiNET", "https://amirhomayoun.ir/projects/hominet/"],
    ["هومی‌ترنسلیت", "HomiTranslate", "https://amirhomayoun.ir/projects/homitranslate/"],
    ["هومی‌کی", "HomiKey", "https://amir2139.github.io/HomiKey/"],
    ["هومی‌شیپر", "HomiShaper", "https://amir2139.github.io/HomiShaper/"],
    ["هومی‌ساب", "HomiSub", "https://amir2139.github.io/HomiSub/"],
    ["هومی‌اینویس", "HomiInvoice", "https://amir2139.github.io/HomiInvoice/"],
    ["هومی‌بانک", "HomiBank", "https://amir2139.github.io/HomiBank/"],
    ["هومی‌سورت", "HomiSort", "https://amirhomayoun.ir/projects/homisort/"],
    ["هومی‌پینگ", "HomiPing", "https://amirhomayoun.ir/projects/homiping/"]
  ];

  // ================================================================== providers & settings page
  HT.pages.providers = async function (view) {
    var boot = await HT.refreshBoot();
    var cfg = S.cfg || boot.config;
    function v(path, dflt) {
      var cur = cfg;
      path.split(".").forEach(function (k) { cur = cur && cur[k] !== undefined ? cur[k] : undefined; });
      return cur === undefined || cur === null ? (dflt === undefined ? "" : dflt) : cur;
    }
    function secretHint(has) { return has ? L("ذخیره شده — برای تغییر مقدار جدید وارد کنید", "Saved — enter a new value to change it") : L("وارد نشده", "Not set"); }

    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("ارائه‌دهنده‌ها و تنظیمات", "Providers & settings")) + '</h1><div class="lead">' +
      esc(L("محلی‌محور: متن شما فقط با ارائه‌دهنده‌ای که انتخاب می‌کنید رد و بدل می‌شود. کلیدها فقط در config.local.json روی همین کامپیوتر ذخیره می‌شوند و هرگز به رابط کاربری برنمی‌گردند.", "Local-first: your text only goes to the provider you choose. Keys are stored only in config.local.json on this machine and are never sent back to the UI.")) + "</div></div>" +
      '<div class="row wrap"><button type="button" class="btn primary" id="pv-save">' + icon("save", 16) + esc(L("ذخیره تنظیمات", "Save settings")) + "</button>" +
      '<button type="button" class="btn" id="pv-test">' + icon("play", 16) + esc(L("آزمایش ارائه‌دهنده فعال", "Test active provider")) + "</button></div></div>" +
      '<div id="pv-test-out" class="mb"></div>' +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("providers", 18) + esc(L("عمومی", "General")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("ارائه‌دهنده فعال", "Active provider")) + '</label><select class="select" id="pv-backend">' +
      (S.providers || []).map(function (p) { return '<option value="' + esc(p.id) + '"' + (p.id === cfg.backend ? " selected" : "") + ">" + esc(p.name) + (p.offline ? " · " + L("آفلاین", "offline") : " · " + L("شبکه", "network")) + "</option>"; }).join("") + "</select>" +
      '<div class="hint" id="pv-backend-hint"></div></div>' +
      '<div class="field"><label>' + esc(L("زبان هدف پیش‌فرض", "Default target language")) + '</label><select class="select" id="pv-target">' + HT.langOptions(cfg.target, false) + "</select></div>" +
      '<div class="field"><label>' + esc(L("زبان مبدأ پیش‌فرض", "Default source language")) + '</label><select class="select" id="pv-source">' + HT.langOptions(cfg.source || "auto", true) + "</select></div>" +
      '<div class="field"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="pv-profile">' + HT.profileOptions(cfg.profile) + '</select><div class="hint" id="pv-profile-hint"></div></div>' +
      '<div class="field"><label>' + esc(L("اندازه دسته (خط در هر درخواست)", "Batch size (lines per request)")) + '</label><input class="input" type="number" id="pv-batch" min="1" max="80" value="' + esc(v("batch", 30)) + '"></div>' +
      '<div class="field"><label>' + esc(L("تعداد خطوط زمینه (context)", "Context lines (context)")) + '</label><input class="input" type="number" id="pv-context" min="0" max="12" value="' + esc(v("context", 3)) + '"></div>' +
      '<div class="field"><label>' + esc(L("دما (temperature)", "Temperature")) + '</label><input class="input" type="number" id="pv-temp" step="0.05" min="0" max="2" value="' + esc(v("temperature", 0.2)) + '"></div>' +
      '<div class="field"><label>' + esc(L("تایم‌اوت (ثانیه)", "Timeout (seconds)")) + '</label><input class="input" type="number" id="pv-timeout" min="10" max="3600" value="' + esc(v("timeout", 600)) + '"></div>' +
      '<div class="field"><label>' + esc(L("تلاش دوباره", "Retries")) + '</label><input class="input" type="number" id="pv-retries" min="0" max="10" value="' + esc(v("retries", 3)) + '"></div>' +
      '<div class="field"><label>' + esc(L("شکل‌دهی فارسی در خروجی", "Persian shaping in exports")) + '</label><label class="check"><input type="checkbox" id="pv-shape"' + (cfg.shape ? " checked" : "") + "> " + esc(L("فعال باشد", "Enabled")) + "</label></div>" +
      "</div></div>" +

      '<div class="card" id="pv-ollama"><div class="card-title">' + icon("providers", 18) + " Ollama" + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("آدرس سرور", "Server URL")) + '</label><input class="input ltr" id="pv-ollama-url" value="' + esc(v("ollama.url")) + '"></div>' +
      '<div class="field"><label>' + esc(L("مدل", "Model")) + '</label><input class="input ltr" id="pv-ollama-model" value="' + esc(v("ollama.model")) + '"></div>' +
      '<div class="field"><label>' + esc(L("طول context (num_ctx)", "Context length (num_ctx)")) + '</label><input class="input" type="number" id="pv-ollama-ctx" value="' + esc(v("ollama.num_ctx", 8192)) + '"></div>' +
      "</div>" +
      '<div class="row mt-sm"><button type="button" class="btn sm" id="pv-ollama-models">' + icon("refresh", 14) + esc(L("دریافت مدل‌های نصب‌شده", "List installed models")) + '</button><span class="tiny muted" id="pv-ollama-note"></span></div>' +
      '<div class="model-chips mt-sm" id="pv-ollama-chips"></div>' +
      '<div class="note mt-sm small">' + esc(L("Ollama باید جداگانه نصب باشد و مدل با دستور ollama pull دانلود شود. HomiTranslate هیچ مدلی را خودکار دانلود نمی‌کند.", "Ollama must be installed separately and models pulled manually (ollama pull ...). HomiTranslate never downloads models automatically.")) + "</div></div>" +

      '<div class="card" id="pv-llamacpp"><div class="card-title">' + icon("providers", 18) + " llama.cpp / OpenAI-compatible (local)" + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>Base URL</label><input class="input ltr" id="pv-llama-url" value="' + esc(v("llamacpp.base_url")) + '"></div>' +
      '<div class="field"><label>' + esc(L("مدل", "Model")) + '</label><input class="input ltr" id="pv-llama-model" value="' + esc(v("llamacpp.model")) + '"></div>' +
      '<div class="field"><label>API key (' + esc(L("اختیاری", "optional")) + ')</label><input class="input ltr" type="password" autocomplete="off" id="pv-llama-key" placeholder="' + esc(secretHint(v("llamacpp.has_key"))) + '"></div>' +
      "</div>" +
      '<div class="row mt-sm"><button type="button" class="btn sm" id="pv-llama-models">' + icon("refresh", 14) + esc(L("دریافت مدل‌ها", "List models")) + "</button></div>" +
      '<div class="model-chips mt-sm" id="pv-llama-chips"></div></div>' +

      '<div class="card" id="pv-openai"><div class="card-title">' + icon("globe", 18) + esc(L("API سازگار OpenAI (محلی یا ابری)", "OpenAI-compatible API (local or cloud)")) + "</div>" +
      '<div class="note warn mb small">' + esc(L("در این حالت متن بازی به آدرسی که وارد می‌کنید فرستاده می‌شود. اگر آدرس محلی نیست، متن از این دستگاه خارج می‌شود و ممکن است هزینه داشته باشد. مسئولیت انتخاب سرویس با شماست.", "In this mode game text is sent to the endpoint you enter. If it is not local, text leaves this device and may cost money. Choosing the service is your responsibility.")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>Base URL</label><input class="input ltr" id="pv-openai-url" value="' + esc(v("openai.base_url")) + '"></div>' +
      '<div class="field"><label>' + esc(L("مدل", "Model")) + '</label><input class="input ltr" id="pv-openai-model" value="' + esc(v("openai.model")) + '"></div>' +
      '<div class="field"><label>API key</label><input class="input ltr" type="password" autocomplete="off" id="pv-openai-key" placeholder="' + esc(secretHint(v("openai.has_key"))) + '"></div>' +
      '<div class="field"><label>Proxy (' + esc(L("اختیاری", "optional")) + ')</label><input class="input ltr" id="pv-openai-proxy" value="' + esc(v("openai.proxy")) + '"></div>' +
      "</div>" +
      '<div class="row mt-sm"><button type="button" class="btn sm" id="pv-openai-models">' + icon("refresh", 14) + esc(L("دریافت مدل‌ها", "List models")) + "</button></div>" +
      '<div class="model-chips mt-sm" id="pv-openai-chips"></div></div>' +

      '<div class="card" id="pv-studio"><div class="card-title">' + icon("settings", 18) + esc(L("استودیو، ظاهر و OCR", "Studio, appearance & OCR")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("زبان پیش‌فرض رابط", "Default UI language")) + '</label><select class="select" id="pv-ui-lang"><option value="fa"' + (v("studio.ui_lang", "fa") === "fa" ? " selected" : "") + ">فارسی</option><option value=\"en\"" + (v("studio.ui_lang", "fa") === "en" ? " selected" : "") + ">English</option></select></div>" +
      '<div class="field"><label>' + esc(L("پوسته پیش‌فرض", "Default theme")) + '</label><select class="select" id="pv-theme"><option value="dark"' + (v("studio.theme", "dark") === "dark" ? " selected" : "") + ">" + esc(L("تیره", "Dark")) + '</option><option value="light"' + (v("studio.theme", "dark") === "light" ? " selected" : "") + ">" + esc(L("روشن", "Light")) + "</option></select></div>" +
      '<div class="field full"><label>' + esc(L("پوشه فضای کاری", "Workspace folder")) + '</label><input class="input ltr" id="pv-workspace" value="' + esc(v("studio.workspace", ".homitranslate")) + '">' +
      '<div class="hint">' + esc(L("مسیر نسبی کنار برنامه یا مسیر مطلق. پروژه‌ها، آپلودها، کش و پچ‌ها اینجا ذخیره می‌شوند. فضای کاری فعلی: ", "Relative to the app or absolute. Projects, uploads, cache and patches live here. Current workspace: ")) + '<span class="mono ltr">' + esc(boot.workspace) + "</span></div></div>" +
      '<div class="field"><label>' + esc(L("زبان پیش‌فرض OCR", "Default OCR language")) + '</label><select class="select" id="pv-ocr-lang">' +
      OCR_LANGS.map(function (o) { return '<option value="' + o[0] + '"' + (v("ocr.lang", "eng") === o[0] ? " selected" : "") + ">" + esc(o[1]) + " (" + o[0] + ")</option>"; }).join("") + "</select></div>" +
      '<div class="field"><label>OCR PSM</label><select class="select" id="pv-ocr-psm">' + [3, 6, 7, 11, 12, 13].map(function (p) { return '<option value="' + p + '"' + (Number(v("ocr.psm", 6)) === p ? " selected" : "") + ">" + p + "</option>"; }).join("") + "</select></div>" +
      "</div></div>" +
      "</div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("providers", 18) + esc(L("ارائه‌دهنده‌ها", "Providers")) + "</div>" +
      '<div class="col gap-sm" id="pv-cards"></div></div>' +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("خلاصه وضعیت", "Status summary")) + "</div>" +
      '<dl class="kv"><dt>' + esc(L("نسخه", "Version")) + "</dt><dd>" + esc(boot.version) + "</dd>" +
      "<dt>" + esc(L("فضای کاری", "Workspace")) + '</dt><dd class="mono ltr break">' + esc(boot.workspace) + "</dd>" +
      "<dt>OCR</dt><dd>" + esc(boot.ocr && boot.ocr.available ? L("Tesseract موجود است", "Tesseract available") : L("Tesseract نصب نیست (اختیاری)", "Tesseract not installed (optional)")) + "</dd></dl>" +
      '<div class="note mt-sm small">' + esc(L("فایل تنظیمات: config.local.json در پوشه برنامه (در gitignore). کلیدها هرگز در HTML، لاگ‌ها یا پاسخ API نمایش داده نمی‌شوند.", "Config file: config.local.json in the app folder (git-ignored). Keys are never exposed in HTML, logs or API responses.")) + "</div></div>" +
      "</div></div>";

    function providerDesc(id) {
      var p = (S.providers || []).filter(function (x) { return x.id === id; })[0];
      return p ? (S.lang === "fa" ? (p.description || "") : (p.description || "")) : "";
    }
    function renderCards() {
      view.querySelector("#pv-cards").innerHTML = (S.providers || []).map(function (p) {
        return '<div class="card tight provider-card' + (p.active ? " active" : "") + '" style="padding:12px">' +
          '<div class="row between gap-sm"><b>' + esc(p.name) + "</b>" + (p.active ? '<span class="chip accent">' + esc(L("فعال", "active")) + "</span>" : "") + "</div>" +
          '<div class="small muted">' + esc(p.description || "") + "</div>" +
          '<div class="row wrap gap-sm"><span class="chip ' + (p.offline ? "ok" : "warn") + '">' + esc(p.offline ? L("آفلاین", "Offline") : L("نیازمند شبکه", "Requires network")) + "</span>" +
          (p.kind === "manual" ? '<span class="chip">' + esc(L("بدون مدل", "No model")) + "</span>" : '<span class="chip ' + (p.configured ? "ok" : "") + '">' + esc(p.configured ? L("پیکربندی‌شده", "Configured") : L("پیکربندی‌نشده", "Not configured")) + "</span>") +
          (p.id === "argos" ? '<span class="chip ' + (p.installed ? "ok" : "") + '">' + esc(p.installed ? L("بسته نصب است", "package installed") : L("بسته نصب نیست", "package missing")) + "</span>" : "") +
          "</div>" +
          (S.lang === "fa" && p.privacy ? '<div class="tiny faint">' + esc(p.privacy) + "</div>" : (p.setup ? '<div class="tiny faint">' + esc(p.setup) + "</div>" : "")) +
          "</div>";
      }).join("");
    }
    function updateHints() {
      view.querySelector("#pv-backend-hint").textContent = providerDesc(view.querySelector("#pv-backend").value) || "";
      view.querySelector("#pv-profile-hint").textContent = HT.profileDesc(view.querySelector("#pv-profile").value) || "";
      renderCards();
    }
    view.querySelector("#pv-backend").addEventListener("change", updateHints);
    view.querySelector("#pv-profile").addEventListener("change", updateHints);
    updateHints();

    function gather() {
      var body = {
        backend: view.querySelector("#pv-backend").value,
        target: view.querySelector("#pv-target").value,
        source: view.querySelector("#pv-source").value,
        profile: view.querySelector("#pv-profile").value,
        batch: Number(view.querySelector("#pv-batch").value) || 30,
        context: Number(view.querySelector("#pv-context").value) || 0,
        temperature: Number(view.querySelector("#pv-temp").value),
        timeout: Number(view.querySelector("#pv-timeout").value) || 600,
        retries: Number(view.querySelector("#pv-retries").value) || 0,
        shape: view.querySelector("#pv-shape").checked,
        ollama: { url: view.querySelector("#pv-ollama-url").value.trim(), model: view.querySelector("#pv-ollama-model").value.trim(), num_ctx: Number(view.querySelector("#pv-ollama-ctx").value) || 8192 },
        llamacpp: { base_url: view.querySelector("#pv-llama-url").value.trim(), model: view.querySelector("#pv-llama-model").value.trim(), api_key: view.querySelector("#pv-llama-key").value },
        openai: { base_url: view.querySelector("#pv-openai-url").value.trim(), model: view.querySelector("#pv-openai-model").value.trim(), api_key: view.querySelector("#pv-openai-key").value, proxy: view.querySelector("#pv-openai-proxy").value.trim() },
        argos: { from_code: (cfg.argos && cfg.argos.from_code) || "en" },
        studio: { ui_lang: view.querySelector("#pv-ui-lang").value, theme: view.querySelector("#pv-theme").value, workspace: view.querySelector("#pv-workspace").value.trim() || ".homitranslate" },
        ocr: { lang: view.querySelector("#pv-ocr-lang").value, psm: Number(view.querySelector("#pv-ocr-psm").value) || 6 }
      };
      if (isNaN(body.temperature)) body.temperature = 0.2;
      return body;
    }
    view.querySelector("#pv-save").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("config/save", { body: gather() });
        S.cfg = res.config; S.providers = res.providers || S.providers;
        HT.toast(L("تنظیمات ذخیره شد", "Settings saved"), "ok");
        await HT.refreshBoot().catch(function () { });
        await HT.render();
      });
    });
    view.querySelector("#pv-test").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var body = gather();
      await HT.withBusy(b, async function () {
        var res = await HT.api("providers/test", { body: {
          provider: body.backend, target: body.target,
          overrides: { ollama: body.ollama, llamacpp: body.llamacpp, openai: body.openai, argos: body.argos, temperature: body.temperature, timeout: 20 }
        } });
        var out = view.querySelector("#pv-test-out");
        if (res.ok) {
          out.innerHTML = '<div class="alert-strip ok" style="margin:0">' + icon("check", 18) + '<div class="grow"><b>' + esc(L("ارائه‌دهنده پاسخ داد", "Provider responded")) + "</b> · " + esc(res.name || res.provider) +
            (res.model ? " · " + esc(res.model) : "") + ' · <span class="mono ltr">' + HT.num(res.latency_ms || 0) + " ms</span>" +
            (res.sample ? '<div class="mt-sm small" dir="auto">' + esc(L("نمونه ترجمه: ", "Sample: ")) + esc(res.sample) + "</div>" : "") +
            (res.note ? '<div class="tiny muted mt-sm">' + esc(res.note) + "</div>" : "") + "</div></div>";
        } else {
          out.innerHTML = '<div class="alert-strip bad" style="margin:0">' + icon("alert", 18) + '<div class="grow"><b>' + esc(L("آزمایش ناموفق بود", "Test failed")) + "</b> · " + esc(res.name || res.provider) +
            (res.model ? " · " + esc(res.model) : "") + '<div class="mt-sm small">' + esc(res.error || L("خطای ناشناخته", "Unknown error")) + "</div></div></div>";
        }
      });
    });

    function bindModels(btnId, chipsId, providerId, inputSel, noteId) {
      var btn = view.querySelector(btnId);
      btn.addEventListener("click", async function () {
        await HT.withBusy(btn, async function () {
          var res = await HT.api("providers/models", { query: { provider: providerId } });
          var chips = view.querySelector(chipsId);
          var models = res.models || [];
          if (!models.length) {
            chips.innerHTML = '<span class="tiny muted">' + esc(L("مدلی برنگشت (سرور در دسترس است؟ آدرس را بررسی کنید).", "No models returned (is the server running? check the URL).")) + "</span>";
            return;
          }
          var cur = view.querySelector(inputSel).value.trim();
          chips.innerHTML = models.map(function (m) {
            var id = typeof m === "string" ? m : m.id;
            return '<button type="button" class="model-chip' + (id === cur ? " current" : "") + '" data-model="' + esc(id) + '">' + esc(id) + "</button>";
          }).join("");
          chips.querySelectorAll("[data-model]").forEach(function (c) {
            c.addEventListener("click", function () {
              view.querySelector(inputSel).value = c.getAttribute("data-model");
              chips.querySelectorAll(".model-chip").forEach(function (x) { x.classList.toggle("current", x === c); });
              if (noteId) view.querySelector(noteId).textContent = L("مدل انتخاب شد؛ برای ذخیره دکمه «ذخیره تنظیمات» را بزنید.", "Model selected; click Save settings to persist.");
            });
          });
        });
      });
    }
    bindModels("#pv-ollama-models", "#pv-ollama-chips", "ollama", "#pv-ollama-model", "#pv-ollama-note");
    bindModels("#pv-llama-models", "#pv-llama-chips", "llamacpp", "#pv-llama-model");
    bindModels("#pv-openai-models", "#pv-openai-chips", "openai", "#pv-openai-model");
  };

  // ================================================================== tools status page
  HT.pages.tools = async function (view) {
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("وضعیت ابزارها", "Tools status")) + '</h1><div class="lead">' +
      esc(L("ابزارهای خارجی اختیاری‌اند و هرگز به‌صورت خودکار دانلود یا نصب نمی‌شوند. هر ابزار فقط وقتی لازم است که از قابلیت مربوط به آن استفاده کنید.", "External tools are optional and are never downloaded or installed automatically. Each tool is only needed for the feature that uses it.")) + "</div></div>" +
      '<div class="row wrap"><button type="button" class="btn primary" id="tl-refresh">' + icon("refresh", 16) + esc(L("بررسی دوباره (با نسخه)", "Re-scan (with versions)")) + "</button></div></div>" +
      '<div id="tl-grid"><div class="loading"><span class="spinner"></span></div></div>' +
      '<div class="note mt">' + esc(L("اگر ابزاری نصب نیست، می‌توانید آن را جداگانه نصب کنید یا از جایگزین‌های داخلی استفاده کنید: خروجی فایل متنی، پچ .htpatch.zip و بسته‌های دستی بدون هیچ ابزار خارجی کار می‌کنند.", "If a tool is missing, install it separately or use the built-in alternatives: text file exports, .htpatch.zip patches and manual packets all work without any external tool.")) + "</div>";

    var KIND = { java: "providers", apktool: "patch", aapt: "patch", apksigner: "patch", zipalign: "patch", adb: "patch", tesseract: "ocr", msgfmt: "globe" };
    async function load(versions) {
      var res = await HT.api("tools", { query: { versions: versions ? 1 : 0 } });
      var tools = res.tools || {};
      S.tools = tools;
      var names = Object.keys(tools);
      var okN = names.filter(function (n) { return tools[n].installed; }).length;
      view.querySelector("#tl-grid").innerHTML =
        '<div class="row wrap gap-sm mb"><span class="chip accent">' + esc(L("یافت‌شده", "Found")) + ": " + HT.num(okN) + " / " + HT.num(names.length) + "</span>" +
        '<span class="chip ' + (okN === names.length ? "ok" : "warn") + '">' + esc(okN === names.length ? L("همه ابزارها موجودند", "All tools available") : L("برخی ابزارها نصب نیستند (اختیاری)", "Some tools are missing (optional)")) + "</span></div>" +
        '<div class="grid cols-2">' + names.map(function (n) {
          var t = tools[n];
          return '<div class="tool-card"><div class="ico">' + icon(KIND[n] || "tools", 18) + "</div>" +
            '<div class="grow" style="min-width:0"><div class="row between gap-sm"><b>' + esc(t.label || n) + '</b><span class="chip ' + (t.installed ? "ok" : "") + '">' + esc(t.installed ? L("موجود", "found") : L("نصب نیست", "not installed")) + "</span></div>" +
            '<div class="small muted mt-sm">' + esc(t.purpose || "") + "</div>" +
            (t.installed ? '<div class="tiny faint mono ltr mt-sm break">' + esc(t.path || "") + (t.version ? " · " + esc(t.version) : "") + "</div>"
              : '<div class="tiny muted mt-sm">' + esc(L("نصب: ", "Install: ")) + esc(t.hint || "-") + (t.url ? ' · <span class="mono ltr">' + esc(t.url) + "</span>" : "") + "</div>") +
            "</div></div>";
        }).join("") + "</div>";
    }
    view.querySelector("#tl-refresh").addEventListener("click", async function (ev) {
      await HT.withBusy(ev.currentTarget, async function () { await load(true); });
    });
    await load(false);
  };

  // ================================================================== help page
  function statusBadge(kind) {
    var map = {
      tested: ["ok", L("پیاده‌سازی و تست‌شده", "Implemented and tested")],
      unverified: ["warn", L("پیاده‌سازی‌شده اما تأییدنشده با مدل واقعی", "Implemented, unverified with a real model")],
      progress: ["info", L("در حال کار", "In progress")],
      planned: ["", L("برنامه‌ریزی‌شده", "Planned")],
      unsupported: ["bad", L("پشتیبانی نمی‌شود", "Unsupported")]
    };
    var it = map[kind] || map.planned;
    return '<span class="chip ' + it[0] + '">' + esc(it[1]) + "</span>";
  }

  HT.pages.help = async function (view) {
    var rows = [
      ["Core", L("خط لوله ترجمه (دسته‌بندی، حافظه نهان، تلاش دوباره، توقف/ادامه/لغو)", "Translation pipeline (batching, cache, retries, pause/resume/cancel)"), "tested"],
      ["Core", L("آداپتورهای فایل: txt، csv/tsv، po/pot، kv (ini/properties)، json، Android XML، Ren'Py tl، RPG Maker MV/MZ", "File adapters: txt, csv/tsv, po/pot, kv (ini/properties), json, Android XML, Ren'Py tl, RPG Maker MV/MZ"), "tested"],
      ["Core", L("خروجی هرگز روی فایل مبدأ نمی‌نویسد؛ رمزگذاری و ساختار تا حد امکان حفظ می‌شود", "Exports never overwrite source files; encoding/structure preserved where possible"), "tested"],
      ["Core", L("پروژه‌ها، پشتیبان‌گیری zip، بازیابی، کپی، بایگانی و حذف با پشتیبان", "Projects, zip backup, restore, duplicate, archive and delete-with-backup"), "tested"],
      ["Translation", L("ترجمه با Ollama / llama.cpp / API سازگار OpenAI / Argos / دستی / Mock", "Translation via Ollama / llama.cpp / OpenAI-compatible / Argos / Manual / Mock"), "unverified"],
      ["Translation", L("پروفایل‌های لحن (طبیعی، رسمی، محاوره‌ای و ...)", "Style profiles (natural, formal, colloquial, ...)"), "tested"],
      ["Translation", L("واژه‌نامه (ترجیحی/ممنوع/شخصیت/مکان/آیتم/مهارت/UI) با ورود/خروجی CSV و استخراج نامزد", "Glossary (preferred/forbidden/character/location/item/skill/UI) with CSV import/export and candidate extraction"), "tested"],
      ["Translation", L("حافظه ترجمه با جستجوی دقیق/مشابه (fuzzy)، تأیید و ورود/خروجی CSV", "Translation memory with exact/fuzzy search, approval and CSV import/export"), "tested"],
      ["Translation", L("بسته‌های ترجمه دستی (پرامپت‌های شماره‌دار و ثبت پاسخ)", "Manual translation packets (numbered prompts and answer merge)"), "tested"],
      ["Quality", L("مرکز QA: placeholder/تگ، واژه‌های ممنوع، واژه‌نامه، خطوط نامعتبر و قواعد فارسی/عربی + اصلاح خودکار", "QA center: placeholder/tag, forbidden terms, glossary, broken lines and Persian/Arabic rules + auto-fix"), "tested"],
      ["Persian", L("استودیوی فارسی و RTL: بررسی جهت‌ها، ی/ک عربی، فاصله‌ها، نیم‌فاصله، اعداد", "Persian & RTL studio: direction runs, Arabic yeh/kaf, spaces, ZWNJ, digits"), "tested"],
      ["Persian", L("شکل‌دهی حروف فارسی (shaper) در خروجی به‌صورت اختیاری", "Optional Persian shaping in exports"), "tested"],
      ["Fonts", L("استودیوی فونت: پوشش حروف فارسی، شکل‌دهی GSUB، مجوز جاسازی OS/2 fsType", "Font studio: Persian coverage, GSUB shaping, OS/2 fsType embedding permission"), "tested"],
      ["Android", L("بازرسی APK بدون تغییر، استخراج XMLهای متنی strings.xml و ورود آن‌ها", "Read-only APK inspection, extraction of plain-text strings.xml resources and import"), "tested"],
      ["Android", L("رمزگشایی APK با apktool و ساخت/امضای مجدد APK", "APK decode with apktool and rebuild/re-sign APK"), "progress"],
      ["Android", L("APKهایی که منابع آن‌ها کامپایل/باینری است بدون apktool", "APKs with compiled/binary resources without apktool"), "unsupported"],
      ["OCR", L("استودیوی OCR با Tesseract (تصویر محلی، اطمینان کلمات، تحلیل فارسی)", "OCR studio with Tesseract (local image, word confidence, Persian analysis)"), "unverified"],
      ["Patch", L("ساخت/بازرسی/اعمال/بازگردانی پچ .htpatch.zip با تأیید SHA-256 و پشتیبان", "Build/inspect/apply/roll back .htpatch.zip with SHA-256 verification and backups"), "tested"],
      ["Games", L("تشخیص موتور/پلتفرم از روی ساختار پوشه (Ren'Py، Unity، Unreal، Godot، RPG Maker، Android)", "Engine/platform detection from folder layout (Ren'Py, Unity, Unreal, Godot, RPG Maker, Android)"), "tested"],
      ["Games", L("استخراج/تزریق بسته‌های فشرده Unity، Unreal .locres/.pak، Godot .pck و .translation باینری", "Unity bundles, Unreal .locres/.pak, Godot .pck and binary .translation extraction/injection"), "planned"],
      ["Games", L("دور زدن DRM/آنتی‌چیت یا تغییر باینری‌های بازی", "Bypassing DRM/anti-cheat or modifying game binaries"), "unsupported"]
    ];
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("راهنما", "Help")) + '</h1><div class="lead">' +
      esc(L("شروع سریع، وضعیت صادقانه قابلیت‌ها و نکات امنیتی.", "Quick start, honest feature status and safety notes.")) + "</div></div>" +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("play", 18) + esc(L("شروع سریع", "Quick start")) + "</div>" +
      '<div class="steps">' +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("پروژه بسازید یا بازی را وارد کنید", "Create a project or import a game")) + '</b><div class="small muted">' +
      esc(L("از داشبورد: پوشه بازی (فقط فایل‌های متنی کپی می‌شوند)، فایل‌های متنی یا APK اندروید. هیچ فایل اصلی تغییر نمی‌کند.", "From the dashboard: a game folder (only text files are copied), text files, or an Android APK. Original files are never modified.")) + "</div></div></div>" +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("ارائه‌دهنده را تنظیم کنید", "Configure a provider")) + '</b><div class="small muted">' +
      esc(L("در «ارائه‌دهنده‌ها و تنظیمات» Ollama محلی، llama.cpp، یا API سازگار OpenAI را تنظیم و آزمایش کنید. بدون مدل محلی می‌توانید از «بسته‌های دستی» استفاده کنید.", "In Providers & settings configure and test local Ollama, llama.cpp, or an OpenAI-compatible API. Without a local model you can use Manual packets.")) + "</div></div></div>" +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("واژه‌نامه بسازید و ترجمه کنید", "Build a glossary and translate")) + '</b><div class="small muted">' +
      esc(L("در تب واژه‌نامه اصطلاحات را وارد یا استخراج کنید. در ویرایشگر دکمه «ترجمه» را بزنید؛ کار در پس‌زمینه اجرا می‌شود و قابل توقف/ادامه/لغو است.", "Add or extract terms in the Glossary tab. Click Translate in the project header; the job runs in the background and can be paused/resumed/cancelled.")) + "</div></div></div>" +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("بازبینی، QA و خروجی", "Review, QA and export")) + '</b><div class="small muted">' +
      esc(L("خطوط را در ویرایشگر ویرایش/تأیید کنید، در مرکز QA ایرادها را رفع کنید و از «خروجی و پچ» فایل‌ها یا پچ .htpatch.zip بگیرید.", "Edit/approve lines in the editor, fix issues in QA center and get files or a .htpatch.zip from Export & patch.")) + "</div></div></div>" +
      "</div></div>" +

      '<div class="card"><div class="card-title">' + icon("qa", 18) + esc(L("وضعیت واقعی قابلیت‌ها", "Honest feature status")) + "</div>" +
      '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("بخش", "Area")) + "</th><th>" + esc(L("قابلیت", "Feature")) + "</th><th>" + esc(L("وضعیت", "Status")) + "</th></tr></thead><tbody>" +
      rows.map(function (r) {
        return '<tr><td><span class="chip">' + esc(r[0]) + "</span></td><td>" + esc(r[1]) + "</td><td>" + statusBadge(r[2]) + "</td></tr>";
      }).join("") + "</tbody></table></div>" +
      '<div class="note mt-sm small">' + esc(L("«تأییدنشده با مدل واقعی» یعنی کد و آزمایش‌های خودکار با سرور ساختگی/آفلاین سبز هستند، اما کیفیت خروجی مدل‌های واقعی روی بازی‌های واقعی هنوز توسط ما ارزیابی نشده است. لطفاً قبل از انتشار عمومی خروجی را بازبینی کنید.", "\"Unverified with a real model\" means the code and automated tests pass against mock/offline servers, but output quality of real models on real games has not been evaluated by us yet. Please review output before publishing.")) + "</div></div>" +
      "</div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("alert", 18) + esc(L("محدودیت‌های شناخته‌شده", "Known limitations")) + "</div>" +
      '<ul class="list-clean col gap-sm small muted" style="line-height:1.9">' +
      "<li>• " + esc(L("فایل‌های باینری موتورها (Unity AssetBundle، Unreal .locres/.pak، Godot .pck) مستقیماً ویرایش نمی‌شوند.", "Engine binary formats (Unity AssetBundle, Unreal .locres/.pak, Godot .pck) are not edited directly.")) + "</li>" +
      "<li>• " + esc(L("منابع کامپایل‌شده APK بدون apktool قابل خواندن نیستند؛ apktool اختیاری است و خودکار نصب نمی‌شود.", "Compiled APK resources need apktool; it is optional and never auto-installed.")) + "</li>" +
      "<li>• " + esc(L("شکل‌دهی فارسی و فونت‌های راست‌به‌چپ به موتور بازی بستگی دارد؛ HomiTranslate متن را ترجمه می‌کند اما رندر بازی را تغییر نمی‌دهد.", "Persian shaping and RTL fonts depend on the game engine; HomiTranslate translates text but does not change the game's renderer.")) + "</li>" +
      "<li>• " + esc(L("ترجمه ماشینی بدون بازبینی انسانی برای انتشار تجاری توصیه نمی‌شود.", "Machine translation without human review is not recommended for commercial releases.")) + "</li>" +
      "<li>• " + esc(L("Tesseract و ابزارهای اندروید باید جداگانه نصب شوند.", "Tesseract and Android tools must be installed separately.")) + "</li>" +
      "</ul></div>" +

      '<div class="card"><div class="card-title">' + icon("qa", 18) + esc(L("امنیت و حریم خصوصی", "Security & privacy")) + "</div>" +
      '<ul class="list-clean col gap-sm small muted" style="line-height:1.9">' +
      "<li>• " + esc(L("سرور فقط روی 127.0.0.1 گوش می‌دهد و هر اجرا یک توکن تصادفی در صفحه HTML جاسازی می‌کند.", "The server only listens on 127.0.0.1 and embeds a random per-run token in the HTML page.")) + "</li>" +
      "<li>• " + esc(L("درخواست‌های تغییردهنده به هدر X-HT و توکن نیاز دارند؛ Origin/Host غیرمحلی رد می‌شوند.", "Mutating requests require the X-HT header and token; non-local Origin/Host are rejected.")) + "</li>" +
      "<li>• " + esc(L("CSP سخت‌گیرانه: بدون اسکریپت inline، بدون CDN و بدون منبع خارجی.", "Strict CSP: no inline scripts, no CDNs, no external resources.")) + "</li>" +
      "<li>• " + esc(L("هیچ تلمتری، تحلیل یا ارسال خودکار داده وجود ندارد. کلیدهای API فقط در config.local.json می‌مانند.", "No telemetry, analytics or automatic uploads. API keys stay in config.local.json only.")) + "</li>" +
      "<li>• " + esc(L("مسیرهای ورودی (آرشیو، پچ، آپلود) در برابر path traversal و zip bomb بررسی می‌شوند.", "Input paths (archives, patches, uploads) are validated against path traversal and zip bombs.")) + "</li>" +
      "</ul></div>" +

      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("درباره", "About")) + "</div>" +
      '<dl class="kv"><dt>' + esc(L("نسخه", "Version")) + "</dt><dd>" + esc((S.boot && S.boot.version) || "-") + "</dd>" +
      "<dt>" + esc(L("فضای کاری", "Workspace")) + '</dt><dd class="mono ltr break">' + esc((S.boot && S.boot.workspace) || "-") + "</dd>" +
      "<dt>" + esc(L("سازنده", "Author")) + '</dt><dd>Amir Homayoun Esmaeili · <a class="ltr" href="https://amirhomayoun.ir/" target="_blank" rel="noopener">amirhomayoun.ir</a></dd>' +
      "<dt>" + esc(L("مجوز", "License")) + "</dt><dd>MIT</dd></dl>" +
      '<div class="note mt-sm small">' + esc(L("HomiTranslate Studio یک پروژه متن‌باز MIT است. ابزارهای خارجی اختیاری مجوز خودشان را دارند و همراه برنامه توزیع نمی‌شوند.", "HomiTranslate Studio is an MIT open-source project. Optional external tools keep their own licenses and are not bundled.")) + "</div></div>" +

      '<div class="card"><div class="card-title">' + icon("globe", 18) + esc(L("سازنده و محصولات", "Author & products")) + "</div>" +
      '<div class="small muted">' + esc(L("HomiTranslate Studio ساخته‌ی امیر همایون اسمعیلی است؛ برنامه‌نویس و مهندس نرم‌افزار (اپ دسکتاپ، اندروید، وب، بازی و سئو).", "HomiTranslate Studio is built by Amir Homayoun Esmaeili, a software engineer building desktop, Android and web apps, games and SEO.")) + "</div>" +
      '<div class="row wrap gap-sm mt-sm">' +
      AUTHOR_LINKS.map(function (x) { return '<a class="btn sm" href="' + x[0] + '" target="_blank" rel="noopener">' + esc(L(x[1], x[2])) + "</a>"; }).join("") +
      "</div>" +
      '<div class="tiny faint mt-sm">' + esc(L("سایر محصولات و سایت‌ها:", "Other products & sites:")) + "</div>" +
      '<div class="row wrap gap-sm mt-sm">' +
      AUTHOR_PRODUCTS.map(function (x) { return '<a class="btn ghost sm" href="' + x[2] + '" target="_blank" rel="noopener">' + esc(L(x[0], x[1])) + "</a>"; }).join("") +
      "</div></div>" +
      "</div></div>";
  };
})();
