/* HomiTranslate Studio - dashboard, projects, project shell, info tab, import/create modals */
(function () {
  "use strict";
  var HT = window.HT, S = HT.state, esc = HT.esc, icon = HT.icon, L = HT.L;

  function platformLabel(p) {
    return { windows: L("ویندوز", "Windows"), android: L("اندروید", "Android"), other: L("سایر", "Other") }[p] || p || "-";
  }
  function engineLabel(e) {
    var map = { unknown: L("نامشخص", "Unknown"), renpy: "Ren'Py", unity: "Unity", unreal: "Unreal", godot: "Godot",
      rpgmaker: L("RPG Maker", "RPG Maker"), android: L("اندروید (XML)", "Android (XML)"), gettext: "Gettext", other: L("سایر", "Other") };
    return map[e] || e || "-";
  }
  HT.platformLabel = platformLabel;
  HT.engineLabel = engineLabel;

  function projectCard(p) {
    var c = p.counts || {};
    var done = (c.done || 0) + (c.edited || 0) + (c.review || 0) + (c.approved || 0);
    var pct = p.progress != null ? p.progress : HT.pct(done, Math.max(1, (c.total || 0) - (c.skip || 0)));
    return '<div class="proj-card' + (p.archived ? " archived" : "") + '">' +
      '<div class="row between"><div class="name">' + esc(p.name || p.id) + "</div>" +
      (p.archived ? '<span class="chip warn">' + esc(L("بایگانی", "Archived")) + "</span>" : "") + "</div>" +
      (p.game_name && p.game_name !== p.name ? '<div class="tiny muted">' + esc(p.game_name) + "</div>" : "") +
      '<div class="meta">' +
      '<span class="chip">' + esc(platformLabel(p.platform)) + "</span>" +
      '<span class="chip accent">' + esc(engineLabel(p.engine)) + "</span>" +
      '<span class="chip">' + esc(HT.langLabel(p.source_lang)) + " ← " + esc(HT.langLabel(p.target_lang)) + "</span>" +
      '<span class="chip teal">' + esc(HT.profileLabel(p.profile)) + "</span>" +
      (p.qa_latest && p.qa_latest.total ? '<span class="chip warn">QA: ' + HT.num(p.qa_latest.total) + "</span>" : "") +
      "</div>" +
      '<div class="progress-row"><div class="progress">' + '<span style="width:' + Math.max(0, Math.min(100, pct)) + '%"></span></div>' +
      '<span class="pct">' + HT.num(pct) + "%</span></div>" +
      '<div class="stat-line"><span>' + esc(L("خطوط", "Lines")) + ": <b>" + HT.num(c.total || 0) + "</b></span>" +
      "<span>" + esc(L("ترجمه‌شده", "Translated")) + ": <b>" + HT.num(done) + "</b></span>" +
      "<span>" + esc(L("در انتظار", "Pending")) + ": <b>" + HT.num(c.pending || 0) + "</b></span>" +
      "<span>" + esc(L("فایل‌ها", "Files")) + ": <b>" + HT.num(p.file_count || 0) + "</b></span></div>" +
      '<div class="tiny faint">' + esc(L("به‌روزرسانی", "Updated")) + ": " + esc(HT.fmtDate(p.updated_at)) + "</div>" +
      '<div class="foot">' +
      '<button type="button" class="btn primary sm" data-act="open" data-id="' + esc(p.id) + '">' + icon("edit", 14) + esc(L("باز کردن", "Open")) + "</button>" +
      '<button type="button" class="btn sm" data-act="duplicate" data-id="' + esc(p.id) + '" title="' + esc(L("کپی پروژه", "Duplicate")) + '">' + icon("duplicate", 14) + "</button>" +
      '<button type="button" class="btn sm" data-act="backup" data-id="' + esc(p.id) + '" title="' + esc(L("پشتیبان‌گیری", "Backup")) + '">' + icon("backup", 14) + "</button>" +
      '<button type="button" class="btn sm" data-act="archive" data-id="' + esc(p.id) + '" data-arch="' + (p.archived ? "0" : "1") + '" title="' + esc(p.archived ? L("خروج از بایگانی", "Unarchive") : L("بایگانی", "Archive")) + '">' + icon("archive", 14) + "</button>" +
      '<button type="button" class="btn sm danger" data-act="delete" data-id="' + esc(p.id) + '" title="' + esc(L("حذف", "Delete")) + '">' + icon("trash", 14) + "</button>" +
      "</div></div>";
  }
  HT.projectCard = projectCard;

  // ================================================================== dashboard
  HT.pages.dashboard = async function (view) {
    await HT.refreshBoot();
    var projects = S.projects || [];
    var active = projects.filter(function (p) { return !p.archived; });
    var totalLines = 0, translated = 0, sumPct = 0;
    active.forEach(function (p) {
      var c = p.counts || {};
      totalLines += c.total || 0;
      translated += (c.done || 0) + (c.edited || 0) + (c.review || 0) + (c.approved || 0);
      sumPct += p.progress || 0;
    });
    var avg = active.length ? Math.round(sumPct / active.length * 10) / 10 : 0;
    var toolKeys = Object.keys(S.tools || {});
    var toolsOk = toolKeys.filter(function (k) { return S.tools[k].installed; }).length;
    var recent = active.slice(0, 6);
    var jobs = (S.jobs || []).slice(0, 6);

    view.innerHTML =
      '<div class="card hero mb">' +
      '<div class="eyebrow">HomiTranslate Studio</div>' +
      "<h1>" + esc(L("استودیوی ترجمه بازی، آفلاین و خصوصی", "Game localization studio, offline and private")) + "</h1>" +
      "<p>" + esc(L("متن بازی‌های ویندوز و APK اندروید را وارد کنید، با مدل محلی یا بسته‌های دستی ترجمه کنید، واژه‌نامه و حافظه ترجمه بسازید، کیفیت و RTL فارسی را بررسی کنید و خروجی یا پچ امن بگیرید. هیچ فایلی از بازی شما بدون اجازه تغییر نمی‌کند.",
        "Import Windows game text or Android APKs, translate with a local model or manual packets, build a glossary and translation memory, run QA and Persian RTL checks, and export files or safe patches. Your game files are never modified without your explicit action.")) + "</p>" +
      '<div class="hero-actions">' +
      '<button type="button" class="btn primary" id="dash-new">' + icon("plus", 16) + esc(L("پروژه جدید", "New project")) + "</button>" +
      '<button type="button" class="btn" id="dash-folder">' + icon("folder", 16) + esc(L("ورود از پوشه بازی", "Import game folder")) + "</button>" +
      '<button type="button" class="btn" id="dash-apk">' + icon("upload", 16) + esc(L("ورود APK اندروید", "Import Android APK")) + "</button>" +
      '<button type="button" class="btn ghost" id="dash-projects">' + icon("arrowLeft", 16) + esc(L("همه پروژه‌ها", "All projects")) + "</button>" +
      "</div></div>" +

      '<div class="metrics mb">' +
      '<div class="metric"><div class="k">' + esc(L("پروژه‌های فعال", "Active projects")) + '</div><div class="v">' + HT.num(active.length) + '</div><div class="s">' + esc(L("بایگانی‌شده", "Archived")) + ": " + HT.num(projects.length - active.length) + "</div></div>" +
      '<div class="metric"><div class="k">' + esc(L("کل خطوط", "Total lines")) + '</div><div class="v">' + HT.num(totalLines) + '</div><div class="s">' + esc(L("در همه پروژه‌ها", "Across all projects")) + "</div></div>" +
      '<div class="metric"><div class="k">' + esc(L("خطوط ترجمه‌شده", "Translated lines")) + '</div><div class="v">' + HT.num(translated) + '</div><div class="s">' + esc(L("شامل ویرایش‌شده و تأییدشده", "Including edited and approved")) + "</div></div>" +
      '<div class="metric"><div class="k">' + esc(L("میانگین پیشرفت", "Average progress")) + '</div><div class="v">' + HT.num(avg) + '%</div><div class="s">' + esc(L("ابزارهای یافت‌شده", "Tools found")) + ": " + HT.num(toolsOk) + "/" + HT.num(toolKeys.length) + "</div></div>" +
      "</div>" +

      '<div class="grid side">' +
      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("folder", 18) + esc(L("پروژه‌های اخیر", "Recent projects")) + '<span class="spacer"></span>' +
      '<button type="button" class="btn ghost sm" id="dash-all">' + esc(L("مشاهده همه", "View all")) + "</button></div>" +
      (recent.length ? '<div class="proj-grid">' + recent.map(projectCard).join("") + "</div>"
        : '<div class="empty">' + icon("folder", 40) + "<h3>" + esc(L("هنوز پروژه‌ای ندارید", "No projects yet")) + "</h3><p>" +
          esc(L("با ساخت پروژه جدید یا ورود از پوشه بازی شروع کنید.", "Start by creating a project or importing a game folder.")) + "</p></div>") +
      "</div>" +
      '<div class="card"><div class="card-title">' + icon("play", 18) + esc(L("کارهای اخیر", "Recent jobs")) + "</div>" +
      (jobs.length ? '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("کار", "Job")) + "</th><th>" + esc(L("وضعیت", "State")) + "</th><th>" + esc(L("پیشرفت", "Progress")) + "</th></tr></thead><tbody>" +
        jobs.map(function (j) {
          var cls = { done: "ok", error: "bad", stopped: "warn", running: "info", paused: "warn", queued: "" }[j.state] || "";
          return "<tr><td>" + esc(j.title || j.kind) + '<div class="tiny faint">' + esc(HT.fmtDate(j.created)) + "</div></td>" +
            '<td><span class="chip ' + cls + '">' + esc(HT.jobStateLabel(j.state)) + "</span></td>" +
            '<td class="num">' + HT.num(j.done) + (j.total ? "/" + HT.num(j.total) : "") + "</td></tr>";
        }).join("") + "</tbody></table></div>"
        : '<div class="empty"><p>' + esc(L("کاری اجرا نشده است.", "No jobs yet.")) + "</p></div>") +
      "</div></div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("tools", 18) + esc(L("ابزارهای خارجی", "External tools")) + '<span class="spacer"></span>' +
      '<button type="button" class="btn ghost sm" id="dash-tools">' + esc(L("جزئیات", "Details")) + "</button></div>" +
      '<div class="row wrap">' + toolKeys.map(function (k) {
        var t = S.tools[k];
        return '<span class="chip ' + (t.installed ? "ok" : "") + '">' + esc(k) + " · " + esc(t.installed ? L("موجود", "found") : L("نصب نشده", "missing")) + "</span>";
      }).join("") + "</div>" +
      '<div class="note mt-sm">' + esc(L("ابزارهایی مثل apktool، tesseract و adb اختیاری‌اند؛ HomiTranslate آن‌ها را دانلود یا نصب نمی‌کند و بدون آن‌ها هم بخش‌های اصلی کار می‌کنند.",
        "Tools such as apktool, tesseract and adb are optional; HomiTranslate never downloads or installs them and core features work without them.")) + "</div></div>" +

      '<div class="card"><div class="card-title">' + icon("persian", 18) + esc(L("ابزارهای سریع", "Quick tools")) + "</div>" +
      '<div class="col gap-sm">' +
      '<button type="button" class="btn block" data-go="#/persian">' + icon("persian", 15) + esc(L("بررسی متن و RTL فارسی", "Persian text & RTL check")) + "</button>" +
      '<button type="button" class="btn block" data-go="#/fonts">' + icon("fonts", 15) + esc(L("بررسی فونت و پوشش فارسی", "Font coverage check")) + "</button>" +
      '<button type="button" class="btn block" data-go="#/ocr">' + icon("ocr", 15) + esc(L("استخراج متن از تصویر (OCR)", "OCR text extraction")) + "</button>" +
      '<button type="button" class="btn block" data-go="#/patch">' + icon("patch", 15) + esc(L("اعمال یا بازگردانی پچ", "Apply or roll back a patch")) + "</button>" +
      "</div></div>" +

      '<div class="card"><div class="card-title">' + icon("providers", 18) + esc(L("ارائه‌دهنده فعال", "Active provider")) + "</div>" +
      '<div class="row wrap"><span class="chip accent">' + esc(HT.providerLabel(S.cfg.backend)) + "</span>" +
      '<span class="chip">' + esc(L("هدف", "Target")) + ": " + esc(HT.langLabel(S.cfg.target)) + "</span>" +
      '<span class="chip teal">' + esc(HT.profileLabel(S.cfg.profile)) + "</span></div>" +
      '<div class="note mt-sm">' + esc(L("فضای کاری: ", "Workspace: ")) + '<span class="mono ltr">' + esc(S.boot.workspace) + "</span></div>" +
      '<button type="button" class="btn mt-sm" data-go="#/providers">' + icon("settings", 15) + esc(L("تنظیمات ارائه‌دهنده", "Provider settings")) + "</button></div>" +
      "</div></div>";

    view.querySelector("#dash-new").addEventListener("click", function () { HT.openCreateProject(); });
    view.querySelector("#dash-folder").addEventListener("click", function () { HT.openImportFolder(); });
    view.querySelector("#dash-apk").addEventListener("click", function () { HT.openImportApk(); });
    view.querySelector("#dash-projects").addEventListener("click", function () { HT.navigate("#/projects"); });
    view.querySelector("#dash-all").addEventListener("click", function () { HT.navigate("#/projects"); });
    view.querySelector("#dash-tools").addEventListener("click", function () { HT.navigate("#/tools"); });
    view.querySelectorAll("[data-go]").forEach(function (b) { b.addEventListener("click", function () { HT.navigate(b.getAttribute("data-go")); }); });
    bindProjectCards(view);
  };

  function bindProjectCards(root) {
    root.querySelectorAll("[data-act]").forEach(function (b) {
      b.addEventListener("click", async function () {
        var act = b.getAttribute("data-act"), id = b.getAttribute("data-id");
        if (act === "open") { HT.navigate("#/project/" + encodeURIComponent(id) + "/editor"); return; }
        if (act === "duplicate") {
          await HT.withBusy(b, async function () {
            var res = await HT.api("project/duplicate", { body: { id: id } });
            HT.toast(L("پروژه کپی شد: ", "Project duplicated: ") + res.name, "ok");
            HT.reloadPage();
          });
          return;
        }
        if (act === "backup") {
          await HT.withBusy(b, async function () {
            var res = await HT.api("project/backup", { body: { id: id } });
            HT.toast(L("پشتیبان ساخته شد: ", "Backup created: ") + res.path, "ok", 7000);
          });
          return;
        }
        if (act === "archive") {
          var arch = b.getAttribute("data-arch") === "1";
          await HT.withBusy(b, async function () {
            await HT.api("project/archive", { body: { id: id, archived: arch } });
            HT.toast(arch ? L("پروژه بایگانی شد", "Project archived") : L("پروژه از بایگانی خارج شد", "Project unarchived"), "ok");
            HT.reloadPage();
          });
          return;
        }
        if (act === "delete") {
          var ok = await HT.confirm(L("حذف پروژه", "Delete project"),
            L("پروژه حذف می‌شود اما ابتدا یک نسخه پشتیبان در پوشه deleted-backups ساخته می‌شود. فایل‌های اصلی بازی شما دست‌نخورده می‌مانند. ادامه می‌دهید؟",
              "The project folder is removed, but a backup zip is first saved under deleted-backups. Your original game files are untouched. Continue?"),
            { danger: true, okLabel: L("حذف پروژه", "Delete project") });
          if (!ok) return;
          await HT.withBusy(b, async function () {
            var res = await HT.api("project/delete", { body: { id: id, confirm: true } });
            HT.toast(L("پروژه حذف شد. پشتیبان: ", "Project deleted. Backup: ") + (res.backup || "-"), "ok", 7000);
            HT.reloadPage();
          });
        }
      });
    });
  }

  // ================================================================== projects page
  HT.pages.projects = async function (view) {
    var showArchived = false;
    async function load() {
      var res = await HT.api("projects", { query: { archived: showArchived ? 1 : 0 } });
      var list = res.projects || [];
      var grid = view.querySelector("#proj-grid");
      grid.innerHTML = list.length ? list.map(projectCard).join("") :
        '<div class="card empty" style="grid-column:1/-1">' + icon("folder", 40) + "<h3>" + esc(L("پروژه‌ای یافت نشد", "No projects found")) + "</h3><p>" +
        esc(L("یک پروژه جدید بسازید یا از پوشه بازی / فایل APK وارد کنید.", "Create a new project or import from a game folder / APK.")) + "</p></div>";
      bindProjectCards(grid);
      view.querySelector("#proj-count").textContent = HT.num(list.length);
    }
    view.innerHTML =
      '<div class="page-head"><div><h1>' + esc(L("پروژه‌ها", "Projects")) + '</h1><div class="lead">' + esc(L("هر پروژه یک بازی یا مجموعه فایل است که در فضای کاری محلی نگهداری می‌شود.", "Each project is one game or file set stored in your local workspace.")) + "</div></div>" +
      '<div class="row wrap">' +
      '<button type="button" class="btn primary" id="p-new">' + icon("plus", 16) + esc(L("پروژه جدید", "New project")) + "</button>" +
      '<button type="button" class="btn" id="p-folder">' + icon("folder", 16) + esc(L("ورود از پوشه", "Import folder")) + "</button>" +
      '<button type="button" class="btn" id="p-files">' + icon("upload", 16) + esc(L("ورود فایل‌ها", "Import files")) + "</button>" +
      '<button type="button" class="btn" id="p-apk">' + icon("upload", 16) + esc(L("ورود APK", "Import APK")) + "</button>" +
      '<button type="button" class="btn ghost" id="p-restore">' + icon("backup", 16) + esc(L("بازیابی پشتیبان", "Restore backup")) + "</button>" +
      "</div></div>" +
      '<div class="toolbar mb"><label class="check"><input type="checkbox" id="p-arch"> ' + esc(L("نمایش پروژه‌های بایگانی‌شده", "Show archived projects")) + "</label>" +
      '<span class="chip">' + esc(L("تعداد", "Count")) + ': <b id="proj-count">0</b></span></div>' +
      '<div class="proj-grid" id="proj-grid"><div class="loading" style="grid-column:1/-1"><span class="spinner"></span></div></div>';

    view.querySelector("#p-new").addEventListener("click", function () { HT.openCreateProject(); });
    view.querySelector("#p-folder").addEventListener("click", function () { HT.openImportFolder(); });
    view.querySelector("#p-files").addEventListener("click", function () { HT.openImportFiles(null); });
    view.querySelector("#p-apk").addEventListener("click", function () { HT.openImportApk(); });
    view.querySelector("#p-restore").addEventListener("click", function () { HT.openRestore(); });
    view.querySelector("#p-arch").addEventListener("change", function (e) { showArchived = e.target.checked; load(); });
    await load();
  };

  // ================================================================== project shell
  var TABS = [
    ["editor", "edit", "ویرایشگر", "Editor"],
    ["tm", "book", "حافظه ترجمه", "TM"],
    ["glossary", "glossary", "واژه‌نامه", "Glossary"],
    ["qa", "qa", "کیفیت (QA)", "QA"],
    ["manual", "wand", "بسته‌های دستی", "Manual"],
    ["export", "patch", "خروجی و پچ", "Export & patch"],
    ["info", "settings", "اطلاعات", "Info"]
  ];

  HT.applyCounts = function (counts) {
    if (!counts || !S.project) return;
    S.project.counts = counts;
    var c = counts;
    var done = (c.done || 0) + (c.edited || 0) + (c.review || 0) + (c.approved || 0);
    var pct = HT.pct(done, Math.max(1, (c.total || 0) - (c.skip || 0)));
    var p = document.getElementById("proj-progress");
    if (p) p.innerHTML = HT.progressBar(pct);
    var pc = document.getElementById("proj-pct");
    if (pc) pc.textContent = HT.num(pct) + "%";
    var cc = document.getElementById("proj-counts");
    if (cc) cc.innerHTML = countsChips(c);
  };
  function countsChips(c) {
    return '<span class="chip">' + esc(L("کل", "Total")) + ": " + HT.num(c.total || 0) + "</span>" +
      '<span class="chip info">' + esc(L("ترجمه‌شده", "Done")) + ": " + HT.num((c.done || 0) + (c.edited || 0) + (c.review || 0) + (c.approved || 0)) + "</span>" +
      '<span class="chip">' + esc(L("در انتظار", "Pending")) + ": " + HT.num(c.pending || 0) + "</span>" +
      ((c.flagged || 0) ? '<span class="chip bad">' + esc(L("علامت‌خورده", "Flagged")) + ": " + HT.num(c.flagged) + "</span>" : "") +
      ((c.skip || 0) ? '<span class="chip">' + esc(L("ردشده", "Skipped")) + ": " + HT.num(c.skip) + "</span>" : "");
  }

  HT.pages.project = async function (view, route) {
    var pid = route.id;
    var project = await HT.api("project", { query: { id: pid } });
    S.project = project; S.projectId = pid;
    if (S.lastProjectId !== pid) { S.editor = null; S.lastProjectId = pid; S.pendingLineId = null; }
    var c = project.counts || {};
    var done = (c.done || 0) + (c.edited || 0) + (c.review || 0) + (c.approved || 0);
    var pct = project.progress != null ? project.progress : HT.pct(done, Math.max(1, (c.total || 0) - (c.skip || 0)));
    var tab = route.tab || "editor";
    if (!HT.tabs[tab]) tab = "editor";

    view.innerHTML =
      '<div class="proj-head">' +
      '<div class="title"><div class="row wrap gap-sm"><button type="button" class="btn ghost sm" id="proj-back">' + icon("arrowRight", 14) + esc(L("پروژه‌ها", "Projects")) + "</button>" +
      "<h1>" + esc(project.name) + "</h1>" + (project.archived ? '<span class="chip warn">' + esc(L("بایگانی", "Archived")) + "</span>" : "") + "</div>" +
      '<div class="meta">' +
      '<span class="chip">' + esc(platformLabel(project.platform)) + "</span>" +
      '<span class="chip accent">' + esc(engineLabel(project.engine)) + "</span>" +
      '<span class="chip">' + esc(HT.langLabel(project.source_lang)) + " ← " + esc(HT.langLabel(project.target_lang)) + "</span>" +
      '<span class="chip teal">' + esc(HT.profileLabel(project.profile)) + "</span>" +
      '<span class="chip mono">' + esc(project.id) + "</span>" +
      "</div></div>" +
      '<div class="progress-box"><div class="progress-row"><div class="progress" id="proj-progress">' + '<span style="width:' + Math.max(0, Math.min(100, pct)) + '%"></span></div>' +
      '<span class="pct" id="proj-pct">' + HT.num(pct) + "%</span></div>" +
      '<div class="row wrap gap-sm mt-sm" id="proj-counts">' + countsChips(c) + "</div></div>" +
      '<div class="actions">' +
      '<button type="button" class="btn primary" id="proj-translate">' + icon("play", 15) + esc(L("ترجمه", "Translate")) + "</button>" +
      '<button type="button" class="btn" id="proj-edit">' + icon("settings", 15) + esc(L("تنظیمات", "Settings")) + "</button>" +
      '<button type="button" class="btn" id="proj-backup" title="' + esc(L("پشتیبان‌گیری", "Backup")) + '">' + icon("backup", 15) + "</button>" +
      '<button type="button" class="btn" id="proj-dup" title="' + esc(L("کپی", "Duplicate")) + '">' + icon("duplicate", 15) + "</button>" +
      '<button type="button" class="btn" id="proj-arch" title="' + esc(project.archived ? L("خروج از بایگانی", "Unarchive") : L("بایگانی", "Archive")) + '">' + icon("archive", 15) + "</button>" +
      '<button type="button" class="btn danger" id="proj-del" title="' + esc(L("حذف", "Delete")) + '">' + icon("trash", 15) + "</button>" +
      "</div></div>" +
      '<div class="tabs" id="proj-tabs">' + TABS.map(function (t) {
        return '<button type="button" class="tab' + (t[0] === tab ? " active" : "") + '" data-tab="' + t[0] + '">' + icon(t[1], 15) + esc(L(t[2], t[3])) + "</button>";
      }).join("") + "</div>" +
      '<div id="proj-tab-body"><div class="loading"><span class="spinner"></span></div></div>';

    view.querySelector("#proj-back").addEventListener("click", function () { HT.navigate("#/projects"); });
    view.querySelectorAll("[data-tab]").forEach(function (b) {
      b.addEventListener("click", function () { HT.navigate("#/project/" + encodeURIComponent(pid) + "/" + b.getAttribute("data-tab")); });
    });
    view.querySelector("#proj-translate").addEventListener("click", function () { HT.openTranslate(project); });
    view.querySelector("#proj-edit").addEventListener("click", function () { HT.openEditProject(project); });
    view.querySelector("#proj-backup").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/backup", { body: { id: pid } });
        HT.toast(L("پشتیبان ساخته شد: ", "Backup created: ") + res.path, "ok", 7000);
      });
    });
    view.querySelector("#proj-dup").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/duplicate", { body: { id: pid } });
        HT.toast(L("کپی ساخته شد: ", "Duplicated: ") + res.name, "ok");
        HT.navigate("#/project/" + encodeURIComponent(res.id) + "/editor");
      });
    });
    view.querySelector("#proj-arch").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      await HT.withBusy(b, async function () {
        await HT.api("project/archive", { body: { id: pid, archived: !project.archived } });
        HT.reloadPage();
      });
    });
    view.querySelector("#proj-del").addEventListener("click", async function () {
      var ok = await HT.confirm(L("حذف پروژه", "Delete project"),
        L("ابتدا یک پشتیبان در deleted-backups ساخته می‌شود و سپس پوشه پروژه حذف می‌شود. فایل‌های اصلی بازی دست‌نخورده می‌مانند.",
          "A backup is saved under deleted-backups first, then the project folder is removed. Original game files are untouched."),
        { danger: true, okLabel: L("حذف", "Delete") });
      if (!ok) return;
      try {
        var res = await HT.api("project/delete", { body: { id: pid, confirm: true } });
        HT.toast(L("حذف شد. پشتیبان: ", "Deleted. Backup: ") + (res.backup || "-"), "ok", 7000);
        HT.navigate("#/projects");
      } catch (e) { HT.toast(e.message, "error"); }
    });

    var body = view.querySelector("#proj-tab-body");
    await HT.tabs[tab](body, project);
  };

  // ================================================================== info tab
  HT.tabs.info = async function (container, project) {
    var info = project.engine_info || {};
    var activities = project.activities || [];
    var exportsList = project.exports || [];
    container.innerHTML =
      '<div class="grid side"><div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("settings", 18) + esc(L("تنظیمات پروژه", "Project settings")) + "</div>" +
      '<div class="form-grid">' +
      '<div class="field"><label>' + esc(L("نام پروژه", "Project name")) + '</label><input class="input" id="ip-name" value="' + esc(project.name) + '"></div>' +
      '<div class="field"><label>' + esc(L("نام بازی", "Game name")) + '</label><input class="input" id="ip-game" value="' + esc(project.game_name || "") + '"></div>' +
      '<div class="field"><label>' + esc(L("پلتفرم", "Platform")) + '</label><select class="select" id="ip-platform">' +
      ["windows", "android", "other"].map(function (p) { return '<option value="' + p + '"' + (project.platform === p ? " selected" : "") + ">" + esc(platformLabel(p)) + "</option>"; }).join("") + "</select></div>" +
      '<div class="field"><label>' + esc(L("موتور بازی", "Engine")) + '</label><select class="select" id="ip-engine">' +
      ["unknown", "renpy", "unity", "unreal", "godot", "rpgmaker", "android", "gettext", "other"].map(function (e) { return '<option value="' + e + '"' + (project.engine === e ? " selected" : "") + ">" + esc(engineLabel(e)) + "</option>"; }).join("") + "</select></div>" +
      '<div class="field"><label>' + esc(L("زبان مبدأ", "Source language")) + '</label><select class="select" id="ip-src">' + HT.langOptions(project.source_lang, true) + "</select></div>" +
      '<div class="field"><label>' + esc(L("زبان هدف", "Target language")) + '</label><select class="select" id="ip-tgt">' + HT.langOptions(project.target_lang, false) + "</select></div>" +
      '<div class="field"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="ip-profile">' + HT.profileOptions(project.profile) + "</select>" +
      '<div class="hint" id="ip-profile-desc">' + esc(HT.profileDesc(project.profile)) + "</div></div>" +
      '<div class="field"><label>' + esc(L("یادداشت", "Notes")) + '</label><textarea class="textarea" id="ip-notes" rows="3">' + esc(project.notes || "") + "</textarea></div>" +
      "</div>" +
      '<div class="mt"><button type="button" class="btn primary" id="ip-save">' + icon("save", 15) + esc(L("ذخیره تغییرات", "Save changes")) + "</button></div></div>" +

      '<div class="card"><div class="card-title">' + icon("info", 18) + esc(L("اطلاعات موتور و ورود", "Engine & import info")) + "</div>" +
      '<dl class="kv"><dt>' + esc(L("شناسه", "ID")) + '</dt><dd class="mono">' + esc(project.id) + "</dd>" +
      "<dt>" + esc(L("ساخته‌شده", "Created")) + "</dt><dd>" + esc(HT.fmtDate(project.created_at)) + "</dd>" +
      "<dt>" + esc(L("به‌روزرسانی", "Updated")) + "</dt><dd>" + esc(HT.fmtDate(project.updated_at)) + "</dd>" +
      "<dt>" + esc(L("فضای کاری", "Workspace")) + '</dt><dd class="mono ltr">' + esc(S.boot.workspace) + "</dd></dl>" +
      (Object.keys(info).length ? '<div class="mt"><div class="label mb">engine_info</div><div class="code" style="max-height:240px;overflow:auto">' + esc(JSON.stringify(info, null, 2)) + "</div></div>" : "") +
      "</div></div>" +

      '<div class="stack">' +
      '<div class="card"><div class="card-title">' + icon("file", 18) + esc(L("فایل‌های پروژه", "Project files")) + "</div>" +
      ((project.files || []).length ? '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("مسیر", "Path")) + "</th><th>" + esc(L("فرمت", "Format")) + "</th><th>" + esc(L("خطوط", "Lines")) + "</th><th>" + esc(L("وضعیت", "Status")) + "</th></tr></thead><tbody>" +
        project.files.map(function (f) {
          var st = f.stats || {};
          return '<tr><td class="mono ltr">' + esc(f.rel_path) + '</td><td><span class="chip">' + esc(f.fmt) + "</span></td><td class=\"num\">" + HT.num(st.total || 0) +
            '</td><td><span class="chip ' + (f.exists ? "ok" : "bad") + '">' + esc(f.exists ? L("موجود", "present") : L("فایل مبدأ یافت نشد", "source missing")) + "</span></td></tr>";
        }).join("") + "</tbody></table></div>"
        : '<div class="empty"><p>' + esc(L("فایلی وارد نشده است.", "No files imported.")) + "</p></div>") + "</div>" +

      '<div class="card"><div class="card-title">' + icon("patch", 18) + esc(L("خروجی‌ها و پشتیبان‌ها", "Exports & backups")) + "</div>" +
      (exportsList.length ? '<div class="table-wrap"><table class="table"><thead><tr><th>' + esc(L("نوع", "Kind")) + "</th><th>" + esc(L("زمان", "Time")) + "</th><th>" + esc(L("مسیر", "Path")) + "</th></tr></thead><tbody>" +
        exportsList.map(function (e) {
          return '<tr><td><span class="chip">' + esc(e.kind) + '</span></td><td class="tiny">' + esc(HT.fmtDate(e.created_at)) + '</td><td class="mono ltr tiny break">' + esc(e.path) + "</td></tr>";
        }).join("") + "</tbody></table></div>"
        : '<div class="empty"><p>' + esc(L("هنوز خروجی یا پشتیبانی ساخته نشده است.", "No exports or backups yet.")) + "</p></div>") + "</div>" +

      '<div class="card"><div class="card-title">' + icon("play", 18) + esc(L("فعالیت‌های اخیر", "Recent activity")) + "</div>" +
      (activities.length ? '<div class="col gap-sm">' + activities.map(function (a) {
        return '<div class="row top gap-sm"><span class="chip">' + esc(a.kind) + '</span><div class="grow small">' + esc(a.message) +
          '<div class="tiny faint">' + esc(HT.fmtDate(a.created_at)) + "</div></div></div>";
      }).join("") + "</div>" : '<div class="empty"><p>' + esc(L("فعالیتی ثبت نشده است.", "No activity yet.")) + "</p></div>") + "</div>" +
      "</div></div>";

    var profSel = container.querySelector("#ip-profile");
    profSel.addEventListener("change", function () { container.querySelector("#ip-profile-desc").textContent = HT.profileDesc(profSel.value); });
    container.querySelector("#ip-save").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      await HT.withBusy(b, async function () {
        var body = {
          id: project.id,
          name: container.querySelector("#ip-name").value.trim(),
          game_name: container.querySelector("#ip-game").value.trim(),
          platform: container.querySelector("#ip-platform").value,
          engine: container.querySelector("#ip-engine").value,
          source_lang: container.querySelector("#ip-src").value,
          target_lang: container.querySelector("#ip-tgt").value,
          profile: profSel.value,
          notes: container.querySelector("#ip-notes").value
        };
        await HT.api("project/update", { body: body });
        HT.toast(L("تنظیمات ذخیره شد", "Settings saved"), "ok");
        HT.reloadPage();
      });
    });
  };

  // ================================================================== modals
  HT.openCreateProject = function (onDone) {
    var m = HT.openModal({
      title: L("پروژه جدید", "New project"),
      body:
        '<div class="form-grid">' +
        '<div class="field"><label>' + esc(L("نام پروژه *", "Project name *")) + '</label><input class="input" id="cp-name" autofocus placeholder="' + esc(L("مثلاً: Eldoria", "e.g. Eldoria")) + '"></div>' +
        '<div class="field"><label>' + esc(L("نام بازی", "Game name")) + '</label><input class="input" id="cp-game" placeholder="' + esc(L("اختیاری", "Optional")) + '"></div>' +
        '<div class="field"><label>' + esc(L("پلتفرم", "Platform")) + '</label><select class="select" id="cp-platform"><option value="windows">' + esc(L("ویندوز", "Windows")) + '</option><option value="android">' + esc(L("اندروید", "Android")) + '</option><option value="other">' + esc(L("سایر", "Other")) + "</option></select></div>" +
        '<div class="field"><label>' + esc(L("موتور بازی", "Engine")) + '</label><select class="select" id="cp-engine">' +
        ["unknown", "renpy", "unity", "unreal", "godot", "rpgmaker", "android", "gettext", "other"].map(function (e) { return '<option value="' + e + '">' + esc(engineLabel(e)) + "</option>"; }).join("") + "</select></div>" +
        '<div class="field"><label>' + esc(L("زبان مبدأ", "Source language")) + '</label><select class="select" id="cp-src">' + HT.langOptions("auto", true) + "</select></div>" +
        '<div class="field"><label>' + esc(L("زبان هدف", "Target language")) + '</label><select class="select" id="cp-tgt">' + HT.langOptions((S.cfg && S.cfg.target) || "fa", false) + "</select></div>" +
        '<div class="field full"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="cp-profile">' + HT.profileOptions((S.cfg && S.cfg.profile) || "natural") + '</select><div class="hint" id="cp-profile-desc"></div></div>' +
        '<div class="field full"><label>' + esc(L("یادداشت", "Notes")) + '</label><textarea class="textarea" id="cp-notes" rows="2"></textarea></div>' +
        "</div>",
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="cp-create">' + icon("plus", 15) + esc(L("ساخت پروژه", "Create project")) + "</button>"
    });
    var root = m.root;
    var psel = root.querySelector("#cp-profile");
    var upd = function () { root.querySelector("#cp-profile-desc").textContent = HT.profileDesc(psel.value); };
    psel.addEventListener("change", upd); upd();
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#cp-create").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      var name = root.querySelector("#cp-name").value.trim();
      if (!name) { HT.toast(L("نام پروژه را وارد کنید", "Enter a project name"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res = await HT.api("projects/create", { body: {
          name: name, game_name: root.querySelector("#cp-game").value.trim() || name,
          platform: root.querySelector("#cp-platform").value, engine: root.querySelector("#cp-engine").value,
          source_lang: root.querySelector("#cp-src").value, target_lang: root.querySelector("#cp-tgt").value,
          profile: psel.value, notes: root.querySelector("#cp-notes").value
        } });
        m.close();
        HT.toast(L("پروژه ساخته شد", "Project created"), "ok");
        if (onDone) onDone(res); else HT.navigate("#/project/" + encodeURIComponent(res.id) + "/editor");
      });
    });
  };

  HT.openEditProject = function (project) {
    var m = HT.openModal({
      title: L("تنظیمات پروژه", "Project settings"),
      body:
        '<div class="form-grid">' +
        '<div class="field"><label>' + esc(L("نام پروژه", "Project name")) + '</label><input class="input" id="ep-name" value="' + esc(project.name) + '"></div>' +
        '<div class="field"><label>' + esc(L("نام بازی", "Game name")) + '</label><input class="input" id="ep-game" value="' + esc(project.game_name || "") + '"></div>' +
        '<div class="field"><label>' + esc(L("پلتفرم", "Platform")) + '</label><select class="select" id="ep-platform">' +
        ["windows", "android", "other"].map(function (p) { return '<option value="' + p + '"' + (project.platform === p ? " selected" : "") + ">" + esc(platformLabel(p)) + "</option>"; }).join("") + "</select></div>" +
        '<div class="field"><label>' + esc(L("موتور", "Engine")) + '</label><select class="select" id="ep-engine">' +
        ["unknown", "renpy", "unity", "unreal", "godot", "rpgmaker", "android", "gettext", "other"].map(function (e) { return '<option value="' + e + '"' + (project.engine === e ? " selected" : "") + ">" + esc(engineLabel(e)) + "</option>"; }).join("") + "</select></div>" +
        '<div class="field"><label>' + esc(L("زبان مبدأ", "Source")) + '</label><select class="select" id="ep-src">' + HT.langOptions(project.source_lang, true) + "</select></div>" +
        '<div class="field"><label>' + esc(L("زبان هدف", "Target")) + '</label><select class="select" id="ep-tgt">' + HT.langOptions(project.target_lang, false) + "</select></div>" +
        '<div class="field full"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="ep-profile">' + HT.profileOptions(project.profile) + "</select></div>" +
        '<div class="field full"><label>' + esc(L("یادداشت", "Notes")) + '</label><textarea class="textarea" id="ep-notes" rows="2">' + esc(project.notes || "") + "</textarea></div>" +
        "</div>",
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="ep-save">' + icon("save", 15) + esc(L("ذخیره", "Save")) + "</button>"
    });
    var root = m.root;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#ep-save").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      await HT.withBusy(b, async function () {
        await HT.api("project/update", { body: {
          id: project.id, name: root.querySelector("#ep-name").value.trim(), game_name: root.querySelector("#ep-game").value.trim(),
          platform: root.querySelector("#ep-platform").value, engine: root.querySelector("#ep-engine").value,
          source_lang: root.querySelector("#ep-src").value, target_lang: root.querySelector("#ep-tgt").value,
          profile: root.querySelector("#ep-profile").value, notes: root.querySelector("#ep-notes").value
        } });
        m.close();
        HT.toast(L("ذخیره شد", "Saved"), "ok");
        HT.reloadPage();
      });
    });
  };

  HT.openTranslate = function (project) {
    var cfg = S.cfg || {};
    var m = HT.openModal({
      title: L("ترجمه پروژه", "Translate project"),
      body:
        '<div class="note info mb">' + esc(L("ترجمه در پس‌زمینه اجرا می‌شود و می‌توانید آن را موقتاً متوقف، ادامه یا لغو کنید. خطوط ترجمه‌شده در پایگاه داده پروژه ذخیره می‌شوند.",
          "Translation runs in the background and can be paused, resumed or cancelled. Translated lines are saved in the project database.")) + "</div>" +
        '<div class="form-grid">' +
        '<div class="field"><label>' + esc(L("ارائه‌دهنده", "Provider")) + '</label><select class="select" id="tr-provider">' + HT.providerOptions(cfg.backend, { noManual: true }) + "</select></div>" +
        '<div class="field"><label>' + esc(L("مدل (اختیاری)", "Model (optional)")) + '</label><input class="input ltr" id="tr-model" placeholder="' + esc(L("مدل ذخیره‌شده در تنظیمات", "Model from settings")) + '"></div>' +
        '<div class="field"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="tr-profile">' + HT.profileOptions(project.profile) + "</select></div>" +
        '<div class="field"><label>' + esc(L("اندازه دسته", "Batch size")) + '</label><input class="input" type="number" id="tr-batch" min="1" max="60" value="' + esc(cfg.batch || 30) + '"></div>' +
        "</div>" +
        '<div class="col gap-sm mt">' +
        '<label class="check"><input type="checkbox" id="tr-skip-glossary"> ' + esc(L("واژه‌نامه ترجمه نشود", "Skip glossary translation")) + "</label>" +
        '<label class="check"><input type="checkbox" id="tr-flagged"> ' + esc(L("خطوط علامت‌خورده دوباره تلاش شوند", "Retry flagged lines")) + "</label>" +
        '<label class="check"><input type="checkbox" id="tr-tm" checked> ' + esc(L("ثبت نتایج در حافظه ترجمه پروژه", "Record results in the project TM")) + "</label>" +
        '<label class="check"><input type="checkbox" id="tr-tm-approved"> ' + esc(L("فقط خطوط تأییدشده در TM ثبت شوند", "Only approved lines go to TM")) + "</label>" +
        "</div>" +
        '<div class="note mt-sm">' + esc(L("ارائه‌دهنده دستی (بسته‌های دستی) مدلی صدا نمی‌زند؛ از تب «بسته‌های دستی» استفاده کنید.",
          "The manual provider does not call a model; use the Manual packets tab instead.")) + "</div>",
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="tr-start">' + icon("play", 15) + esc(L("شروع ترجمه", "Start translation")) + "</button>"
    });
    var root = m.root;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#tr-start").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      await HT.withBusy(b, async function () {
        var body = {
          id: project.id, provider: root.querySelector("#tr-provider").value,
          model: root.querySelector("#tr-model").value.trim() || undefined,
          profile: root.querySelector("#tr-profile").value,
          batch: Number(root.querySelector("#tr-batch").value) || 30,
          skip_glossary: root.querySelector("#tr-skip-glossary").checked,
          flagged_again: root.querySelector("#tr-flagged").checked,
          tm: root.querySelector("#tr-tm").checked,
          tm_approved: root.querySelector("#tr-tm-approved").checked
        };
        var res = await HT.api("project/translate", { body: body });
        m.close();
        HT.toast(L("ترجمه در پس‌زمینه شروع شد", "Translation started in the background"), "ok");
        HT.watchJob(res.job);
      });
    });
  };

  HT.openImportFolder = function (onDone) {
    var m = HT.openModal({
      title: L("ورود از پوشه بازی", "Import from game folder"),
      wide: true,
      body:
        '<div class="field"><label>' + esc(L("مسیر پوشه بازی روی این کامپیوتر", "Game folder path on this computer")) + '</label>' +
        '<div class="row"><input class="input ltr grow" id="if-folder" placeholder="C:\\Games\\MyGame" autofocus>' +
        '<button type="button" class="btn" id="if-detect">' + icon("search", 15) + esc(L("تشخیص موتور", "Detect engine")) + "</button></div>" +
        '<div class="hint">' + esc(L("هیچ فایلی از پوشه بازی تغییر نمی‌کند؛ فقط فایل‌های متنی پشتیبانی‌شده کپی و وارد پروژه می‌شوند.", "Nothing in the game folder is modified; supported text files are copied into the project.")) + "</div></div>" +
        '<div id="if-detect-out" class="mt"></div>' +
        '<div class="form-grid mt">' +
        '<div class="field"><label>' + esc(L("نام پروژه", "Project name")) + '</label><input class="input" id="if-name" placeholder="' + esc(L("پیش‌فرض: نام پوشه", "Default: folder name")) + '"></div>' +
        '<div class="field"><label>' + esc(L("زبان هدف", "Target language")) + '</label><select class="select" id="if-tgt">' + HT.langOptions((S.cfg && S.cfg.target) || "fa", false) + "</select></div>" +
        '<div class="field"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="if-profile">' + HT.profileOptions((S.cfg && S.cfg.profile) || "natural") + "</select></div>" +
        '<div class="field"><label>' + esc(L("محداکثر فایل", "Max files")) + '</label><input class="input" type="number" id="if-limit" value="500" min="1" max="2000"></div>' +
        "</div>" +
        '<div id="if-scan-out" class="mt"></div>',
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn" id="if-scan">' + icon("search", 15) + esc(L("اسکن فایل‌ها", "Scan files")) + "</button>" +
        '<button type="button" class="btn primary" id="if-import">' + icon("download", 15) + esc(L("ورود به پروژه", "Import into project")) + "</button>"
    });
    var root = m.root;
    var scanData = null;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#if-detect").addEventListener("click", async function (e) {
      var b = e.currentTarget, folder = root.querySelector("#if-folder").value.trim();
      if (!folder) { HT.toast(L("مسیر پوشه را وارد کنید", "Enter a folder path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var det = await HT.api("engines/detect", { query: { path: folder } });
        var out = root.querySelector("#if-detect-out");
        out.innerHTML = '<div class="card tight"><div class="row wrap"><span class="chip accent">' + esc(det.name || det.engine) + '</span><span class="chip">' +
          esc(L("اطمینان", "Confidence")) + ": " + esc(det.confidence || "-") + '</span><span class="chip ' + (det.supported ? "ok" : "warn") + '">' +
          esc(det.supported ? L("پشتیبانی‌شده", "Supported") : L("نیازمند استخراج دستی", "Needs manual extraction")) + "</span></div>" +
          (det.evidence && det.evidence.length ? '<ul class="list-clean mt-sm small">' + det.evidence.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : "") +
          (det.limitations && det.limitations.length ? '<div class="note warn mt-sm small">' + det.limitations.map(esc).join("<br>") + "</div>" : "") +
          (det.resources && det.resources.length ? '<div class="tiny muted mt-sm">' + esc(L("فایل‌های متنی قابل ورود", "Importable text files")) + ": " + HT.num(det.resources.length) + "</div>" : "") +
          "</div>";
        if (!root.querySelector("#if-name").value.trim()) root.querySelector("#if-name").value = folder.replace(/[\\/]+$/, "").split(/[\\/]/).pop();
      });
    });
    root.querySelector("#if-scan").addEventListener("click", async function (e) {
      var b = e.currentTarget, folder = root.querySelector("#if-folder").value.trim();
      if (!folder) { HT.toast(L("مسیر پوشه را وارد کنید", "Enter a folder path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var scan = await HT.api("engines/scan", { query: { path: folder } });
        scanData = scan;
        var out = root.querySelector("#if-scan-out");
        out.innerHTML = '<div class="row wrap mb"><span class="chip">' + esc(L("فایل‌های قابل ورود", "Importable files")) + ": " + HT.num(scan.count) + "</span>" +
          '<span class="chip">' + esc(L("حجم", "Size")) + ": " + HT.num(Math.round((scan.bytes || 0) / 1024)) + " KB</span>" +
          (scan.truncated ? '<span class="chip warn">' + esc(L("لیست بریده شد", "List truncated")) + "</span>" : "") + "</div>" +
          (scan.files && scan.files.length ? '<div class="check-list">' + scan.files.map(function (f, i) {
            return '<label><input type="checkbox" class="if-file" value="' + esc(f.path) + '" checked><span class="p">' + esc(f.path) + '</span><span class="f">' + esc(f.format) + "</span></label>";
          }).join("") + "</div>" : '<div class="note warn">' + esc(L("فایل متنی پشتیبانی‌شده‌ای پیدا نشد.", "No supported text files were found.")) + "</div>") +
          (scan.skipped && scan.skipped.length ? '<details class="mt-sm"><summary class="small muted">' + esc(L("فایل‌های ردشده", "Skipped files")) + " (" + HT.num(scan.skipped.length) + ')</summary><div class="tiny muted mt-sm">' +
            scan.skipped.slice(0, 40).map(function (s) { return '<div class="mono ltr">' + esc(s.path) + " — " + esc(s.reason) + "</div>"; }).join("") + "</div></details>" : "");
      });
    });
    root.querySelector("#if-import").addEventListener("click", async function (e) {
      var b = e.currentTarget, folder = root.querySelector("#if-folder").value.trim();
      if (!folder) { HT.toast(L("مسیر پوشه را وارد کنید", "Enter a folder path"), "warn"); return; }
      var files = Array.prototype.slice.call(root.querySelectorAll(".if-file:checked")).map(function (c) { return c.value; });
      if (scanData && !files.length) { HT.toast(L("حداقل یک فایل انتخاب کنید", "Select at least one file"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res = await HT.api("project/import-folder", { body: {
          folder: folder, name: root.querySelector("#if-name").value.trim() || undefined,
          target_lang: root.querySelector("#if-tgt").value, profile: root.querySelector("#if-profile").value,
          limit: Number(root.querySelector("#if-limit").value) || 500,
          files: scanData ? files : undefined
        } });
        m.close();
        HT.toast(L("ورود انجام شد: ", "Imported: ") + HT.num(res.imported.length) + L(" فایل", " file(s)") +
          (res.skipped.length ? " · " + L("ردشده: ", "skipped: ") + HT.num(res.skipped.length) : ""), "ok", 6000);
        if (onDone) onDone(res); else HT.navigate("#/project/" + encodeURIComponent(res.project.id) + "/editor");
      });
    });
  };

  HT.openImportFiles = function (pid, onDone) {
    var projects = (S.projects || []).filter(function (p) { return !p.archived; });
    var m = HT.openModal({
      title: L("ورود فایل‌های متنی", "Import text files"),
      wide: true,
      body:
        (pid ? "" : '<div class="form-grid mb">' +
          '<div class="field"><label>' + esc(L("پروژه مقصد", "Target project")) + '</label><select class="select" id="im-project"><option value="">' + esc(L("— پروژه جدید —", "— new project —")) + "</option>" +
          projects.map(function (p) { return '<option value="' + esc(p.id) + '">' + esc(p.name) + "</option>"; }).join("") + "</select></div>" +
          '<div class="field"><label>' + esc(L("نام پروژه جدید", "New project name")) + '</label><input class="input" id="im-newname" placeholder="' + esc(L("اگر پروژه جدید است", "If creating a new project")) + '"></div>' +
          '<div class="field"><label>' + esc(L("زبان هدف", "Target language")) + '</label><select class="select" id="im-tgt">' + HT.langOptions((S.cfg && S.cfg.target) || "fa", false) + "</select></div>" +
          '<div class="field"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="im-profile">' + HT.profileOptions((S.cfg && S.cfg.profile) || "natural") + "</select></div>" +
          "</div>") +
        '<div class="field"><label>' + esc(L("فایل‌ها (txt, csv, po, kv, json, xml, rpy و ...)", "Files (txt, csv, po, kv, json, xml, rpy, ...)")) + '</label>' +
        '<input type="file" id="im-files" multiple class="input"></div>' +
        '<div class="note mt-sm">' + esc(L("فرمت از روی پسوند تشخیص داده می‌شود. فایل‌های XML فقط وقتی به‌عنوان منبع اندروید (<resources>) شناسایی شوند پذیرفته می‌شوند. حداکثر ۳۰۰ فایل و ۹۶ مگابایت در هر بار.",
          "Format is detected from the extension. XML files are accepted only as Android <resources> files. Up to 300 files / 96 MB per request.")) + "</div>" +
        '<div id="im-out" class="mt"></div>',
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="im-go">' + icon("upload", 15) + esc(L("ورود فایل‌ها", "Import files")) + "</button>"
    });
    var root = m.root;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#im-go").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      var files = Array.prototype.slice.call(root.querySelector("#im-files").files || []);
      if (!files.length) { HT.toast(L("فایلی انتخاب نشده است", "No files selected"), "warn"); return; }
      if (files.length > 300) { HT.toast(L("حداکثر ۳۰۰ فایل در هر بار", "At most 300 files per request"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var targetId = pid;
        if (!targetId) {
          targetId = root.querySelector("#im-project").value;
          if (!targetId) {
            var nm = root.querySelector("#im-newname").value.trim();
            if (!nm) throw new Error(L("یک پروژه انتخاب کنید یا نام پروژه جدید را وارد کنید", "Select a project or enter a new project name"));
            var created = await HT.api("projects/create", { body: { name: nm, target_lang: root.querySelector("#im-tgt").value, profile: root.querySelector("#im-profile").value } });
            targetId = created.id;
          }
        }
        var payload = [];
        for (var i = 0; i < files.length; i++) {
          var f = files[i];
          var b64 = await HT.readFileB64(f);
          payload.push({ name: f.name, rel_path: f.name, content_b64: b64 });
        }
        var res = await HT.api("project/import-files", { body: { id: targetId, files: payload } });
        m.close();
        HT.toast(L("ورود انجام شد: ", "Imported: ") + HT.num(res.imported.length) + L(" فایل", " file(s)") +
          (res.skipped.length ? " · " + L("ردشده: ", "skipped: ") + HT.num(res.skipped.length) : ""), res.skipped.length ? "warn" : "ok", 6000);
        if (onDone) onDone(res); else HT.navigate("#/project/" + encodeURIComponent(res.project.id) + "/editor");
      });
    });
  };

  HT.openImportApk = function (onDone) {
    var apktool = S.tools && S.tools.apktool && S.tools.apktool.installed;
    var m = HT.openModal({
      title: L("ورود APK اندروید", "Import Android APK"),
      wide: true,
      body:
        '<div class="note info mb">' + esc(L("APK فقط خوانده می‌شود و هرگز تغییر نمی‌کند. فایل‌های XML متنی (res/values*/strings.xml) استخراج و وارد پروژه می‌شوند. اگر منابع APK فشرده/باینری باشند به apktool نیاز است.",
          "The APK is only read and never modified. Plain-text XML resources (res/values*/strings.xml) are extracted into the project. If resources are compiled/binary, apktool is required.")) + "</div>" +
        '<div class="form-grid">' +
        '<div class="field"><label>' + esc(L("فایل APK", "APK file")) + '</label><input type="file" id="ap-file" accept=".apk,.xapk,.apks,.zip" class="input"></div>' +
        '<div class="field"><label>' + esc(L("یا مسیر فایل روی دیسک", "Or file path on disk")) + '</label><input class="input ltr" id="ap-path" placeholder="C:\\Games\\game.apk"></div>' +
        "</div>" +
        '<div class="row mt"><button type="button" class="btn" id="ap-inspect">' + icon("search", 15) + esc(L("بازرسی APK", "Inspect APK")) + "</button>" +
        '<span class="tiny muted">' + esc(L("هیچ چیزی نصب یا اجرا نمی‌شود.", "Nothing is installed or executed.")) + "</span></div>" +
        '<div id="ap-scan" class="mt"></div>' +
        '<div class="form-grid mt">' +
        '<div class="field"><label>' + esc(L("نام پروژه", "Project name")) + '</label><input class="input" id="ap-name" placeholder="' + esc(L("پیش‌فرض: نام فایل", "Default: file name")) + '"></div>' +
        '<div class="field"><label>' + esc(L("زبان هدف", "Target language")) + '</label><select class="select" id="ap-tgt">' + HT.langOptions((S.cfg && S.cfg.target) || "fa", false) + "</select></div>" +
        '<div class="field"><label>' + esc(L("پروفایل لحن", "Style profile")) + '</label><select class="select" id="ap-profile">' + HT.profileOptions((S.cfg && S.cfg.profile) || "natural") + "</select></div>" +
        '<div class="field"><label>' + esc(L("زبان‌های منابع (locales)", "Resource locales")) + '</label><div id="ap-locales" class="check-list" style="max-height:120px"><div class="tiny muted" style="padding:6px">' + esc(L("ابتدا APK را بازرسی کنید", "Inspect the APK first")) + "</div></div></div>" +
        "</div>" +
        '<label class="check mt"><input type="checkbox" id="ap-decode"' + (apktool ? "" : " disabled") + "> " + esc(L("رمزگشایی کامل با apktool (نیاز به نصب apktool)", "Full decode with apktool (requires apktool)")) +
        (apktool ? "" : ' <span class="chip warn">' + esc(L("apktool نصب نیست", "apktool not installed")) + "</span>") + "</label>" +
        '<div id="ap-out" class="mt"></div>',
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="ap-import">' + icon("download", 15) + esc(L("ورود به پروژه", "Import into project")) + "</button>"
    });
    var root = m.root;
    var uploadB64 = null, uploadName = null, scan = null;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#ap-inspect").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      var file = (root.querySelector("#ap-file").files || [])[0];
      var path = root.querySelector("#ap-path").value.trim();
      if (!file && !path) { HT.toast(L("فایل APK یا مسیر آن را انتخاب کنید", "Choose an APK file or enter its path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var res;
        if (file) {
          uploadB64 = await HT.readFileB64(file);
          uploadName = file.name;
          res = await HT.api("android/inspect", { body: { name: file.name, content_b64: uploadB64 } });
        } else {
          uploadB64 = null; uploadName = null;
          res = await HT.api("android/inspect", { query: { path: path } });
        }
        scan = res;
        var out = root.querySelector("#ap-scan");
        out.innerHTML = '<div class="card tight"><div class="row wrap">' +
          '<span class="chip accent">' + esc(L("موتور اصلی", "Primary engine")) + ": " + esc(res.primary_engine || "-") + "</span>" +
          '<span class="chip">' + esc(L("حجم", "Size")) + ": " + HT.num(Math.round((res.bytes || 0) / 1048576 * 10) / 10) + " MB</span>" +
          '<span class="chip">DEX: ' + HT.num(res.dex_files || 0) + "</span>" +
          '<span class="chip">ABI: ' + esc((res.abis || []).join(", ") || "-") + "</span>" +
          '<span class="chip ' + (res.supported_xml ? "ok" : "warn") + '">' + esc(L("XML متنی", "Plain XML")) + ": " + HT.num((res.xml_entries || []).length) + "</span>" +
          '<span class="chip ' + (res.supported ? "ok" : "warn") + '">' + esc(res.supported ? L("قابل ورود", "Importable") : L("محدود", "Limited")) + "</span></div>" +
          '<div class="tiny muted mt-sm">SHA-256: <span class="mono ltr">' + esc(res.sha256 || "") + "</span></div>" +
          (res.limitations && res.limitations.length ? '<div class="note warn mt-sm small">' + res.limitations.map(esc).join("<br>") + "</div>" : "") + "</div>";
        var loc = root.querySelector("#ap-locales");
        var locales = res.locales || [];
        loc.innerHTML = locales.length ? locales.map(function (l) {
          return '<label><input type="checkbox" class="ap-loc" value="' + esc(l) + '"' + (l === "default" ? " checked" : "") + '><span class="p">' + esc(l === "default" ? L("پیش‌فرض (values)", "default (values)") : l) + "</span></label>";
        }).join("") : '<div class="tiny muted" style="padding:6px">' + esc(L("locale یافت نشد", "No locales found")) + "</div>";
        if (!root.querySelector("#ap-name").value.trim()) {
          var nm = file ? file.name : path.split(/[\\/]/).pop();
          root.querySelector("#ap-name").value = nm.replace(/\.(apk|xapk|apks|zip)$/i, "");
        }
      });
    });
    root.querySelector("#ap-import").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      var path = root.querySelector("#ap-path").value.trim();
      if (!uploadB64 && !path) { HT.toast(L("ابتدا فایل APK را انتخاب یا مسیر را وارد کنید", "Choose an APK file or enter a path first"), "warn"); return; }
      var locales = Array.prototype.slice.call(root.querySelectorAll(".ap-loc:checked")).map(function (c) { return c.value; });
      if (scan && !locales.length) { HT.toast(L("حداقل یک locale انتخاب کنید", "Select at least one locale"), "warn"); return; }
      var decode = root.querySelector("#ap-decode").checked;
      await HT.withBusy(b, async function () {
        var body = {
          name: root.querySelector("#ap-name").value.trim() || undefined,
          target_lang: root.querySelector("#ap-tgt").value, profile: root.querySelector("#ap-profile").value,
          locales: locales.length ? locales : ["default"], decode: decode
        };
        if (uploadB64) { body.content_b64 = uploadB64; body.file_name = uploadName; }
        else body.apk_path = path;
        var res = await HT.api("project/import-apk", { body: body });
        m.close();
        HT.toast(L("APK وارد شد: ", "APK imported: ") + HT.num(res.imported.length) + L(" فایل", " file(s)") +
          (res.skipped.length ? " · " + L("ردشده: ", "skipped: ") + HT.num(res.skipped.length) : ""), "ok", 6000);
        if (onDone) onDone(res); else HT.navigate("#/project/" + encodeURIComponent(res.project.id) + "/editor");
      });
    });
  };

  HT.openRestore = function (onDone) {
    var m = HT.openModal({
      title: L("بازیابی از پشتیبان", "Restore from backup"),
      body:
        '<div class="note info mb">' + esc(L("پشتیبان به‌صورت یک پروژه جدید بازیابی می‌شود و پروژه‌های فعلی دست‌نخورده می‌مانند.", "The backup is restored as a new project; existing projects are untouched.")) + "</div>" +
        '<div class="field"><label>' + esc(L("فایل zip پشتیبان", "Backup zip file")) + '</label><input type="file" id="rs-file" accept=".zip" class="input"></div>' +
        '<div class="field mt"><label>' + esc(L("یا مسیر فایل پشتیبان", "Or backup file path")) + '</label><input class="input ltr" id="rs-path" placeholder="C:\\...\\backup.zip"></div>' +
        '<div class="field mt"><label>' + esc(L("نام پروژه جدید (اختیاری)", "New project name (optional)")) + '</label><input class="input" id="rs-name"></div>',
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="rs-go">' + icon("backup", 15) + esc(L("بازیابی", "Restore")) + "</button>"
    });
    var root = m.root;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#rs-go").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      var file = (root.querySelector("#rs-file").files || [])[0];
      var path = root.querySelector("#rs-path").value.trim();
      if (!file && !path) { HT.toast(L("فایل پشتیبان را انتخاب کنید", "Choose a backup file"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var body = { new_name: root.querySelector("#rs-name").value.trim() || undefined };
        if (file) { body.content_b64 = await HT.readFileB64(file); body.name = file.name; }
        else body.path = path;
        var res = await HT.api("project/restore", { body: body });
        m.close();
        HT.toast(L("پروژه بازیابی شد: ", "Restored: ") + res.name, "ok");
        if (onDone) onDone(res); else HT.navigate("#/project/" + encodeURIComponent(res.id) + "/editor");
      });
    });
  };

  HT.openAddFile = function (project, onDone) {
    var m = HT.openModal({
      title: L("افزودن فایل به پروژه", "Add file to project"),
      body:
        '<div class="field"><label>' + esc(L("فایل", "File")) + '</label><input type="file" id="af-file" class="input"></div>' +
        '<div class="field mt"><label>' + esc(L("یا مسیر فایل روی دیسک", "Or file path on disk")) + '</label><input class="input ltr" id="af-path"></div>' +
        '<div class="field mt"><label>' + esc(L("مسیر نسبی داخل پروژه", "Relative path inside the project")) + '</label><input class="input ltr" id="af-rel" placeholder="dialogue/strings.txt"></div>' +
        '<div class="field mt"><label>' + esc(L("فرمت (اختیاری)", "Format (optional)")) + '</label><select class="select" id="af-fmt"><option value="">' + esc(L("تشخیص از پسوند", "Detect from extension")) + "</option>" +
        ["txt", "csv", "po", "kv", "json", "xml", "renpy", "rpgmaker"].map(function (f) { return '<option value="' + f + '">' + f + "</option>"; }).join("") + "</select></div>",
      foot: '<button type="button" class="btn ghost" data-close2>' + esc(L("انصراف", "Cancel")) + "</button>" +
        '<button type="button" class="btn primary" id="af-go">' + icon("plus", 15) + esc(L("افزودن", "Add")) + "</button>"
    });
    var root = m.root;
    root.querySelector("[data-close2]").addEventListener("click", m.close);
    root.querySelector("#af-go").addEventListener("click", async function (e) {
      var b = e.currentTarget;
      var file = (root.querySelector("#af-file").files || [])[0];
      var path = root.querySelector("#af-path").value.trim();
      if (!file && !path) { HT.toast(L("فایل یا مسیر آن را مشخص کنید", "Choose a file or enter its path"), "warn"); return; }
      await HT.withBusy(b, async function () {
        var body = { id: project.id, rel_path: root.querySelector("#af-rel").value.trim() || undefined, format: root.querySelector("#af-fmt").value || undefined };
        if (file) { body.content_b64 = await HT.readFileB64(file); body.name = file.name; if (!body.rel_path) body.rel_path = file.name; }
        else body.path = path;
        await HT.api("project/file/add", { body: body });
        m.close();
        HT.toast(L("فایل اضافه شد", "File added"), "ok");
        if (onDone) onDone(); else HT.reloadPage();
      });
    });
  };
})();
