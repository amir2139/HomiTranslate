/* HomiTranslate Studio - translation editor, translation memory, glossary */
(function () {
  "use strict";
  var HT = window.HT, S = HT.state, esc = HT.esc, icon = HT.icon, L = HT.L;

  // ================================================================== editor tab
  var FILTERS = ["all", "pending", "done", "edited", "review", "approved", "flagged", "skip", "issues"];

  function filterLabel(f) {
    var map = {
      all: L("همه خطوط", "All lines"), pending: L("در انتظار", "Pending"), done: L("ترجمه‌شده", "Translated"),
      edited: L("ویرایش‌شده", "Edited"), review: L("نیاز به بازبینی", "Needs review"), approved: L("تأییدشده", "Approved"),
      flagged: L("علامت‌خورده", "Flagged"), skip: L("ردشده", "Skipped"), issues: L("دارای ایراد QA", "Has QA issues")
    };
    return map[f] || f;
  }
  HT.filterLabel = filterLabel;

  function ed() {
    if (!S.editor) S.editor = { id: null, filter: "all", fileId: null, q: "", offset: 0, limit: 100, total: 0, rows: [], selectedId: null, selected: {}, current: null, dirty: false, suggest: [] };
    return S.editor;
  }

  HT.tabs.editor = async function (container, project) {
    var e = ed();
    if (e.id !== project.id) { S.editor = null; e = ed(); e.id = project.id; }
    container.innerHTML =
      '<div class="editor">' +
      '<div class="pane files-pane" id="ed-files"></div>' +
      '<div class="pane" id="ed-list">' +
      '<div class="pane-head">' +
      '<input class="input grow" id="ed-search" placeholder="' + esc(L("جستجو در متن مبدأ، ترجمه یا یادداشت...", "Search source, translation or note...")) + '" value="' + esc(e.q) + '">' +
      '<button type="button" class="icon-btn" id="ed-reload" title="' + esc(L("بارگذاری مجدد", "Reload")) + '">' + icon("refresh", 16) + "</button>" +
      "</div>" +
      '<div class="pane-body" id="ed-rows"><div class="loading"><span class="spinner"></span></div></div>' +
      '<div class="pane-foot" id="ed-foot"></div>' +
      "</div>" +
      '<div class="pane detail-pane" id="ed-detail"></div>' +
      "</div>";

    var search = container.querySelector("#ed-search");
    var reload = async function () { await loadRows(true); };
    search.addEventListener("input", HT.debounce(function () { e.q = search.value.trim(); e.offset = 0; loadRows(true).catch(function (err) { HT.toast(err.message, "error"); }); }, 300));
    container.querySelector("#ed-reload").addEventListener("click", function () { refreshAll(); });

    async function refreshAll() {
      try {
        var proj = await HT.api("project", { query: { id: project.id } });
        S.project = proj; project = proj;
        renderFiles();
        await loadRows(true);
      } catch (err) { HT.toast(err.message, "error"); }
    }
    HT._editorRefresh = refreshAll;

    function renderFiles() {
      var p = S.project || project;
      var files = p.files || [];
      var c = p.counts || {};
      var countsByFilter = {
        all: c.total || 0, pending: c.pending || 0, done: c.done || 0, edited: c.edited || 0,
        review: c.review || 0, approved: c.approved || 0, flagged: (c.flagged || 0) + (c.failed || 0), skip: c.skip || 0
      };
      var html = '<div class="pane-head"><div class="title">' + icon("folder", 15) + " " + esc(L("فیلترها و فایل‌ها", "Filters & files")) + "</div></div>" +
        '<div class="pane-body">' +
        '<div class="side-section"><div class="side-label">' + esc(L("وضعیت", "Status")) + "</div>";
      FILTERS.forEach(function (f) {
        var n = countsByFilter[f];
        if (f === "issues") n = p.qa_latest ? p.qa_latest.total : "";
        html += '<button type="button" class="side-item' + (e.filter === f && e.fileId === null ? " active" : "") + '" data-filter="' + f + '">' +
          icon(f === "issues" ? "alert" : f === "all" ? "file" : "edit", 14) + '<span class="label" style="direction:inherit">' + esc(filterLabel(f)) + "</span>" +
          (n !== "" && n !== undefined ? '<span class="n">' + HT.num(n) + "</span>" : "") + "</button>";
      });
      html += '</div><div class="side-section"><div class="side-label">' + esc(L("فایل‌ها", "Files")) + "</div>" +
        '<button type="button" class="side-item' + (e.fileId === null && e.filter !== "issues" ? "" : "") + '" data-file="">' +
        icon("file", 14) + '<span class="label" style="direction:inherit">' + esc(L("همه فایل‌ها", "All files")) + '</span><span class="n">' + HT.num(files.length) + "</span></button>";
      files.forEach(function (f) {
        html += '<button type="button" class="side-item' + (e.fileId === f.id ? " active" : "") + '" data-file="' + esc(f.id) + '" title="' + esc(f.rel_path) + '">' +
          icon("file", 14) + '<span class="label">' + esc(f.rel_path.split("/").pop()) + "</span>" +
          '<span class="n">' + HT.num(f.entries || 0) + "</span></button>";
      });
      html += '</div></div>';
      var pane = container.querySelector("#ed-files");
      pane.innerHTML = html;
      pane.querySelectorAll("[data-filter]").forEach(function (b) {
        b.addEventListener("click", async function () {
          e.filter = b.getAttribute("data-filter"); e.fileId = null; e.offset = 0;
          renderFiles(); await loadRows(true);
        });
      });
      pane.querySelectorAll("[data-file]").forEach(function (b) {
        b.addEventListener("click", async function () {
          var v = b.getAttribute("data-file");
          e.fileId = v ? Number(v) : null; e.offset = 0;
          if (v) e.filter = "all";
          renderFiles(); await loadRows(true);
        });
      });
      var addBtn = '<button type="button" class="btn sm block" id="ed-add-file" style="margin:8px 10px">' + icon("plus", 14) + esc(L("افزودن فایل", "Add file")) + "</button>";
      pane.querySelector(".pane-body").insertAdjacentHTML("beforeend", addBtn);
      pane.querySelector("#ed-add-file").addEventListener("click", function () {
        HT.openAddFile(S.project, function () { refreshAll(); });
      });
    }

    async function loadRows(keepSelection) {
      var res = await HT.api("project/lines", {
        query: { id: project.id, filter: e.filter, q: e.q, file_id: e.fileId, offset: e.offset, limit: e.limit }
      });
      e.rows = res.rows || [];
      e.total = res.total || 0;
      HT.applyCounts(res.counts || {});
      renderRows();
      if (!keepSelection || !e.current) {
        if (e.selectedId) {
          var exists = e.rows.some(function (r) { return r.id === e.selectedId; });
          if (!exists) { e.selectedId = null; e.current = null; e.dirty = false; renderDetail(); }
        }
      }
    }
    HT._editorLoadRows = function () { return loadRows(true); };

    function renderRows() {
      var host = container.querySelector("#ed-rows");
      if (!e.rows.length) {
        host.innerHTML = '<div class="empty">' + icon("file", 38) + "<h3>" + esc(L("خطی در این نما نیست", "No lines in this view")) + "</h3><p>" +
          esc(L("فیلتر یا عبارت جستجو را تغییر دهید یا فایل جدیدی وارد کنید.", "Change the filter/search, or import a file.")) + "</p></div>";
      } else {
        host.innerHTML = '<div class="line-list">' + e.rows.map(function (r) {
          var tr = r.tr == null ? "" : r.tr;
          var issues = r.issues || [];
          var worst = issues.some(function (i) { return i.severity === "critical" || i.severity === "error"; }) ? "error" :
            issues.some(function (i) { return i.severity === "warning"; }) ? "warning" : issues.length ? "info" : "";
          return '<div class="line-row' + (r.id === e.selectedId ? " selected" : "") + '" data-line="' + esc(r.id) + '">' +
            '<input type="checkbox" data-check="' + esc(r.id) + '"' + (e.selected[r.id] ? " checked" : "") + ">" +
            '<span class="status-dot ' + esc(r.status) + '" title="' + esc(HT.statusLabel(r.status)) + '"></span>' +
            '<div class="body"><div class="src" dir="auto">' + esc(r.src) + "</div>" +
            '<div class="tr' + (tr ? "" : " empty") + '" dir="auto">' + esc(tr || L("— بدون ترجمه —", "— untranslated —")) + "</div></div>" +
            '<div class="side"><span class="id">#' + esc(r.id) + "</span>" +
            (issues.length ? '<span class="badge-sev ' + worst + '">' + HT.num(issues.length) + "</span>" : "") +
            (r.note ? '<span class="tiny faint" title="' + esc(r.note) + '">' + icon("info", 12) + "</span>" : "") +
            "</div></div>";
        }).join("") + "</div>";
      }
      host.querySelectorAll(".line-row").forEach(function (row) {
        row.addEventListener("click", async function (ev) {
          if (ev.target && ev.target.tagName === "INPUT") return;
          await selectLine(Number(row.getAttribute("data-line")));
        });
      });
      host.querySelectorAll("[data-check]").forEach(function (cb) {
        cb.addEventListener("click", function (ev) { ev.stopPropagation(); });
        cb.addEventListener("change", function () {
          var id = Number(cb.getAttribute("data-check"));
          if (cb.checked) e.selected[id] = true; else delete e.selected[id];
          renderFoot();
        });
      });
      renderFoot();
    }

    function selectedIds() { return Object.keys(e.selected).map(Number); }
    function renderFoot() {
      var foot = container.querySelector("#ed-foot");
      var ids = selectedIds();
      var start = e.total ? e.offset + 1 : 0, end = Math.min(e.total, e.offset + e.limit);
      var page = Math.floor(e.offset / e.limit) + 1, pages = Math.max(1, Math.ceil(e.total / e.limit));
      foot.innerHTML =
        '<button type="button" class="btn ghost sm" id="ed-prev"' + (e.offset <= 0 ? " disabled" : "") + ' title="' + esc(L("صفحه قبل", "Previous page")) + '">' + icon("chevronLeft", 14) + "</button>" +
        '<span class="tiny muted">' + HT.num(start) + "–" + HT.num(end) + " / " + HT.num(e.total) + "</span>" +
        '<button type="button" class="btn ghost sm" id="ed-next"' + (e.offset + e.limit >= e.total ? " disabled" : "") + ' title="' + esc(L("صفحه بعد", "Next page")) + '">' + icon("chevronRight", 14) + "</button>" +
        '<span class="grow"></span>' +
        (ids.length ? '<span class="chip accent">' + esc(L("انتخاب‌شده", "Selected")) + ": " + HT.num(ids.length) + "</span>" +
          '<select class="select" id="ed-bulk" style="width:auto;padding:4px 8px;font-size:.8rem"><option value="">' + esc(L("تغییر وضعیت...", "Set status...")) + "</option>" +
          ["pending", "done", "edited", "review", "approved", "skip", "flagged"].map(function (s) {
            return '<option value="' + s + '">' + esc(HT.statusLabel(s)) + "</option>";
          }).join("") + '<option value="__reset">' + esc(L("بازنشانی به در انتظار", "Reset to pending")) + "</option></select>" : "");
      var prev = foot.querySelector("#ed-prev"), next = foot.querySelector("#ed-next"), bulk = foot.querySelector("#ed-bulk");
      var advance = async function (delta) {
        if (await saveCurrentIfDirty()) {
          e.offset = Math.max(0, e.offset + delta);
          await loadRows(false).catch(function (err) { HT.toast(err.message, "error"); });
          container.querySelector("#ed-rows").scrollTop = 0;
        }
      };
      prev.addEventListener("click", function () { advance(-e.limit); });
      next.addEventListener("click", function () { advance(e.limit); });
      if (bulk) bulk.addEventListener("change", async function () {
        var val = bulk.value; if (!val) return;
        var sel = selectedIds(); if (!sel.length) return;
        try {
          if (val === "__reset") {
            var r1 = await HT.api("project/lines/reset", { body: { id: project.id, ids: sel } });
            HT.applyCounts(r1.counts || {});
          } else {
            var r2 = await HT.api("project/lines/status", { body: { id: project.id, ids: sel, status: val } });
            HT.applyCounts(r2.counts || {});
          }
          e.selected = {};
          if (e.current && sel.indexOf(e.current.id) >= 0) { e.current.status = val === "__reset" ? "pending" : val; e.dirty = false; }
          await loadRows(true);
          renderDetail();
        } catch (err) { HT.toast(err.message, "error"); }
        bulk.value = "";
      });
    }

    function markRowSelected() {
      container.querySelectorAll(".line-row").forEach(function (r) {
        r.classList.toggle("selected", Number(r.getAttribute("data-line")) === e.selectedId);
      });
    }

    async function selectLine(id) {
      if (e.dirty && e.current && e.current.id !== id) {
        var saved = await saveCurrentIfDirty();
        if (!saved) return;
      }
      try {
        var res = await HT.api("project/line", { query: { id: project.id, line_id: id } });
        e.selectedId = id; e.current = res.row; e.dirty = false; e.suggest = [];
        HT.applyCounts(res.counts || {});
        markRowSelected();
        renderDetail();
        loadSuggestions(id);
      } catch (err) { HT.toast(err.message, "error"); }
    }

    async function loadSuggestions(id) {
      try {
        var res = await HT.api("project/suggest", { query: { id: project.id, line_id: id, min: 0.6, limit: 5 } });
        if (e.current && e.current.id === id) {
          e.suggest = res.suggestions || [];
          renderSuggestions();
        }
      } catch (err) { /* suggestions are optional */ }
    }

    function renderSuggestions() {
      var host = container.querySelector("#ed-suggest");
      if (!host) return;
      if (!e.suggest.length) {
        host.innerHTML = '<div class="tiny faint">' + esc(L("پیشنهاد مشابهی در حافظه ترجمه نیست.", "No similar entries in translation memory.")) + "</div>";
        return;
      }
      host.innerHTML = e.suggest.map(function (s, i) {
        return '<div class="suggest-item"><div class="txt" dir="auto">' + esc(s.tr) +
          '<div class="src" dir="auto">' + esc(s.src) + '</div>' +
          '<div class="row gap-sm mt-sm"><span class="chip ' + (s.kind === "exact" ? "ok" : "") + '">' + esc(s.kind) + " · " + HT.num(Math.round((s.score || 0) * 100)) + "%</span>" +
          (s.approved ? '<span class="chip accent">' + esc(L("تأییدشده", "Approved")) + "</span>" : "") + "</div></div>" +
          '<button type="button" class="btn sm" data-use-suggest="' + i + '">' + esc(L("استفاده", "Use")) + "</button></div>";
      }).join("");
      host.querySelectorAll("[data-use-suggest]").forEach(function (b) {
        b.addEventListener("click", function () {
          var s = e.suggest[Number(b.getAttribute("data-use-suggest"))];
          var ta = container.querySelector("#ed-tr");
          if (ta && s) { ta.value = s.tr; e.dirty = true; updateDirtyBadge(); ta.focus(); }
        });
      });
    }

    function updateDirtyBadge() {
      var b = container.querySelector("#ed-dirty");
      if (b) b.innerHTML = e.dirty ? '<span class="chip warn">' + esc(L("تغییرات ذخیره‌نشده", "Unsaved changes")) + "</span>" : "";
    }

    function renderDetail() {
      var host = container.querySelector("#ed-detail");
      var r = e.current;
      if (!r) {
        host.innerHTML = '<div class="pane-head"><div class="title">' + esc(L("ویرایشگر", "Editor")) + '</div></div><div class="detail-empty"><div>' + icon("edit", 42) +
          "<h3>" + esc(L("یک خط را از فهرست انتخاب کنید", "Select a line from the list")) + "</h3><p class=\"small\">" +
          esc(L("متن مبدأ، ترجمه، ایرادهای QA و پیشنهادهای حافظه ترجمه اینجا نمایش داده می‌شوند.", "Source text, translation, QA issues and TM suggestions appear here.")) + "</p></div></div>";
        return;
      }
      var dir = HT.dirOf(r.src);
      var placeholders = r.placeholders || [];
      var issues = r.issues || [];
      var trDir = HT.dirOf(r.tr || "") === "rtl" ? "rtl" : "auto";
      host.innerHTML =
        '<div class="pane-head"><div class="title">' + icon("edit", 15) + " " + esc(L("خط", "Line")) + " #" + esc(r.id) + '</div>' +
        '<span class="spacer"></span>' + HT.statusChip(r.status) +
        '<button type="button" class="icon-btn" id="ed-prev-line" title="' + esc(L("خط قبلی", "Previous line")) + '">' + icon("chevronLeft", 15) + "</button>" +
        '<button type="button" class="icon-btn" id="ed-next-line" title="' + esc(L("خط بعدی", "Next line")) + '">' + icon("chevronRight", 15) + "</button></div>" +
        '<div class="pane-body">' +
        '<div class="row between gap-sm mb"><div class="tiny muted mono ltr">' + esc(r.file_path || "") + "</div>" +
        '<div class="tiny faint">' + esc(L("شناسه", "ID")) + ": " + esc(r.id) + " · idx " + esc(r.idx) + "</div></div>" +
        '<div class="label mb">' + esc(L("متن مبدأ", "Source")) + "</div>" +
        '<div class="src-box" dir="' + dir + '">' + esc(r.src) + "</div>" +
        (placeholders.length ? '<div class="row wrap gap-sm mt-sm"><span class="tiny muted">' + esc(L("نگهدارنده‌ها / تگ‌ها (باید حفظ شوند):", "Placeholders / tags (must be preserved):")) + "</span>" +
          placeholders.map(function (p) { return '<span class="chip mono">' + esc(p) + "</span>"; }).join("") + "</div>" : "") +
        (issues.length ? '<div class="mt"><div class="label mb">' + esc(L("ایرادهای QA", "QA issues")) + '</div><div class="issue-list">' + issues.map(function (i) {
          return '<div class="issue ' + esc(i.severity) + '"><span class="sev">' + icon("alert", 14) + '</span><div class="grow">' + esc(i.message) +
            '<div class="tiny faint mono">' + esc(i.code) + (i.fixable ? " · " + esc(L("قابل اصلاح خودکار در مرکز QA", "auto-fixable in QA center")) : "") + "</div></div></div>";
        }).join("") + "</div></div>" : "") +
        '<div class="row between mt"><div class="label">' + esc(L("ترجمه", "Translation")) + '</div><div id="ed-dirty"></div></div>' +
        '<textarea class="textarea tr-area mt-sm" id="ed-tr" dir="' + trDir + '" spellcheck="false" placeholder="' + esc(L("ترجمه را اینجا بنویسید یا با AI ترجمه کنید...", "Write the translation here or translate with AI...")) + '">' + esc(r.tr || "") + "</textarea>" +
        '<div class="field mt"><label>' + esc(L("یادداشت (اختیاری)", "Note (optional)")) + '</label><input class="input" id="ed-note" value="' + esc(r.note || "") + '"></div>' +
        '<div class="mt"><div class="label mb">' + esc(L("پیشنهادهای حافظه ترجمه", "Translation memory suggestions")) + '</div><div class="col gap-sm" id="ed-suggest"><div class="tiny faint">' + esc(L("در حال جستجو...", "Searching...")) + "</div></div></div>" +
        "</div>" +
        '<div class="pane-foot">' +
        '<button type="button" class="btn primary sm" id="ed-save">' + icon("save", 14) + esc(L("ذخیره", "Save")) + "</button>" +
        '<button type="button" class="btn sm" id="ed-approve">' + icon("check", 14) + esc(L("تأیید", "Approve")) + "</button>" +
        '<button type="button" class="btn sm" id="ed-review">' + esc(L("بازبینی", "Review")) + "</button>" +
        '<button type="button" class="btn sm" id="ed-flag">' + esc(L("علامت", "Flag")) + "</button>" +
        '<span class="grow"></span>' +
        '<button type="button" class="btn sm" id="ed-retranslate" title="' + esc(L("ترجمه مجدد این خط با ارائه‌دهنده فعال", "Retranslate this line with the active provider")) + '">' + icon("wand", 14) + esc(L("ترجمه مجدد", "Retranslate")) + "</button>" +
        '<button type="button" class="btn ghost sm" id="ed-reset-one" title="' + esc(L("بازنشانی", "Reset")) + '">' + icon("refresh", 14) + "</button>" +
        "</div>";

      var ta = host.querySelector("#ed-tr");
      var note = host.querySelector("#ed-note");
      ta.addEventListener("input", function () { e.dirty = true; updateDirtyBadge(); });
      ta.addEventListener("keydown", function (ev) {
        if ((ev.ctrlKey || ev.metaKey) && (ev.key === "Enter" || ev.key.toLowerCase() === "s")) { ev.preventDefault(); saveCurrent("edited"); }
      });
      note.addEventListener("input", function () { e.dirty = true; updateDirtyBadge(); });
      host.querySelector("#ed-save").addEventListener("click", function () { saveCurrent("edited"); });
      host.querySelector("#ed-approve").addEventListener("click", function () { saveCurrent("approved"); });
      host.querySelector("#ed-review").addEventListener("click", function () { saveCurrent("review"); });
      host.querySelector("#ed-flag").addEventListener("click", function () { saveCurrent("flagged"); });
      host.querySelector("#ed-reset-one").addEventListener("click", async function () {
        try {
          var res = await HT.api("project/lines/reset", { body: { id: project.id, ids: [r.id] } });
          HT.applyCounts(res.counts || {});
          await loadRows(true);
          await selectLine(r.id);
          HT.toast(L("خط بازنشانی شد", "Line reset"), "ok");
        } catch (err) { HT.toast(err.message, "error"); }
      });
      host.querySelector("#ed-retranslate").addEventListener("click", async function (ev) {
        var b = ev.currentTarget;
        if (e.dirty) { var okSave = await saveCurrentIfDirty(); if (!okSave) return; }
        await HT.withBusy(b, async function () {
          var res = await HT.api("project/line/retranslate", { body: { id: project.id, line_id: r.id } });
          e.current = res.row; e.dirty = false;
          await loadRows(true);
          renderDetail();
          if (res.translated) HT.toast(L("ترجمه مجدد انجام شد", "Retranslated"), "ok");
          else HT.toast(L("پاسخ جدیدی از مدل دریافت نشد؛ ترجمه قبلی حفظ شد", "The model returned no new translation; the previous one was kept"), "warn");
        });
      });
      host.querySelector("#ed-prev-line").addEventListener("click", function () { moveLine(-1); });
      host.querySelector("#ed-next-line").addEventListener("click", function () { moveLine(1); });
      updateDirtyBadge();
      renderSuggestions();
      if (e.suggest.length !== undefined && e.current && e.current.id === r.id && !e.suggest.length) loadSuggestions(r.id);
    }

    async function moveLine(delta) {
      var r = e.current; if (!r) return;
      var idx = e.rows.findIndex(function (x) { return x.id === r.id; });
      if (idx < 0) return;
      var target = e.rows[idx + delta];
      if (target) { await selectLine(target.id); return; }
      // try next page
      if (delta > 0 && e.offset + e.limit < e.total) {
        if (await saveCurrentIfDirty()) {
          e.offset += e.limit; await loadRows(false);
          if (e.rows.length) await selectLine(e.rows[0].id);
        }
      } else if (delta < 0 && e.offset > 0) {
        if (await saveCurrentIfDirty()) {
          e.offset = Math.max(0, e.offset - e.limit); await loadRows(false);
          if (e.rows.length) await selectLine(e.rows[e.rows.length - 1].id);
        }
      }
    }

    async function saveCurrent(status) {
      var r = e.current; if (!r) return true;
      var ta = container.querySelector("#ed-tr");
      var note = container.querySelector("#ed-note");
      if (!ta) return true;
      var tr = ta.value;
      var nt = note ? note.value : "";
      try {
        var res = await HT.api("project/line/save", { body: { id: project.id, line_id: r.id, tr: tr, status: status, note: nt } });
        e.current = res.row; e.dirty = false;
        HT.applyCounts(res.counts || {});
        await loadRows(true);
        renderDetail();
        return true;
      } catch (err) { HT.toast(err.message, "error"); return false; }
    }
    async function saveCurrentIfDirty() {
      if (!e.dirty || !e.current) return true;
      var ta = container.querySelector("#ed-tr");
      if (ta && ta.value !== (e.current.tr || "")) return await saveCurrent("edited");
      e.dirty = false;
      return true;
    }

    renderFiles();
    await loadRows(false);
    renderDetail();
    if (S.pendingLineId) {
      var wanted = Number(S.pendingLineId); S.pendingLineId = null;
      if (wanted && !e.rows.some(function (r) { return r.id === wanted; })) {
        e.filter = "all"; e.fileId = null; e.q = ""; e.offset = 0;
        search.value = ""; renderFiles(); await loadRows(false);
      }
      if (wanted) await selectLine(wanted);
    }
  };

  // ================================================================== TM tab
  HT.tabs.tm = async function (container, project) {
    var st = { q: "", all: false, items: [], stats: { total: 0, approved: 0, languages: {} } };
    container.innerHTML =
      '<div class="metrics mb" id="tm-stats"></div>' +
      '<div class="card mb"><div class="toolbar">' +
      '<input class="input grow" id="tm-q" placeholder="' + esc(L("جستجو در مبدأ و ترجمه...", "Search source and translation...")) + '" style="max-width:360px">' +
      '<label class="check"><input type="checkbox" id="tm-all"> ' + esc(L("همه زبان‌های هدف", "All target languages")) + "</label>" +
      '<button type="button" class="btn sm" id="tm-refresh">' + icon("refresh", 14) + esc(L("به‌روزرسانی", "Refresh")) + "</button>" +
      '<span class="grow"></span>' +
      '<button type="button" class="btn sm" id="tm-record">' + icon("book", 14) + esc(L("ثبت ترجمه‌های پروژه", "Import project translations")) + "</button>" +
      '<button type="button" class="btn sm" id="tm-add">' + icon("plus", 14) + esc(L("افزودن دستی", "Add entry")) + "</button>" +
      '<button type="button" class="btn sm" id="tm-import">' + icon("upload", 14) + esc(L("ورود CSV", "Import CSV")) + "</button>" +
      '<button type="button" class="btn sm" id="tm-export">' + icon("download", 14) + esc(L("خروجی CSV", "Export CSV")) + "</button>" +
      "</div></div>" +
      '<div id="tm-table"><div class="loading"><span class="spinner"></span></div></div>';

    function renderStats() {
      container.querySelector("#tm-stats").innerHTML =
        '<div class="metric"><div class="k">' + esc(L("کل ورودی‌ها", "Total entries")) + '</div><div class="v">' + HT.num(st.stats.total) + "</div></div>" +
        '<div class="metric"><div class="k">' + esc(L("تأییدشده", "Approved")) + '</div><div class="v">' + HT.num(st.stats.approved) + "</div></div>" +
        '<div class="metric"><div class="k">' + esc(L("زبان‌های هدف", "Target languages")) + '</div><div class="v">' + HT.num(Object.keys(st.stats.languages || {}).length) + '</div><div class="s">' +
        esc(Object.keys(st.stats.languages || {}).map(function (k) { return HT.langLabel(k) + ": " + st.stats.languages[k].entries; }).join(" · ") || L("خالی", "Empty")) + "</div></div>";
    }

    async function load() {
      var res = await HT.api("project/tm", { query: { id: project.id, q: st.q, all_langs: st.all ? 1 : "", limit: 300 } });
      st.items = res.items || []; st.stats = res.stats || { total: 0, approved: 0, languages: {} };
      renderStats();
      renderTable();
    }
    function renderTable() {
      var host = container.querySelector("#tm-table");
      if (!st.items.length) {
        host.innerHTML = '<div class="card empty">' + icon("book", 38) + "<h3>" + esc(L("حافظه ترجمه خالی است", "Translation memory is empty")) + "</h3><p>" +
          esc(L("با ترجمه پروژه و زدن «ثبت ترجمه‌های پروژه» یا افزودن دستی، ورودی اضافه کنید.", "Run a translation and click \"Import project translations\", or add entries manually.")) + "</p></div>";
        return;
      }
      host.innerHTML = '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("متن مبدأ", "Source")) + "</th><th>" + esc(L("ترجمه", "Translation")) +
        "</th><th>" + esc(L("زبان", "Lang")) + "</th><th>" + esc(L("وضعیت", "Status")) + "</th><th>" + esc(L("منبع", "Origin")) + "</th><th></th></tr></thead><tbody>" +
        st.items.map(function (it) {
          var meta = [it.provider, it.model, it.origin].filter(Boolean).join(" · ");
          return "<tr><td dir=\"auto\">" + esc(it.src) + '<div class="tiny faint">' + esc(HT.fmtDate(it.updated_at)) + "</div></td>" +
            '<td dir="auto">' + esc(it.tr) + "</td><td><span class=\"chip\">" + esc(it.tgt) + "</span></td>" +
            '<td>' + (it.approved ? '<span class="chip ok">' + esc(L("تأییدشده", "Approved")) + "</span>" : '<span class="chip">' + esc(L("پیش‌نویس", "Draft")) + "</span>") + "</td>" +
            '<td class="tiny muted">' + esc(meta || "-") + "</td>" +
            '<td class="actions"><button type="button" class="btn sm" data-tm-approve="' + esc(it.id) + '" data-to="' + (it.approved ? "0" : "1") + '">' +
            (it.approved ? esc(L("لغو تأیید", "Unapprove")) : esc(L("تأیید", "Approve"))) + "</button> " +
            '<button type="button" class="btn sm danger" data-tm-del="' + esc(it.id) + '">' + icon("trash", 13) + "</button></td></tr>";
        }).join("") + "</tbody></table></div>" +
        '<div class="tiny muted mt-sm">' + esc(L("نمایش", "Showing")) + " " + HT.num(st.items.length) + " / " + HT.num(st.stats.total) + "</div>";
      host.querySelectorAll("[data-tm-approve]").forEach(function (b) {
        b.addEventListener("click", async function () {
          try {
            await HT.api("project/tm/approve", { body: { id: project.id, tm_id: Number(b.getAttribute("data-tm-approve")), approved: b.getAttribute("data-to") === "1" } });
            await load();
          } catch (err) { HT.toast(err.message, "error"); }
        });
      });
      host.querySelectorAll("[data-tm-del]").forEach(function (b) {
        b.addEventListener("click", async function () {
          var ok = await HT.confirm(L("حذف از حافظه ترجمه", "Delete from translation memory"), L("این ورودی از حافظه ترجمه پروژه حذف می‌شود. ادامه؟", "This entry will be removed from the project TM. Continue?"), { danger: true, okLabel: L("حذف", "Delete") });
          if (!ok) return;
          try {
            await HT.api("project/tm/delete", { body: { id: project.id, tm_id: Number(b.getAttribute("data-tm-del")) } });
            await load();
          } catch (err) { HT.toast(err.message, "error"); }
        });
      });
    }

    var qEl = container.querySelector("#tm-q");
    qEl.addEventListener("input", HT.debounce(function () { st.q = qEl.value.trim(); load().catch(function (e) { HT.toast(e.message, "error"); }); }, 280));
    container.querySelector("#tm-all").addEventListener("change", function (ev) { st.all = ev.target.checked; load().catch(function (e) { HT.toast(e.message, "error"); }); });
    container.querySelector("#tm-refresh").addEventListener("click", function () { load().catch(function (e) { HT.toast(e.message, "error"); }); });
    container.querySelector("#tm-record").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var approvedOnly = false;
      var choice = await new Promise(function (resolve) {
        var m = HT.openModal({
          title: L("ثبت ترجمه‌های پروژه در حافظه ترجمه", "Import project translations into TM"),
          narrow: true,
          body: '<p class="muted small" style="line-height:1.8">' + esc(L("خطوط ترجمه‌شده (done / edited / review / approved) در حافظه ترجمه پروژه ثبت می‌شوند. موارد تکراری اضافه نمی‌شوند.", "Translated lines (done / edited / review / approved) are added to the project TM. Duplicates are skipped.")) + "</p>" +
            '<label class="check mt"><input type="checkbox" id="tmr-approved"> ' + esc(L("فقط خطوط تأییدشده", "Only approved lines")) + "</label>",
          foot: '<button type="button" class="btn ghost" data-no>' + esc(L("انصراف", "Cancel")) + '</button><button type="button" class="btn primary" data-yes>' + esc(L("ثبت", "Record")) + "</button>",
          onClose: function () { resolve(null); }
        });
        m.root.querySelector("[data-no]").addEventListener("click", function () { resolve(null); m.close(); });
        m.root.querySelector("[data-yes]").addEventListener("click", function () { resolve({ approved: m.root.querySelector("#tmr-approved").checked }); m.close(); });
      });
      if (!choice) return;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/tm/record", { body: { id: project.id, approved_only: choice.approved } });
        HT.toast(L("ثبت شد: ", "Recorded: ") + HT.num(res.added) + L(" ورودی جدید", " new entry(ies)"), "ok");
        await load();
      });
    });
    container.querySelector("#tm-add").addEventListener("click", function () {
      var m = HT.openModal({
        title: L("افزودن ورودی به حافظه ترجمه", "Add TM entry"),
        body: '<div class="field"><label>' + esc(L("متن مبدأ *", "Source text *")) + '</label><textarea class="textarea" id="tma-src" rows="2" dir="auto"></textarea></div>' +
          '<div class="field mt"><label>' + esc(L("ترجمه *", "Translation *")) + '</label><textarea class="textarea" id="tma-tr" rows="2" dir="auto"></textarea></div>' +
          '<label class="check mt"><input type="checkbox" id="tma-approved" checked> ' + esc(L("به‌عنوان تأییدشده ثبت شود", "Mark as approved")) + "</label>",
        foot: '<button type="button" class="btn ghost" data-no>' + esc(L("انصراف", "Cancel")) + '</button><button type="button" class="btn primary" id="tma-go">' + icon("save", 14) + esc(L("افزودن", "Add")) + "</button>"
      });
      m.root.querySelector("[data-no]").addEventListener("click", m.close);
      m.root.querySelector("#tma-go").addEventListener("click", async function (ev) {
        var btn = ev.currentTarget;
        await HT.withBusy(btn, async function () {
          await HT.api("project/tm/add", { body: { id: project.id, src: m.root.querySelector("#tma-src").value, tr: m.root.querySelector("#tma-tr").value, approved: m.root.querySelector("#tma-approved").checked } });
          m.close(); HT.toast(L("اضافه شد", "Added"), "ok"); await load();
        });
      });
    });
    container.querySelector("#tm-import").addEventListener("click", function () {
      var m = HT.openModal({
        title: L("ورود حافظه ترجمه از CSV", "Import TM from CSV"),
        body: '<div class="field"><label>' + esc(L("فایل CSV", "CSV file")) + '</label><input type="file" id="tmi-file" accept=".csv,.tsv,.txt" class="input"></div>' +
          '<div class="field mt"><label>' + esc(L("یا متن CSV را بچسبانید", "Or paste CSV text")) + '</label><textarea class="textarea" id="tmi-text" rows="5" dir="ltr" placeholder="src,tr&#10;Hello,سلام"></textarea></div>' +
          '<label class="check mt"><input type="checkbox" id="tmi-approve"> ' + esc(L("ورودی‌های واردشده تأییدشده باشند", "Mark imported entries as approved")) + "</label>" +
          '<div class="note mt-sm">' + esc(L("ستون‌های پشتیبانی‌شده: src/tr یا source/target و به‌صورت اختیاری approved. فایل‌های خروجی خود HomiTranslate نیز پذیرفته می‌شوند.", "Supported columns: src/tr or source/target and optionally approved. HomiTranslate export files are also accepted.")) + "</div>",
        foot: '<button type="button" class="btn ghost" data-no>' + esc(L("انصراف", "Cancel")) + '</button><button type="button" class="btn primary" id="tmi-go">' + icon("upload", 14) + esc(L("ورود", "Import")) + "</button>"
      });
      m.root.querySelector("[data-no]").addEventListener("click", m.close);
      m.root.querySelector("#tmi-go").addEventListener("click", async function (ev) {
        var btn = ev.currentTarget;
        var file = (m.root.querySelector("#tmi-file").files || [])[0];
        var text = m.root.querySelector("#tmi-text").value;
        if (!file && !text.trim()) { HT.toast(L("فایل یا متن CSV را مشخص کنید", "Choose a file or paste CSV text"), "warn"); return; }
        await HT.withBusy(btn, async function () {
          var body = { id: project.id, approve: m.root.querySelector("#tmi-approve").checked };
          if (file) { body.content_b64 = await HT.readFileB64(file); body.name = file.name; } else body.csv_text = text;
          var res = await HT.api("project/tm/import", { body: body });
          m.close();
          HT.toast(L("ورود انجام شد: +", "Imported: +") + HT.num((res.imported || {}).added || 0) + " · " + L("تکراری: ", "duplicate: ") + HT.num((res.imported || {}).skipped || 0), "ok");
          await load();
        });
      });
    });
    container.querySelector("#tm-export").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/tm/export", { body: { id: project.id } });
        HT.toast(L("ذخیره شد: ", "Saved: ") + res.path, "ok", 8000);
      });
    });
    await load();
  };

  // ================================================================== glossary tab
  var KIND_LABELS = {
    preferred: [L("ترجیحی", "Preferred")], forbidden: [L("ممنوع", "Forbidden")], character: [L("شخصیت", "Character")],
    location: [L("مکان", "Location")], item: [L("آیتم", "Item")], skill: [L("مهارت", "Skill")], ui: [L("رابط کاربری", "UI")]
  };
  function kindLabel(k) { return (KIND_LABELS[k] && KIND_LABELS[k][0]) || k; }

  HT.tabs.glossary = async function (container, project) {
    var st = { items: [], kinds: [], editing: null };
    container.innerHTML =
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("glossary", 18) + '<span id="gl-title">' + esc(L("افزودن واژه", "Add term")) + '</span><span class="spacer"></span>' +
      '<button type="button" class="btn ghost sm hidden" id="gl-cancel">' + esc(L("انصراف", "Cancel")) + "</button></div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("واژه مبدأ *", "Source term *")) + '</label><input class="input" id="gl-term" dir="auto"></div>' +
      '<div class="field"><label>' + esc(L("معادل هدف", "Target translation")) + '</label><input class="input" id="gl-tr" dir="auto" placeholder="' + esc(L("خالی بگذارید تا بعداً پر شود", "Leave empty to fill later")) + '"></div>' +
      '<div class="field"><label>' + esc(L("نوع", "Kind")) + '</label><select class="select" id="gl-kind"></select></div>' +
      '<div class="field"><label>' + esc(L("یادداشت", "Note")) + '</label><input class="input" id="gl-note"></div>' +
      "</div>" +
      '<div class="row wrap mt-sm"><label class="check"><input type="checkbox" id="gl-cs" checked> ' + esc(L("حساس به بزرگی/کوچکی حروف", "Case sensitive")) + "</label></div>" +
      '<div class="row wrap mt"><button type="button" class="btn primary" id="gl-save">' + icon("save", 15) + esc(L("ذخیره واژه", "Save term")) + "</button></div></div>" +

      '<div class="card"><div class="card-title">' + icon("wand", 18) + esc(L("ابزارهای واژه‌نامه", "Glossary tools")) + "</div>" +
      '<div class="col gap-sm">' +
      '<button type="button" class="btn" id="gl-extract">' + icon("search", 15) + esc(L("استخراج واژه‌های نامزد از متن پروژه", "Extract candidate terms from project text")) + "</button>" +
      '<button type="button" class="btn" id="gl-translate">' + icon("wand", 15) + esc(L("ترجمه خودکار واژه‌های بدون معادل با AI", "Auto-translate empty terms with AI")) + "</button>" +
      '<button type="button" class="btn" id="gl-export">' + icon("download", 15) + esc(L("خروجی CSV", "Export CSV")) + "</button>" +
      '<button type="button" class="btn" id="gl-import">' + icon("upload", 15) + esc(L("ورود CSV", "Import CSV")) + "</button>" +
      "</div>" +
      '<div class="note mt-sm">' + esc(L("واژه‌های «ترجیحی» با معادل در پرامپت مدل استفاده می‌شوند و «ممنوع»ها در QA بررسی می‌شوند. واژه‌های ترجمه‌شده با AI فقط برای مرور ثبت می‌شوند؛ می‌توانید آن‌ها را ویرایش کنید.", "Preferred terms with a translation are sent to the model prompt, and forbidden terms are checked by QA. AI-translated terms are stored for review; edit them freely.")) + "</div></div>" +
      "</div>" +

      '<div class="card"><div class="card-title">' + icon("glossary", 18) + esc(L("واژه‌نامه پروژه", "Project glossary")) + '<span class="spacer"></span><span class="chip" id="gl-count">0</span></div>' +
      '<div class="toolbar mb"><input class="input grow" id="gl-search" placeholder="' + esc(L("جستجو در واژه‌نامه...", "Search glossary...")) + '" style="max-width:320px">' +
      '<span class="tiny muted">' + esc(L("برای ویرایش روی هر واژه کلیک کنید.", "Click a term to edit it.")) + "</span></div>" +
      '<div id="gl-table"><div class="loading"><span class="spinner"></span></div></div></div></div>';

    var kindSel = container.querySelector("#gl-kind");
    var termEl = container.querySelector("#gl-term"), trEl = container.querySelector("#gl-tr"), noteEl = container.querySelector("#gl-note"), csEl = container.querySelector("#gl-cs");
    var searchEl = container.querySelector("#gl-search");

    function fillKinds() {
      kindSel.innerHTML = (st.kinds.length ? st.kinds : Object.keys(KIND_LABELS)).map(function (k) {
        return '<option value="' + esc(k) + '">' + esc(kindLabel(k)) + "</option>";
      }).join("");
    }
    function resetForm() {
      st.editing = null; termEl.value = ""; trEl.value = ""; noteEl.value = ""; csEl.checked = true; noteEl.value = "";
      container.querySelector("#gl-title").textContent = L("افزودن واژه", "Add term");
      container.querySelector("#gl-cancel").classList.add("hidden");
      termEl.focus();
    }
    function startEdit(item) {
      st.editing = item.id; termEl.value = item.term; trEl.value = item.tr || ""; noteEl.value = item.note || ""; csEl.checked = !!item.case_sensitive;
      kindSel.value = item.kind;
      container.querySelector("#gl-title").textContent = L("ویرایش واژه", "Edit term");
      container.querySelector("#gl-cancel").classList.remove("hidden");
      termEl.focus();
    }
    function renderTable() {
      var q = searchEl.value.trim().toLowerCase();
      var items = st.items.filter(function (g) { return !q || (g.term + " " + (g.tr || "") + " " + (g.note || "")).toLowerCase().indexOf(q) >= 0; });
      container.querySelector("#gl-count").textContent = HT.num(st.items.length);
      var host = container.querySelector("#gl-table");
      if (!items.length) {
        host.innerHTML = '<div class="empty">' + icon("glossary", 36) + "<h3>" + esc(L("واژه‌ای یافت نشد", "No terms found")) + "</h3><p>" +
          esc(L("یک واژه اضافه کنید یا از متن پروژه نامزدها را استخراج کنید.", "Add a term or extract candidates from the project text.")) + "</p></div>";
        return;
      }
      host.innerHTML = '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("واژه", "Term")) + "</th><th>" + esc(L("معادل", "Translation")) +
        "</th><th>" + esc(L("نوع", "Kind")) + "</th><th>" + esc(L("یادداشت", "Note")) + "</th><th>" + esc(L("تکرار", "Count")) + "</th><th></th></tr></thead><tbody>" +
        items.map(function (g) {
          return '<tr data-edit="' + esc(g.id) + '" style="cursor:pointer"><td dir="auto"' + (g.case_sensitive ? ' title="' + esc(L("حساس به حروف", "Case sensitive")) + '"' : ' title="' + esc(L("غیرحساس به حروف", "Case insensitive")) + '"') + '><b>' + esc(g.term) + "</b>" + (g.user ? "" : ' <span class="chip">' + esc(L("پیشنهاد", "suggested")) + "</span>") + "</td>" +
            '<td dir="auto">' + (g.tr ? esc(g.tr) : '<span class="tiny faint">' + esc(L("بدون معادل", "no translation")) + "</span>") + "</td>" +
            '<td><span class="chip ' + (g.kind === "forbidden" ? "bad" : g.kind === "preferred" ? "accent" : "") + '">' + esc(kindLabel(g.kind)) + "</span></td>" +
            '<td class="tiny muted">' + esc(g.note || "-") + "</td>" +
            '<td class="num">' + HT.num(g.count || 0) + "</td>" +
            '<td class="actions"><button type="button" class="btn sm danger" data-gl-del="' + esc(g.id) + '" title="' + esc(L("حذف", "Delete")) + '">' + icon("trash", 13) + "</button></td></tr>";
        }).join("") + "</tbody></table></div>";
      host.querySelectorAll("tr[data-edit]").forEach(function (tr) {
        tr.addEventListener("click", function (ev) {
          if (ev.target && ev.target.closest && ev.target.closest("[data-gl-del]")) return;
          var id = Number(tr.getAttribute("data-edit"));
          var item = st.items.filter(function (g) { return g.id === id; })[0];
          if (item) { startEdit(item); window.scrollTo({ top: 0, behavior: "smooth" }); }
        });
      });
      host.querySelectorAll("[data-gl-del]").forEach(function (b) {
        b.addEventListener("click", async function (ev) {
          ev.stopPropagation();
          var gid = Number(b.getAttribute("data-gl-del"));
          try {
            var res = await HT.api("project/glossary/delete", { body: { id: project.id, gid: gid } });
            st.items = res.items || [];
            if (st.editing === gid) resetForm();
            renderTable();
          } catch (err) { HT.toast(err.message, "error"); }
        });
      });
    }
    async function load() {
      var res = await HT.api("project/glossary", { query: { id: project.id } });
      st.items = res.items || []; st.kinds = res.kinds || [];
      fillKinds();
      renderTable();
    }

    container.querySelector("#gl-cancel").addEventListener("click", resetForm);
    searchEl.addEventListener("input", renderTable);
    container.querySelector("#gl-save").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      var term = termEl.value.trim();
      if (!term) { HT.toast(L("واژه مبدأ را وارد کنید", "Enter the source term"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/glossary/save", { body: {
          id: project.id, term: term, tr: trEl.value.trim(), kind: kindSel.value, case_sensitive: csEl.checked, note: noteEl.value.trim()
        } });
        st.items = res.items || [];
        resetForm(); renderTable();
        HT.toast(L("واژه ذخیره شد", "Term saved"), "ok");
      });
    });
    container.querySelector("#gl-extract").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/glossary/extract", { body: { id: project.id, max_terms: 300 } });
        st.items = res.items || [];
        renderTable();
        HT.toast(L("استخراج شد: ", "Extracted: ") + HT.num(res.added) + L(" واژه نامزد", " candidate term(s)"), "ok");
      });
    });
    container.querySelector("#gl-translate").addEventListener("click", function () {
      var empty = st.items.filter(function (g) { return g.kind === "preferred" && !(g.tr || "").trim(); }).length;
      if (!empty) { HT.toast(L("واژه ترجیحی بدون معادل وجود ندارد", "No preferred terms without a translation"), "info"); return; }
      var m = HT.openModal({
        title: L("ترجمه خودکار واژه‌نامه", "Auto-translate glossary"),
        narrow: true,
        body: '<p class="muted small" style="line-height:1.8">' + esc(L("واژه‌های ترجیحی بدون معادل با ارائه‌دهنده فعال ترجمه می‌شوند: ", "Preferred terms without a translation are translated with the active provider: ")) + "<b>" + HT.num(empty) + "</b></p>" +
          '<div class="note info mt-sm">' + esc(L("ارائه‌دهنده فعال: ", "Active provider: ")) + esc(HT.providerLabel(S.cfg.backend)) + (S.cfg.backend === "manual" ? " — " + esc(L("ارائه‌دهنده دستی مدلی صدا نمی‌زند.", "manual mode does not call a model.")) : "") + "</div>",
        foot: '<button type="button" class="btn ghost" data-no>' + esc(L("انصراف", "Cancel")) + '</button><button type="button" class="btn primary" id="glt-go"' + (S.cfg.backend === "manual" ? " disabled" : "") + ">" + icon("play", 14) + esc(L("شروع", "Start")) + "</button>"
      });
      m.root.querySelector("[data-no]").addEventListener("click", m.close);
      m.root.querySelector("#glt-go").addEventListener("click", async function () {
        try {
          var res = await HT.api("project/glossary/translate", { body: { id: project.id } });
          m.close(); HT.watchJob(res.job);
        } catch (err) { HT.toast(err.message, "error"); }
      });
    });
    container.querySelector("#gl-export").addEventListener("click", async function (ev) {
      var b = ev.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/glossary/export", { body: { id: project.id } });
        HT.toast(L("ذخیره شد: ", "Saved: ") + res.path, "ok", 8000);
      });
    });
    container.querySelector("#gl-import").addEventListener("click", function () {
      var m = HT.openModal({
        title: L("ورود واژه‌نامه از CSV", "Import glossary CSV"),
        body: '<div class="field"><label>' + esc(L("فایل CSV", "CSV file")) + '</label><input type="file" id="gli-file" accept=".csv,.tsv,.txt" class="input"></div>' +
          '<div class="field mt"><label>' + esc(L("یا متن CSV را بچسبانید", "Or paste CSV text")) + '</label><textarea class="textarea" id="gli-text" rows="5" dir="ltr" placeholder="term,tr,kind,case_sensitive,note&#10;Eldoria,الدریا,location,1,"></textarea></div>' +
          '<div class="note mt-sm">' + esc(L("ستون‌ها: term, tr (یا translation)، kind، case_sensitive، note. قالب دو ستونی term,tr هم پذیرفته می‌شود.", "Columns: term, tr (or translation), kind, case_sensitive, note. A simple term,tr format is also accepted.")) + "</div>",
        foot: '<button type="button" class="btn ghost" data-no>' + esc(L("انصراف", "Cancel")) + '</button><button type="button" class="btn primary" id="gli-go">' + icon("upload", 14) + esc(L("ورود", "Import")) + "</button>"
      });
      m.root.querySelector("[data-no]").addEventListener("click", m.close);
      m.root.querySelector("#gli-go").addEventListener("click", async function (ev) {
        var btn = ev.currentTarget;
        var file = (m.root.querySelector("#gli-file").files || [])[0];
        var text = m.root.querySelector("#gli-text").value;
        if (!file && !text.trim()) { HT.toast(L("فایل یا متن CSV را مشخص کنید", "Choose a file or paste CSV text"), "warn"); return; }
        await HT.withBusy(btn, async function () {
          var body = { id: project.id };
          if (file) { body.content_b64 = await HT.readFileB64(file); body.name = file.name; } else body.csv_text = text;
          var res = await HT.api("project/glossary/import", { body: body });
          st.items = res.items || [];
          m.close(); renderTable();
          HT.toast(L("ورود انجام شد: +", "Imported: +") + HT.num((res.imported || {}).added || 0) + " · " + L("به‌روزرسانی: ", "updated: ") + HT.num((res.imported || {}).updated || 0), "ok");
        });
      });
    });

    await load();
  };
})();
