/* HomiTranslate Studio - QA center, manual packets, export & patch build */
(function () {
  "use strict";
  var HT = window.HT, S = HT.state, esc = HT.esc, icon = HT.icon, L = HT.L;

  HT.openLineInEditor = function (lineId) {
    S.pendingLineId = lineId;
    if (S.project) S.editor = null;
    HT.navigate("#/project/" + encodeURIComponent(S.projectId) + "/editor");
  };

  // ================================================================== QA tab
  HT.tabs.qa = async function (container, project) {
    var st = { severity: "", findings: [], latest: null, counts: {} };

    function summaryChips() {
      if (!st.latest) return '<span class="chip">' + esc(L("هنوز اجرا نشده", "Not run yet")) + "</span>";
      var s = st.latest.summary || {};
      var out = "";
      [["critical", "critical"], ["error", "error"], ["warning", "warning"], ["info", "info"]].forEach(function (k) {
        out += '<span class="badge-sev ' + k[0] + '">' + esc(k[0]) + ": " + HT.num(s[k[0]] || 0) + "</span>";
      });
      return out + '<span class="chip">' + esc(L("کل", "Total")) + ": " + HT.num(st.latest.total || 0) + "</span>";
    }

    function renderHead() {
      var host = container.querySelector("#qa-head");
      host.innerHTML =
        '<div class="card-title">' + icon("qa", 18) + esc(L("گزارش کیفیت", "Quality report")) + '<span class="spacer"></span>' +
        (st.latest ? '<span class="tiny faint">' + esc(L("آخرین اجرا: ", "Last run: ")) + esc(HT.fmtDate(st.latest.created_at)) + "</span>" : "") + "</div>" +
        '<div class="row wrap gap-sm mb">' + summaryChips() + "</div>" +
        '<div class="toolbar">' +
        '<button type="button" class="btn primary" id="qa-run">' + icon("play", 15) + esc(L("اجرای QA", "Run QA")) + "</button>" +
        '<label class="check"><input type="checkbox" id="qa-persian" checked> ' + esc(L("بررسی قواعد فارسی و RTL", "Check Persian / RTL rules")) + "</label>" +
        '<span class="grow"></span>' +
        '<button type="button" class="btn" id="qa-fix-all"' + (st.findings.some(function (f) { return f.fixable; }) ? "" : " disabled") + ">" + icon("wand", 15) + esc(L("اعمال همه اصلاحات خودکار", "Apply all automatic fixes")) + "</button>" +
        "</div>" +
        '<div class="note mt-sm">' + esc(L("QA قواعد قطعی را بررسی می‌کند: حفظ شدن placeholderها و تگ‌ها، خطوط خالی یا نامعتبر، واژه‌های ممنوع، ناسازگاری واژه‌نامه، متن‌های ترجمه‌نشده و خطاهای رایج فارسی/عربی. این بخش از مدل استفاده نمی‌کند و آفلاین است.", "QA checks deterministic rules: placeholder/tag preservation, empty or broken lines, forbidden terms, glossary mismatches, untranslated text and common Persian/Arabic mistakes. It does not use a model and works offline.")) +
        "</div>" +
        '<div class="divider"></div>' +
        '<div class="toolbar"><div class="pill-tabs" id="qa-sev">' +
        [["", L("همه", "All")], ["critical", "critical"], ["error", "error"], ["warning", "warning"], ["info", "info"], ["fixable", L("فقط قابل اصلاح", "Fixable only")]].map(function (it) {
          return '<button type="button" data-sev="' + it[0] + '"' + (st.severity === it[0] ? ' class="active"' : "") + ">" + esc(it[1]) + "</button>";
        }).join("") + "</div>" +
        '<span class="grow"></span><span class="chip" id="qa-count">0</span></div>';
      host.querySelector("#qa-run").addEventListener("click", async function (ev) {
        var b = ev.currentTarget;
        await HT.withBusy(b, async function () {
          var res = await HT.api("project/qa/run", { body: { id: project.id, check_persian: host.querySelector("#qa-persian").checked } });
          st.latest = res.latest; st.findings = (res.findings || []).slice();
          HT.applyCounts((S.project && S.project.counts) || {});
          renderHead(); renderFindings();
          HT.toast(L("QA تمام شد: ", "QA finished: ") + HT.num(res.total) + L(" یافته", " finding(s)"), res.total ? "warn" : "ok");
          HT.refreshProjectMeta();
        });
      });
      host.querySelector("#qa-fix-all").addEventListener("click", async function () {
        var fixable = st.findings.filter(function (f) { return f.fixable; });
        if (!fixable.length) return;
        var ok = await HT.confirm(L("اعمال اصلاحات خودکار", "Apply automatic fixes"),
          L("اصلاحات امن فارسی (ی/ک عربی، فاصله‌های تکراری، نیم‌فاصله و ...) روی ", "Safe Persian fixes (Arabic yeh/kaf, repeated spaces, ZWNJ, ...) are applied to ") + HT.num(fixable.length) + L(" خط اعمال می‌شود. متن اصلی شما در فایل بازی تغییر نمی‌کند. ادامه؟", " line(s) in the project database. Your source game files are untouched. Continue?"),
          { okLabel: L("اعمال اصلاحات", "Apply fixes") });
        if (!ok) return;
        try {
          var res = await HT.api("project/qa/fixes", { body: { id: project.id, apply_all: true } });
          HT.toast(L("اصلاح شد: ", "Fixed: ") + HT.num(res.count) + L(" خط", " line(s)"), "ok");
          if (res.applied && res.applied.length) showFixResult(res.applied);
          await reload();
        } catch (err) { HT.toast(err.message, "error"); }
      });
      host.querySelectorAll("#qa-sev [data-sev]").forEach(function (b) {
        b.addEventListener("click", async function () {
          st.severity = b.getAttribute("data-sev");
          host.querySelectorAll("#qa-sev [data-sev]").forEach(function (x) { x.classList.toggle("active", x === b); });
          await loadFindings();
        });
      });
    }

    function showFixResult(applied) {
      var m = HT.openModal({
        title: L("اصلاحات اعمال‌شده", "Applied fixes"), wide: true,
        body: '<div class="col gap-sm">' + applied.slice(0, 60).map(function (a) {
          return '<div class="tiny muted">' + esc(L("خط", "Line")) + " #" + esc(a.line_id) + (a.applied && a.applied.length ? ' · <span class="chip">' + esc(a.applied.join(", ")) + "</span>" : "") + "</div>" +
            '<div class="diff"><div class="before" dir="auto">' + esc(a.before) + '</div><div class="after" dir="auto">' + esc(a.after) + "</div></div>";
        }).join("") + "</div>",
        foot: '<button type="button" class="btn primary" data-close2>' + esc(L("بستن", "Close")) + "</button>"
      });
      m.root.querySelector("[data-close2]").addEventListener("click", m.close);
    }

    function renderFindings() {
      var host = container.querySelector("#qa-findings");
      var list = st.findings;
      if (st.severity === "fixable") list = list.filter(function (f) { return f.fixable; });
      else if (st.severity) list = list.filter(function (f) { return f.severity === st.severity; });
      container.querySelector("#qa-count").textContent = HT.num(list.length);
      if (!list.length) {
        host.innerHTML = '<div class="empty">' + icon("qa", 38) + "<h3>" + esc(L("یافته‌ای نیست", "No findings")) + "</h3><p>" +
          esc(st.latest ? L("با این فیلتر ایرادی وجود ندارد.", "No issues match this filter.") : L("برای بررسی پروژه دکمه «اجرای QA» را بزنید.", "Click \"Run QA\" to analyze the project.")) + "</p></div>";
        return;
      }
      host.innerHTML = '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("شدت", "Severity")) + "</th><th>" + esc(L("خط", "Line")) + "</th><th>" +
        esc(L("پیام", "Message")) + "</th><th>" + esc(L("متن", "Text")) + "</th><th></th></tr></thead><tbody>" +
        list.map(function (f) {
          return '<tr><td>' + HT.sevChip(f.severity) + (f.fixable ? ' <span class="chip accent" title="' + esc(L("قابل اصلاح خودکار", "Auto-fixable")) + '">' + icon("wand", 11) + "</span>" : "") + "</td>" +
            '<td class="num">#' + esc(f.line_id) + '<div class="tiny faint mono">' + esc(f.rel_path || "") + "</div></td>" +
            '<td>' + esc(f.message) + '<div class="tiny faint mono">' + esc(f.code) + "</div></td>" +
            '<td style="max-width:340px"><div dir="auto" class="small">' + esc(f.src || "") + '</div><div dir="auto" class="small muted">' + (f.tr ? "→ " + esc(f.tr) : "—") + "</div></td>" +
            '<td class="actions"><button type="button" class="btn sm" data-qa-open="' + esc(f.line_id) + '">' + esc(L("باز کردن", "Open")) + "</button></td></tr>";
        }).join("") + "</tbody></table></div>";
      host.querySelectorAll("[data-qa-open]").forEach(function (b) {
        b.addEventListener("click", function () { HT.openLineInEditor(Number(b.getAttribute("data-qa-open"))); });
      });
    }

    async function loadFindings() {
      var res = await HT.api("project/qa", { query: { id: project.id, severity: (st.severity && st.severity !== "fixable") ? st.severity : "", limit: 1000 } });
      st.findings = res.findings || []; st.latest = res.latest; st.counts = res.counts || {};
      renderHead(); renderFindings();
    }
    async function reload() { await loadFindings(); }

    container.innerHTML = '<div class="card mb" id="qa-head"></div><div class="card" id="qa-findings"><div class="loading"><span class="spinner"></span></div></div>';
    var initial = await HT.api("project/qa", { query: { id: project.id, limit: 1000 } });
    st.findings = initial.findings || []; st.latest = initial.latest; st.counts = initial.counts || {};
    renderHead(); renderFindings();
  };

  // ================================================================== manual packets tab
  HT.tabs.manual = async function (container, project) {
    var st = { packets: [], total: 0, remaining: 0, answers: {} };
    var providerWarn = S.cfg && S.cfg.backend !== "manual"
      ? '<div class="note info mb">' + esc(L("ارائه‌دهنده فعال «", "The active provider is \"")) + esc(HT.providerLabel(S.cfg.backend)) +
        esc(L("\" است، اما این بخش هیچ مدلی را صدا نمی‌زند: پرامپت‌ها را در هر چت رایگان (یا مدل محلی) بچسبانید و پاسخ را برگردانید.", "\", but this tab never calls a model: paste the prompts in any free chat (or local model) and return the answers.")) + "</div>"
      : "";

    container.innerHTML = providerWarn +
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("wand", 18) + esc(L("ساخت بسته‌های ترجمه دستی", "Build manual translation packets")) + "</div>" +
      '<p class="small muted" style="line-height:1.8;margin:0 0 10px">' + esc(L("خطوط در انتظار به بسته‌هایی تقسیم می‌شوند که در یک چت معمولی جا می‌شوند. هر بسته یک پرامپت آماده با واژه‌نامه مرتبط است. پاسخ مدل را دقیقاً با شماره خط‌ها برگردانید.", "Pending lines are split into packets that fit a normal chat box. Each packet is a ready prompt with the relevant glossary. Return the model answer with the line numbers intact.")) + "</p>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("حداکثر کاراکتر هر بسته", "Max characters per packet")) + '</label><input class="input" type="number" id="mn-chars" value="7000" min="1000" max="30000" step="500"></div>' +
      '<div class="field"><label>' + esc(L("حداکثر خط در هر بسته", "Max lines per packet")) + '</label><input class="input" type="number" id="mn-lines" value="60" min="1" max="200"></div>' +
      "</div>" +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="mn-build">' + icon("wand", 15) + esc(L("ساخت بسته‌ها", "Build packets")) + "</button>" +
      '<span class="chip" id="mn-remaining">' + esc(L("در انتظار", "Pending")) + ": -</span></div></div>" +
      '<div id="mn-packets"><div class="empty">' + icon("wand", 38) + "<h3>" + esc(L("هنوز بسته‌ای ساخته نشده", "No packets yet")) + "</h3><p>" +
      esc(L("دکمه «ساخت بسته‌ها» را بزنید.", "Click \"Build packets\".")) + "</p></div></div>" +
      "</div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("upload", 18) + esc(L("برگرداندن پاسخ‌ها", "Return answers")) + "</div>" +
      '<p class="small muted" style="line-height:1.8;margin:0 0 8px">' + esc(L("پاسخ یک یا چند بسته را اینجا بچسبانید. قالب‌های پذیرفته‌شده: «[شماره خط] متن ترجمه» در هر خط، یا JSON مثل {\"12\": \"متن\"}. placeholderها باید حفظ شوند وگرنه آن خط رد می‌شود.", "Paste the answer of one or more packets here. Accepted formats: \"[line id] translation text\" per line, or JSON such as {\"12\": \"text\"}. Placeholders must be preserved or that line is rejected.")) + "</p>" +
      '<textarea class="textarea" id="mn-answer" rows="9" dir="auto" placeholder="[12] سلام مسافر&#10;[13] به الدریا خوش آمدی"></textarea>' +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="mn-merge">' + icon("check", 15) + esc(L("ثبت پاسخ‌ها", "Merge answers")) + "</button>" +
      '<span class="tiny muted">' + esc(L("فقط خطوط در انتظار پذیرفته می‌شوند.", "Only pending lines are accepted.")) + "</span></div>" +
      '<div id="mn-result" class="mt"></div></div>' +

      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("راهنما", "How it works")) + "</div>" +
      '<div class="steps">' +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("بسته را کپی کنید", "Copy a packet")) + "</b><div class=\"small muted\">" + esc(L("متن پرامپت را کپی و در چت مدل مورد علاقه‌تان بچسبانید.", "Copy the prompt text and paste it in any model chat.")) + "</div></div></div>" +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("پاسخ را برگردانید", "Return the answer")) + "</b><div class=\"small muted\">" + esc(L("پاسخ را در کادر سمت چپ بچسبانید؛ خطوط معتبر در پایگاه داده ذخیره می‌شوند و در حافظه نهان قرار می‌گیرند.", "Paste the answer in the box on this side; valid lines are saved in the project database and cached.")) + "</div></div></div>" +
      '<div class="step"><span class="num"></span><div><b>' + esc(L("QA را اجرا کنید", "Run QA")) + "</b><div class=\"small muted\">" + esc(L("بعد از ثبت، در تب QA ایرادها را بررسی و خطوط را تأیید کنید.", "After merging, review issues in the QA tab and approve lines.")) + "</div></div></div>" +
      "</div></div></div></div>";

    function renderPackets() {
      var host = container.querySelector("#mn-packets");
      container.querySelector("#mn-remaining").textContent = L("در انتظار", "Pending") + ": " + HT.num(st.remaining);
      if (!st.packets.length) {
        host.innerHTML = '<div class="card empty">' + icon("check", 38) + "<h3>" + esc(L("خط در انتظاری نیست", "No pending lines")) + "</h3><p>" +
          esc(L("همه خطوط ترجمه، رد یا تأیید شده‌اند. اگر بسته جدیدی نیاز دارید، خطوط را در ویرایشگر بازنشانی کنید.", "All lines are translated, skipped or approved. Reset lines in the editor if you need new packets.")) + "</p></div>";
        return;
      }
      host.innerHTML = '<div class="card mb"><div class="row wrap gap-sm"><span class="chip accent">' + esc(L("بسته‌ها", "Packets")) + ": " + HT.num(st.packets.length) + "</span>" +
        '<span class="chip">' + esc(L("کل بسته‌های ساخته‌شده", "Total packets built")) + ": " + HT.num(st.total) + "</span></div></div>" +
        st.packets.map(function (pk, i) {
          return '<div class="card mb" data-packet="' + i + '">' +
            '<div class="card-title">' + icon("file", 16) + esc(L("بسته", "Packet")) + " " + HT.num(i + 1) +
            '<span class="chip">' + esc(L("خطوط", "Lines")) + ": " + HT.num(pk.ids.length) + '</span><span class="spacer"></span>' +
            '<button type="button" class="btn sm" data-copy="' + i + '">' + icon("copy", 13) + esc(L("کپی پرامپت", "Copy prompt")) + "</button></div>" +
            '<div class="tiny muted mb">IDs: <span class="mono ltr">' + esc(pk.ids.join(", ")) + "</span></div>" +
            '<div class="code" style="max-height:210px;overflow:auto">' + esc(pk.prompt) + "</div>" +
            "</div>";
        }).join("");
      host.querySelectorAll("[data-copy]").forEach(function (b) {
        b.addEventListener("click", function () {
          var pk = st.packets[Number(b.getAttribute("data-copy"))];
          HT.copy(pk.prompt);
        });
      });
    }

    container.querySelector("#mn-build").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/manual/packets", { body: {
          id: project.id, max_chars: Number(container.querySelector("#mn-chars").value) || 7000,
          max_lines: Number(container.querySelector("#mn-lines").value) || 60
        } });
        st.packets = res.packets || []; st.total = res.total || 0; st.remaining = res.remaining || 0;
        renderPackets();
        if (st.total > st.packets.length) HT.toast(L("فقط ۱۰۰ بسته اول نمایش داده می‌شود؛ پاسخ‌ها را دسته‌ای ثبت کنید.", "Only the first 100 packets are shown; merge answers in batches."), "warn", 7000);
        HT._editorLoadRows && HT._editorLoadRows().catch(function () { });
      });
    });

    container.querySelector("#mn-merge").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var text = container.querySelector("#mn-answer").value;
      if (!text.trim()) { HT.toast(L("پاسخ را در کادر بچسبانید", "Paste the answer in the box"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/manual/merge", { body: { id: project.id, text: text } });
        st.remaining = res.remaining;
        HT.applyCounts(res.counts || {});
        container.querySelector("#mn-remaining").textContent = L("در انتظار", "Pending") + ": " + HT.num(st.remaining);
        var out = container.querySelector("#mn-result");
        var bad = res.bad || [], unknown = res.unknown || [], missing = res.missing_in_answer || [];
        out.innerHTML = '<div class="alert-strip ' + (res.ok ? "ok" : "warn") + '">' + icon(res.ok ? "check" : "alert", 18) +
          '<div class="grow">' + esc(L("ثبت شد: ", "Accepted: ")) + "<b>" + HT.num(res.ok) + "</b> " +
          (bad.length ? " · " + esc(L("ردشده (placeholder ناقص): ", "rejected (placeholder mismatch): ")) + '<span class="mono">' + esc(bad.join(", ")) + "</span>" : "") +
          (unknown.length ? " · " + esc(L("شناسه ناشناس: ", "unknown ids: ")) + '<span class="mono">' + esc(unknown.join(", ")) + "</span>" : "") +
          (missing.length ? " · " + esc(L("بدون پاسخ در این متن: ", "missing in answer: ")) + HT.num(missing.length) : "") +
          "</div></div>";
        HT.toast(L("پاسخ‌ها ثبت شد: ", "Merged: ") + HT.num(res.ok) + L(" خط", " line(s)"), res.ok ? "ok" : "warn");
        if (res.ok > 0) {
          container.querySelector("#mn-answer").value = "";
          HT.refreshProjectMeta();
        }
      });
    });

    st.remaining = (S.project && S.project.counts && S.project.counts.pending) || 0;
    container.querySelector("#mn-remaining").textContent = L("در انتظار", "Pending") + ": " + HT.num(st.remaining);
  };

  // ================================================================== export & patch tab
  HT.tabs.export = async function (container, project) {
    var lastSaved = null, lastPatch = null;
    var files = project.files || [];
    container.innerHTML =
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("download", 18) + esc(L("خروجی فایل‌های ترجمه‌شده", "Export translated files")) + "</div>" +
      '<p class="small muted" style="line-height:1.8;margin:0 0 10px">' + esc(L("خروجی‌ها در پوشه exports پروژه ذخیره می‌شوند و هرگز روی فایل‌های اصلی بازی نوشته نمی‌شوند. فقط خطوط با وضعیت ترجمه‌شده، ویرایش‌شده، بازبینی یا تأییدشده در خروجی می‌آیند.", "Outputs are saved under the project's exports folder and never overwrite your source game files. Only translated, edited, review or approved lines are rendered.")) + "</p>" +
      '<div class="row wrap gap-sm mb">' +
      '<button type="button" class="btn primary" data-exp="all">' + icon("download", 15) + esc(L("خروجی کامل (فایل‌ها + CSVها + QA + TM)", "Full export (files + CSVs + QA + TM)")) + "</button>" +
      '<button type="button" class="btn" data-exp="files">' + esc(L("فقط فایل‌های ترجمه‌شده", "Translated files only")) + "</button>" +
      "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("خروجی یک فایل خاص", "Export one file")) + '</label><div class="row"><select class="select grow" id="ex-file">' +
      files.map(function (f) { return '<option value="' + esc(f.id) + '">' + esc(f.rel_path) + "</option>"; }).join("") + '</select><button type="button" class="btn" id="ex-one">' + esc(L("خروجی", "Export")) + "</button></div></div>" +
      '<div class="field"><label>' + esc(L("گزارش‌ها و داده‌ها", "Reports & data")) + '</label><div class="row wrap gap-sm">' +
      '<button type="button" class="btn sm" data-exp="texts">texts.csv</button>' +
      '<button type="button" class="btn sm" data-exp="glossary">glossary.csv</button>' +
      '<button type="button" class="btn sm" data-exp="qa-json">qa.json</button>' +
      '<button type="button" class="btn sm" data-exp="qa-csv">qa.csv</button>' +
      '<button type="button" class="btn sm" data-exp="tm">tm.csv</button>' +
      "</div></div></div>" +
      '<label class="check mt"><input type="checkbox" id="ex-shape"> ' + esc(L("اعمال شکل‌دهی حروف فارسی (shaping) روی خروجی", "Apply Persian shaping on output")) + "</label>" +
      '<div class="hint">' + esc(L("فقط برای موتورها/فونت‌هایی لازم است که حروف فارسی را به هم نمی‌چسبانند. متن داخل پایگاه داده پروژه تغییر نمی‌کند؛ فقط خروجی شکل می‌گیرد.", "Only needed for engines/fonts that do not join Arabic letters. The project database stays unchanged; only the output is shaped.")) + "</div>" +
      '<div id="ex-result" class="mt"></div></div>' +

      '<div class="card"><div class="card-title">' + icon("patch", 18) + esc(L("ساخت پچ ترجمه", "Build translation patch")) + "</div>" +
      '<p class="small muted" style="line-height:1.8;margin:0 0 10px">' + esc(L("یک فایل .htpatch.zip امن ساخته می‌شود که مسیر، حجم و SHA-256 هر فایل ترجمه‌شده را در manifest دارد. این پچ فایل‌های بازی شما را تغییر نمی‌دهد؛ برای اعمال، از تب «ابزار پچ» استفاده کنید.", "A safe .htpatch.zip is built with the path, size and SHA-256 of each translated file in its manifest. Building never touches your game files; use the Patch tools page to apply it.")) + "</p>" +
      '<div class="field"><label>' + esc(L("یادداشت پچ (اختیاری)", "Patch note (optional)")) + '</label><input class="input" id="pb-note" placeholder="' + esc(L("مثلاً: ترجمه فارسی نسخه ۱", "e.g. Persian translation v1")) + '"></div>' +
      '<label class="check mt"><input type="checkbox" id="pb-shape"> ' + esc(L("اعمال shaping در پچ", "Shape text in patch")) + "</label>" +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="pb-build">' + icon("patch", 15) + esc(L("ساخت پچ", "Build patch")) + "</button>" +
      '<button type="button" class="btn ghost" data-go-patch>' + icon("external", 14) + esc(L("رفتن به ابزار پچ", "Open patch tools")) + "</button></div>" +
      '<div id="pb-result" class="mt"></div></div>' +
      "</div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("backup", 18) + esc(L("آخرین خروجی‌ها", "Recent exports")) + "</div>" +
      ((project.exports || []).length ? '<div class="col gap-sm">' + project.exports.map(function (e) {
        return '<div class="row top gap-sm"><span class="chip">' + esc(e.kind) + '</span><div class="grow small break mono ltr">' + esc(e.path) +
          '<div class="tiny faint">' + esc(HT.fmtDate(e.created_at)) + "</div></div></div>";
      }).join("") + "</div>" : '<div class="empty"><p>' + esc(L("هنوز خروجی‌ای ساخته نشده است.", "No exports yet.")) + "</p></div>") +
      "</div>" +
      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("یادآوری امنیتی", "Security reminder")) + "</div>" +
      '<div class="note">' + esc(L("فایل‌های اصلی بازی شما هرگز تغییر نمی‌کنند. برای اعمال پچ روی یک کپی از بازی، ابزار پچ مقصد را بررسی می‌کند، پشتیبان می‌سازد و امکان بازگردانی دارد.", "Your original game files are never modified. To apply a patch to a copy of a game, patch tools verify the archive, create backups and support rollback.")) + "</div></div>" +
      "</div></div>";

    function showResult(saved) {
      var host = container.querySelector("#ex-result");
      if (!saved || !saved.length) { host.innerHTML = ""; return; }
      host.innerHTML = '<div class="alert-strip ok">' + icon("check", 18) + '<div class="grow">' + esc(L("ذخیره شد: ", "Saved: ")) + HT.num(saved.length) + L(" فایل", " file(s)") + "</div></div>" +
        '<div class="col gap-sm">' + saved.map(function (p) {
          return '<div class="row gap-sm"><div class="code grow" style="padding:6px 9px">' + esc(p) + '</div><button type="button" class="btn sm" data-copy-path="' + esc(p) + '">' + icon("copy", 13) + "</button></div>";
        }).join("") + "</div>";
      host.querySelectorAll("[data-copy-path]").forEach(function (b) {
        b.addEventListener("click", function () { HT.copy(b.getAttribute("data-copy-path")); });
      });
    }
    async function doExport(btn, body) {
      await HT.withBusy(btn, async function () {
        var shape = container.querySelector("#ex-shape").checked;
        var res = await HT.api("project/export", { body: Object.assign({ id: project.id, shape: shape }, body) });
        lastSaved = res.saved || [];
        showResult(lastSaved);
        HT.toast(L("خروجی ذخیره شد: ", "Export saved: ") + HT.num(lastSaved.length) + L(" فایل", " file(s)"), "ok");
        HT.refreshProjectMeta();
      });
    }
    container.querySelectorAll("[data-exp]").forEach(function (b) {
      b.addEventListener("click", function () { doExport(b, { kind: b.getAttribute("data-exp") }); });
    });
    container.querySelector("#ex-one").addEventListener("click", function (ev) {
      var sel = container.querySelector("#ex-file");
      if (!sel.value) { HT.toast(L("فایلی در پروژه نیست", "No files in this project"), "warn"); return; }
      doExport(ev.currentTarget, { kind: "file", file_id: Number(sel.value) });
    });
    container.querySelector("[data-go-patch]").addEventListener("click", function () { HT.navigate("#/patch"); });
    container.querySelector("#pb-build").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/patch/build", { body: {
          id: project.id, note: container.querySelector("#pb-note").value.trim(), shape: container.querySelector("#pb-shape").checked
        } });
        lastPatch = res;
        var info = res.info || {};
        var filesN = (info.files || []).length;
        container.querySelector("#pb-result").innerHTML =
          '<div class="alert-strip ok">' + icon("check", 18) + '<div class="grow">' + esc(L("پچ ساخته شد (", "Patch built (")) + HT.num(filesN) + " " + esc(L("فایل، ", " file(s), ")) +
          (info.ok ? esc(L("بازرسی سالم", "verification OK")) : esc(L("خطا در بازرسی", "verification errors"))) + ")</div></div>" +
          '<div class="row gap-sm"><div class="code grow" style="padding:6px 9px">' + esc(res.path) + '</div>' +
          '<button type="button" class="btn sm" id="pb-copy">' + icon("copy", 13) + "</button></div>" +
          '<div class="tiny muted mt-sm">SHA-256: <span class="mono ltr">' + esc(info.sha256 || "-") + "</span></div>" +
          (info.errors && info.errors.length ? '<div class="note bad mt-sm">' + esc(info.errors.join("; ")) + "</div>" : "");
        container.querySelector("#pb-copy").addEventListener("click", function () { HT.copy(res.path); });
        HT.toast(L("پچ ساخته شد", "Patch built"), "ok");
        HT.refreshProjectMeta();
      });
    });
  };
})();
