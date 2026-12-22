/* HomiTranslate Studio - core: state, i18n helpers, API client, shell, router, jobs, modals */
(function () {
  "use strict";

  var HT = window.HT = { pages: {}, tabs: {} };
  var S = HT.state = {
    token: (document.querySelector('meta[name="ht-token"]') || {}).content || "",
    theme: localStorage.getItem("ht-theme") || "dark",
    lang: localStorage.getItem("ht-lang") || "fa",
    boot: null, cfg: null, providers: [], profiles: [], langs: {}, tools: {},
    projects: [], project: null, projectId: null,
    jobs: [], activeJobId: null, jobTimer: null, lastFinished: null,
    route: { page: "dashboard" },
    editor: null, pendingLineId: null, lastPatch: null, lastApply: null
  };

  // ------------------------------------------------------------------ tiny helpers
  HT.L = function (fa, en) { return S.lang === "fa" ? fa : en; };
  HT.esc = function (v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };
  var esc = HT.esc;
  HT.attr = esc;
  HT.num = function (n) {
    var v = Number(n || 0);
    try { return v.toLocaleString(S.lang === "fa" ? "fa-IR" : "en-US"); } catch (e) { return String(v); }
  };
  HT.pct = function (done, total) { return total ? Math.round(1000 * done / total) / 10 : 0; };
  HT.fmtDate = function (ts) {
    if (!ts) return "-";
    var d = new Date(ts * 1000);
    try { return d.toLocaleString(S.lang === "fa" ? "fa-IR" : "en-US", { dateStyle: "short", timeStyle: "short" }); }
    catch (e) { return d.toLocaleString(); }
  };
  HT.dirOf = function (text) {
    return /[\u0590-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/.test(String(text || "")) ? "rtl" : "ltr";
  };
  HT.debounce = function (fn, ms) {
    var t = null;
    return function () {
      var args = arguments, self = this;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(self, args); }, ms || 200);
    };
  };
  HT.sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

  // ------------------------------------------------------------------ icons (inline SVG, no external assets)
  var ICONS = {
    dashboard: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    book: '<path d="M2 4h7a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H2z"/><path d="M22 4h-7a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h8z"/>',
    glossary: '<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h10"/><circle cx="19" cy="18" r="2"/>',
    qa: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>',
    persian: '<path d="M4 7V4h16v3"/><path d="M9 20h6"/><path d="M12 4v16"/>',
    fonts: '<path d="M4 20l6-16h2l6 16"/><path d="M7 14h8"/>',
    ocr: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="10.5" r="1.5"/><path d="M21 15l-5-5L5 19"/>',
    patch: '<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>',
    providers: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    tools: '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>',
    help: '<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2.2-3 4"/><circle cx="12" cy="17.5" r=".6" fill="currentColor"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    upload: '<path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 20h16"/>',
    download: '<path d="M12 4v12"/><path d="M7 11l5 5 5-5"/><path d="M4 20h16"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 3v6h-6"/>',
    trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M6 6l1 14h10l1-14"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
    play: '<path d="M7 4l13 8-13 8z"/>',
    pause: '<path d="M8 5v14M16 5v14"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="1.5"/>',
    save: '<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v6h8V3"/><path d="M8 21v-7h8v7"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    chevronLeft: '<path d="M15 6l-6 6 6 6"/>',
    chevronRight: '<path d="M9 6l6 6-6 6"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15 15 0 0 1 0 20 15 15 0 0 1 0-20z"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v5"/><circle cx="12" cy="18" r=".6" fill="currentColor"/>',
    check: '<path d="M4 12l5 5L20 6"/>',
    file: '<path d="M6 2h8l4 4v16H6z"/><path d="M14 2v4h4"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3h.1a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9v.1a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    archive: '<rect x="3" y="4" width="18" height="4" rx="1"/><path d="M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8"/><path d="M10 12h4"/>',
    duplicate: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
    backup: '<path d="M4 4h16v16H4z"/><path d="M8 4v6h8V4"/><path d="M8 20v-6h8v6"/>',
    wand: '<path d="M15 4V2M15 10V8M11 6H9M21 6h-2M18.4 3.4l-1.4 1.4M18.4 8.6l-1.4-1.4M11.6 3.4L13 4.8M11.6 8.6L13 7.2"/><path d="M3 21l10-10"/>',
    arrowLeft: '<path d="M19 12H5"/><path d="M11 6l-6 6 6 6"/>',
    arrowRight: '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
    external: '<path d="M14 4h6v6"/><path d="M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    info: '<circle cx="12" cy="12" r="10"/><path d="M12 11v6"/><circle cx="12" cy="7.5" r=".6" fill="currentColor"/>',
    eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>'
  };
  HT.icon = function (name, size) {
    var p = ICONS[name] || ICONS.info;
    return '<svg viewBox="0 0 24 24" width="' + (size || 18) + '" height="' + (size || 18) +
      '" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + p + "</svg>";
  };
  var icon = HT.icon;

  // ------------------------------------------------------------------ API client
  HT.api = async function (path, opts) {
    opts = opts || {};
    var method = opts.method || (opts.body !== undefined ? "POST" : "GET");
    var url = "/api/studio/" + path;
    if (opts.query) {
      var qs = new URLSearchParams();
      Object.keys(opts.query).forEach(function (k) {
        var v = opts.query[k];
        if (v !== undefined && v !== null && v !== "") qs.set(k, v);
      });
      var s = qs.toString();
      if (s) url += "?" + s;
    }
    var headers = { "X-HT-Token": S.token };
    var body;
    if (opts.body !== undefined) {
      headers["X-HT"] = "1";
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(opts.body);
    }
    var res;
    try {
      res = await fetch(url, { method: method, headers: headers, body: body, cache: "no-store" });
    } catch (e) {
      throw new Error(HT.L("ارتباط با سرور محلی برقرار نشد. مطمئن شوید HomiTranslate Studio هنوز در حال اجراست.",
        "Could not reach the local server. Make sure HomiTranslate Studio is still running."));
    }
    var data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      var msg = (data && data.error) || ("HTTP " + res.status);
      var err = new Error(msg);
      err.status = res.status;
      throw err;
    }
    return data;
  };

  // ------------------------------------------------------------------ toast / modal / confirm
  HT.toast = function (msg, kind, ms) {
    kind = kind || "info";
    var root = document.getElementById("toast-root");
    var el = document.createElement("div");
    el.className = "toast " + kind;
    var ic = kind === "ok" ? "check" : kind === "error" ? "alert" : kind === "warn" ? "alert" : "info";
    el.innerHTML = '<span class="ico">' + icon(ic, 17) + '</span><div class="msg">' + esc(msg) +
      '</div><button type="button" aria-label="close">' + icon("x", 14) + "</button>";
    var remove = function () { if (el.parentNode) el.parentNode.removeChild(el); };
    el.querySelector("button").addEventListener("click", remove);
    root.appendChild(el);
    setTimeout(remove, ms || (kind === "error" ? 8000 : 4200));
  };

  HT.openModal = function (opts) {
    var root = document.getElementById("modal-root");
    var backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    var cls = "modal" + (opts.wide ? " wide" : "") + (opts.narrow ? " narrow" : "");
    backdrop.innerHTML = '<div class="' + cls + '" role="dialog" aria-modal="true">' +
      '<div class="modal-head"><h2>' + esc(opts.title || "") + '</h2>' +
      '<button type="button" class="icon-btn" data-close aria-label="close">' + icon("x", 16) + "</button></div>" +
      '<div class="modal-body">' + (opts.body || "") + "</div>" +
      (opts.foot ? '<div class="modal-foot">' + opts.foot + "</div>" : "") + "</div>";
    var modal = backdrop.querySelector(".modal");
    var closed = false;
    function close() {
      if (closed) return;
      closed = true;
      document.removeEventListener("keydown", onKey);
      if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
      if (opts.onClose) opts.onClose();
    }
    function onKey(e) { if (e.key === "Escape") close(); }
    document.addEventListener("keydown", onKey);
    backdrop.addEventListener("mousedown", function (e) { if (e.target === backdrop) close(); });
    modal.querySelector("[data-close]").addEventListener("click", close);
    root.appendChild(backdrop);
    var focusEl = modal.querySelector("[autofocus]") || modal.querySelector("input:not([type=checkbox]):not([type=radio]), select, textarea");
    if (focusEl) setTimeout(function () { try { focusEl.focus(); } catch (e) { } }, 30);
    var handle = { root: modal, backdrop: backdrop, close: close };
    if (opts.onMount) opts.onMount(modal, handle);
    return handle;
  };

  HT.confirm = function (title, message, opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var done = false;
      var m = HT.openModal({
        title: title, narrow: true,
        body: '<p class="muted" style="line-height:1.8">' + esc(message) + "</p>",
        foot: '<button type="button" class="btn ghost" data-no>' + esc(opts.cancelLabel || HT.L("انصراف", "Cancel")) + "</button>" +
          '<button type="button" class="btn ' + (opts.danger ? "danger" : "primary") + '" data-yes>' +
          esc(opts.okLabel || HT.L("تأیید", "Confirm")) + "</button>",
        onClose: function () { if (!done) resolve(false); }
      });
      m.root.querySelector("[data-no]").addEventListener("click", function () { m.close(); });
      m.root.querySelector("[data-yes]").addEventListener("click", function () { done = true; m.close(); resolve(true); });
    });
  };

  HT.setBusy = function (btn, busy, label) {
    if (!btn) return;
    if (busy) {
      if (!btn.dataset.orig) btn.dataset.orig = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner sm"></span>' + (label ? "<span>" + esc(label) + "</span>" : "");
    } else {
      btn.disabled = false;
      if (btn.dataset.orig) { btn.innerHTML = btn.dataset.orig; delete btn.dataset.orig; }
    }
  };
  HT.withBusy = async function (btn, fn, label) {
    HT.setBusy(btn, true, label);
    try { return await fn(); }
    catch (e) { HT.toast(e.message || String(e), "error"); return undefined; }
    finally { HT.setBusy(btn, false); }
  };

  // ------------------------------------------------------------------ files / clipboard
  HT.readFileB64 = function (file) {
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onload = function () {
        var s = String(r.result || "");
        var i = s.indexOf(",");
        resolve(i >= 0 ? s.slice(i + 1) : s);
      };
      r.onerror = function () { reject(new Error(HT.L("خواندن فایل ناموفق بود: ", "Could not read file: ") + file.name)); };
      r.readAsDataURL(file);
    });
  };
  HT.pickFiles = function (accept, multiple) {
    return new Promise(function (resolve) {
      var inp = document.createElement("input");
      inp.type = "file";
      if (accept) inp.accept = accept;
      inp.multiple = !!multiple;
      inp.style.display = "none";
      document.body.appendChild(inp);
      inp.addEventListener("change", function () {
        var files = Array.prototype.slice.call(inp.files || []);
        document.body.removeChild(inp);
        resolve(files);
      });
      inp.click();
    });
  };
  HT.copy = async function (text) {
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); }
      else {
        var ta = document.createElement("textarea");
        ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
        document.body.appendChild(ta); ta.select(); document.execCommand("copy"); document.body.removeChild(ta);
      }
      HT.toast(HT.L("کپی شد", "Copied"), "ok", 1800);
    } catch (e) { HT.toast(HT.L("کپی ناموفق بود", "Copy failed"), "error"); }
  };

  // ------------------------------------------------------------------ labels
  HT.profileLabel = function (id) {
    var p = (S.profiles || []).filter(function (x) { return x.id === id; })[0];
    if (!p) return id || "";
    return S.lang === "fa" ? (p.name_fa || p.name_en) : (p.name_en || p.name_fa);
  };
  HT.profileDesc = function (id) {
    var p = (S.profiles || []).filter(function (x) { return x.id === id; })[0];
    if (!p) return "";
    return S.lang === "fa" ? (p.description_fa || p.description_en) : (p.description_en || p.description_fa);
  };
  HT.providerLabel = function (id) {
    var p = (S.providers || []).filter(function (x) { return x.id === id; })[0];
    return p ? p.name : (id || "");
  };
  HT.langLabel = function (code) {
    if (code === "auto") return HT.L("تشخیص خودکار", "Auto detect");
    var v = (S.langs || {})[code];
    if (!v) return code || "";
    return S.lang === "fa" ? (v[1] || v[0]) : v[0];
  };
  HT.statusLabel = function (s) {
    var map = {
      pending: HT.L("در انتظار", "Pending"), done: HT.L("ترجمه‌شده", "Translated"),
      edited: HT.L("ویرایش‌شده", "Edited"), review: HT.L("نیاز به بازبینی", "Needs review"),
      approved: HT.L("تأییدشده", "Approved"), skip: HT.L("ردشده", "Skipped"),
      flagged: HT.L("علامت‌خورده", "Flagged"), failed: HT.L("ناموفق", "Failed")
    };
    return map[s] || s;
  };
  HT.statusChip = function (s) {
    var cls = { done: "info", edited: "accent", review: "warn", approved: "ok", flagged: "bad", failed: "bad", skip: "", pending: "" }[s] || "";
    return '<span class="chip ' + cls + '">' + esc(HT.statusLabel(s)) + "</span>";
  };
  HT.sevChip = function (sev) {
    return '<span class="badge-sev ' + esc(sev) + '">' + esc(sev) + "</span>";
  };
  HT.langOptions = function (selected, includeAuto) {
    var out = "";
    if (includeAuto) out += '<option value="auto"' + (selected === "auto" ? " selected" : "") + ">" + esc(HT.L("تشخیص خودکار", "Auto detect")) + "</option>";
    Object.keys(S.langs || {}).forEach(function (code) {
      var v = S.langs[code];
      var label = (S.lang === "fa" ? (v[1] || v[0]) : v[0]) + " (" + code + ")";
      out += '<option value="' + esc(code) + '"' + (selected === code ? " selected" : "") + ">" + esc(label) + "</option>";
    });
    return out;
  };
  HT.profileOptions = function (selected) {
    return (S.profiles || []).map(function (p) {
      return '<option value="' + esc(p.id) + '"' + (selected === p.id ? " selected" : "") + ">" +
        esc(S.lang === "fa" ? (p.name_fa || p.name_en) : (p.name_en || p.name_fa)) + "</option>";
    }).join("");
  };
  HT.providerOptions = function (selected, opts) {
    opts = opts || {};
    return (S.providers || []).filter(function (p) { return !opts.noManual || !p.manual; }).map(function (p) {
      return '<option value="' + esc(p.id) + '"' + (selected === p.id ? " selected" : "") + ">" + esc(p.name) + "</option>";
    }).join("");
  };
  HT.progressBar = function (pct, thin) {
    var p = Math.max(0, Math.min(100, Number(pct) || 0));
    return '<div class="progress' + (thin ? " thin" : "") + '"><span style="width:' + p + '%"></span></div>';
  };

  // ------------------------------------------------------------------ shell: sidebar / topbar
  var NAV = [
    { group: "workspace", items: [
      { id: "dashboard", hash: "#/dashboard", icon: "dashboard", fa: "داشبورد", en: "Dashboard" },
      { id: "projects", hash: "#/projects", icon: "folder", fa: "پروژه‌ها", en: "Projects" }
    ] },
    { group: "project", items: [
      { id: "editor", hash: "editor", icon: "edit", fa: "ویرایشگر ترجمه", en: "Translation editor" },
      { id: "tm", hash: "tm", icon: "book", fa: "حافظه ترجمه", en: "Translation memory" },
      { id: "glossary", hash: "glossary", icon: "glossary", fa: "واژه‌نامه", en: "Glossary" },
      { id: "qa", hash: "qa", icon: "qa", fa: "مرکز کیفیت (QA)", en: "QA center" },
      { id: "manual", hash: "manual", icon: "wand", fa: "بسته‌های دستی", en: "Manual packets" },
      { id: "export", hash: "export", icon: "patch", fa: "خروجی و پچ", en: "Export & patch" },
      { id: "info", hash: "info", icon: "settings", fa: "اطلاعات پروژه", en: "Project info" }
    ] },
    { group: "tools", items: [
      { id: "persian", hash: "#/persian", icon: "persian", fa: "فارسی و RTL", en: "Persian & RTL" },
      { id: "fonts", hash: "#/fonts", icon: "fonts", fa: "استودیوی فونت", en: "Font studio" },
      { id: "ocr", hash: "#/ocr", icon: "ocr", fa: "استودیوی OCR", en: "OCR studio" },
      { id: "patch", hash: "#/patch", icon: "patch", fa: "ابزار پچ", en: "Patch tools" }
    ] },
    { group: "system", items: [
      { id: "providers", hash: "#/providers", icon: "providers", fa: "ارائه‌دهنده‌ها و تنظیمات", en: "Providers & settings" },
      { id: "tools", hash: "#/tools", icon: "tools", fa: "وضعیت ابزارها", en: "Tools status" },
      { id: "help", hash: "#/help", icon: "help", fa: "راهنما", en: "Help" }
    ] }
  ];

  function renderSidebar() {
    var el = document.getElementById("sidebar");
    var route = S.route || {};
    var html = '<div class="brand"><div class="brand-mark">H</div><div><div class="brand-name">HomiTranslate <span style="color:var(--accent-2)">Studio</span></div>' +
      '<div class="brand-sub">' + esc(HT.L("ترجمه بازی، آفلاین و خصوصی", "Game localization, offline & private")) + "</div></div></div>";
    NAV.forEach(function (g) {
      if (g.group === "project" && !S.projectId) return;
      html += '<div class="nav-group"><div class="nav-title">' +
        esc(g.group === "workspace" ? HT.L("فضای کاری", "Workspace") : g.group === "project" ? HT.L("پروژه فعلی", "Current project") :
          g.group === "tools" ? HT.L("ابزارهای استودیو", "Studio tools") : HT.L("سیستم", "System")) + "</div>";
      g.items.forEach(function (it) {
        var hash = g.group === "project" ? "#/project/" + encodeURIComponent(S.projectId) + "/" + it.hash : it.hash;
        var active = route.page === it.id && (g.group !== "project" || route.tab === it.hash);
        if (g.group === "project" && route.page === "project" && route.tab === it.hash) active = true;
        html += '<button type="button" class="nav-item' + (active ? " active" : "") + '" data-nav="' + esc(hash) + '">' +
          icon(it.icon, 18) + "<span>" + esc(HT.L(it.fa, it.en)) + "</span></button>";
      });
      html += "</div>";
    });
    html += '<div class="sidebar-foot"><div class="ws" title="' + esc((S.boot && S.boot.workspace) || "") + '">' +
      esc((S.boot && S.boot.workspace) || "") + '</div><div>v' + esc((S.boot && S.boot.version) || "") + " · " +
      esc(HT.L("بدون تلمتری", "No telemetry")) + '</div><div><a href="https://amirhomayoun.ir/" target="_blank" rel="noopener" style="color:inherit">' +
      esc(HT.L("ساخته امیر همایون", "By Amir Homayoun")) + "</a></div></div>";
    el.innerHTML = html;
    el.querySelectorAll("[data-nav]").forEach(function (b) {
      b.addEventListener("click", function () { HT.navigate(b.getAttribute("data-nav")); closeSidebar(); });
    });
  }

  function renderTopbar() {
    var el = document.getElementById("topbar");
    var r = S.route || {};
    var titles = {
      dashboard: [HT.L("داشبورد", "Dashboard"), HT.L("نمای کلی پروژه‌ها، کارها و ابزارها", "Overview of projects, jobs and tools")],
      projects: [HT.L("پروژه‌ها", "Projects"), HT.L("ایجاد، ورود و مدیریت پروژه‌های ترجمه", "Create, import and manage localization projects")],
      project: [(S.project && S.project.name) || HT.L("پروژه", "Project"), HT.L("فضای کاری پروژه", "Project workspace")],
      persian: [HT.L("فارسی و RTL", "Persian & RTL"), HT.L("بررسی متن، نویسه‌ها و جهت‌نمایی", "Text, character and direction checks")],
      fonts: [HT.L("استودیوی فونت", "Font studio"), HT.L("پوشش حروف فارسی و مجوز جاسازی فونت", "Persian glyph coverage and font embedding license")],
      ocr: [HT.L("استودیوی OCR", "OCR studio"), HT.L("استخراج متن از تصاویر با Tesseract (اختیاری)", "Extract text from images with Tesseract (optional)")],
      patch: [HT.L("ابزار پچ", "Patch tools"), HT.L("بازرسی، اعمال و بازگردانی پچ‌های امن", "Inspect, apply and roll back safe patches")],
      providers: [HT.L("ارائه‌دهنده‌ها و تنظیمات", "Providers & settings"), HT.L("مدل محلی، سرویس سازگار OpenAI و ترجیحات", "Local model, OpenAI-compatible service and preferences")],
      tools: [HT.L("وضعیت ابزارها", "Tools status"), HT.L("ابزارهای خارجی اختیاری هرگز به‌صورت خودکار نصب نمی‌شوند", "Optional external tools are never installed automatically")],
      help: [HT.L("راهنما", "Help"), HT.L("شروع سریع، وضعیت واقعی قابلیت‌ها و نکات امنیتی", "Quick start, honest feature status and security notes")]
    };
    var t = titles[r.page] || [HT.L("HomiTranslate Studio", "HomiTranslate Studio"), ""];
    el.innerHTML = '<button type="button" class="icon-btn menu-btn" id="menu-btn" aria-label="menu">' + icon("menu", 18) + "</button>" +
      '<div class="grow" style="min-width:0"><div class="topbar-title">' + esc(t[0]) + '</div><div class="topbar-sub">' + esc(t[1]) + "</div></div>" +
      '<div class="topbar-actions">' +
      '<button type="button" class="icon-btn" id="tb-refresh" title="' + esc(HT.L("بارگذاری مجدد", "Reload")) + '">' + icon("refresh", 17) + "</button>" +
      '<button type="button" class="btn ghost sm" id="tb-lang" title="' + esc(HT.L("تغییر زبان رابط", "Switch UI language")) + '">' + icon("globe", 15) +
      "<span>" + (S.lang === "fa" ? "EN" : "فا") + "</span></button>" +
      '<button type="button" class="icon-btn" id="tb-theme" title="' + esc(HT.L("تغییر پوسته", "Toggle theme")) + '">' +
      icon(S.theme === "dark" ? "sun" : "moon", 17) + "</button></div>";
    el.querySelector("#tb-refresh").addEventListener("click", function () { HT.reloadPage(); });
    el.querySelector("#tb-lang").addEventListener("click", function () { HT.setLang(S.lang === "fa" ? "en" : "fa"); });
    el.querySelector("#tb-theme").addEventListener("click", function () { HT.setTheme(S.theme === "dark" ? "light" : "dark"); });
    el.querySelector("#menu-btn").addEventListener("click", function () {
      document.getElementById("sidebar").classList.toggle("open");
      document.getElementById("sidebar-scrim").classList.toggle("show");
    });
  }
  function closeSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-scrim").classList.remove("show");
  }
  HT.setTheme = function (theme) {
    S.theme = theme;
    localStorage.setItem("ht-theme", theme);
    document.documentElement.setAttribute("data-theme", theme);
    renderTopbar();
  };
  HT.setLang = function (lang) {
    S.lang = lang;
    localStorage.setItem("ht-lang", lang);
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("dir", lang === "fa" ? "rtl" : "ltr");
    renderSidebar(); renderTopbar(); HT.reloadPage();
  };

  // ------------------------------------------------------------------ router
  HT.parseHash = function () {
    var h = (location.hash || "#/dashboard").replace(/^#\/?/, "");
    var parts = h.split("/").filter(Boolean).map(function (x) { try { return decodeURIComponent(x); } catch (e) { return x; } });
    if (!parts.length) return { page: "dashboard" };
    if (parts[0] === "project" && parts[1]) return { page: "project", id: parts[1], tab: parts[2] || "editor" };
    var known = ["dashboard", "projects", "persian", "fonts", "ocr", "patch", "providers", "tools", "help"];
    if (known.indexOf(parts[0]) >= 0) return { page: parts[0] };
    return { page: "dashboard" };
  };
  HT.navigate = function (hash) {
    if (location.hash === hash) { HT.reloadPage(); return; }
    location.hash = hash;
  };
  HT.reloadPage = async function () {
    await HT.render();
  };
  HT.render = async function () {
    var route = HT.parseHash();
    S.route = route;
    if (route.page !== "project") {
      if (S.projectId) { S.projectId = null; S.project = null; }
    } else {
      S.projectId = route.id;
    }
    renderSidebar();
    renderTopbar();
    var view = document.getElementById("view");
    view.innerHTML = '<div class="loading"><span class="spinner"></span></div>';
    var fn = HT.pages[route.page] || HT.pages.dashboard;
    try {
      await fn(view, route);
    } catch (e) {
      view.innerHTML = '<div class="card"><div class="card-title">' + icon("alert", 18) + esc(HT.L("خطا در بارگذاری صفحه", "Could not load this page")) + "</div>" +
        '<div class="note bad">' + esc(e.message || String(e)) + "</div>" +
        '<div class="mt"><button type="button" class="btn" id="page-retry">' + icon("refresh", 15) + esc(HT.L("تلاش دوباره", "Retry")) + "</button></div></div>";
      var b = view.querySelector("#page-retry");
      if (b) b.addEventListener("click", function () { HT.reloadPage(); });
    }
    renderSidebar();
  };

  // ------------------------------------------------------------------ jobs
  function jobStateLabel(st) {
    var map = {
      queued: HT.L("در صف", "Queued"), running: HT.L("در حال اجرا", "Running"), paused: HT.L("متوقف موقت", "Paused"),
      stopping: HT.L("در حال لغو", "Stopping"), done: HT.L("تمام شد", "Done"), error: HT.L("خطا", "Error"), stopped: HT.L("لغو شد", "Stopped")
    };
    return map[st] || st;
  }
  HT.jobStateLabel = jobStateLabel;

  function renderJobbar() {
    var bar = document.getElementById("jobbar");
    var active = S.jobs.filter(function (j) { return ["queued", "running", "paused", "stopping"].indexOf(j.state) >= 0; });
    var job = active[0] || null;
    if (!job) {
      if (S.lastFinished && (Date.now() - S.lastFinished.at) < 4500) job = S.lastFinished.job;
      else { bar.hidden = true; bar.innerHTML = ""; return; }
    }
    bar.hidden = false;
    var pct = job.total ? Math.round(1000 * job.done / job.total) / 10 : (job.state === "done" ? 100 : 0);
    var isActive = ["queued", "running", "paused", "stopping"].indexOf(job.state) >= 0;
    var sub = (job.msg ? job.msg + " · " : "") + jobStateLabel(job.state) +
      (job.total ? " · " + HT.num(job.done) + "/" + HT.num(job.total) : "") +
      (job.flagged ? " · " + HT.L("علامت‌خورده", "flagged") + ": " + HT.num(job.flagged) : "");
    if (job.error) sub = job.error;
    bar.innerHTML = '<div class="info"><div class="title">' + esc(job.title || job.kind) + '</div><div class="sub">' + esc(sub) + "</div></div>" +
      '<div class="progress"><span style="width:' + Math.max(0, Math.min(100, pct)) + '%"></span></div>' +
      '<div class="pct">' + HT.num(pct) + "%</div>" +
      (isActive ? (
        (job.state === "paused"
          ? '<button type="button" class="btn sm" data-job="resume" title="' + esc(HT.L("ادامه", "Resume")) + '">' + icon("play", 14) + "</button>"
          : '<button type="button" class="btn sm" data-job="pause" title="' + esc(HT.L("توقف موقت", "Pause")) + '"' + (job.state === "running" ? "" : " disabled") + ">" + icon("pause", 14) + "</button>") +
        '<button type="button" class="btn sm danger" data-job="stop" title="' + esc(HT.L("لغو", "Cancel")) + '">' + icon("stop", 14) + "</button>"
      ) : '<button type="button" class="icon-btn" data-job="dismiss" title="' + esc(HT.L("بستن", "Dismiss")) + '">' + icon("x", 15) + "</button>");
    bar.querySelectorAll("[data-job]").forEach(function (b) {
      b.addEventListener("click", async function () {
        var act = b.getAttribute("data-job");
        if (act === "dismiss") { S.lastFinished = null; bar.hidden = true; return; }
        try {
          var res = await HT.api("jobs/" + act, { body: { id: job.id } });
          if (res.job) {
            var i = S.jobs.findIndex(function (j) { return j.id === res.job.id; });
            if (i >= 0) S.jobs[i] = res.job; else S.jobs.unshift(res.job);
            renderJobbar();
          }
        } catch (e) { HT.toast(e.message, "error"); }
      });
    });
  }

  HT.pollJobs = async function () {
    try {
      var res = await HT.api("jobs");
      var prev = {};
      S.jobs.forEach(function (j) { prev[j.id] = j.state; });
      S.jobs = res.jobs || [];
      var finished = null;
      S.jobs.forEach(function (j) {
        if (prev[j.id] && ["queued", "running", "paused", "stopping"].indexOf(prev[j.id]) >= 0 &&
          ["done", "error", "stopped"].indexOf(j.state) >= 0) finished = j;
      });
      if (finished) {
        S.lastFinished = { job: finished, at: Date.now() };
        if (finished.state === "done") HT.toast(HT.L("کار تمام شد: ", "Job finished: ") + finished.title, "ok");
        else if (finished.state === "error") HT.toast(HT.L("کار با خطا متوقف شد: ", "Job failed: ") + (finished.error || finished.title), "error", 9000);
        else HT.toast(HT.L("کار لغو شد: ", "Job cancelled: ") + finished.title, "warn");
        if (S.route.page === "project" || S.route.page === "dashboard" || S.route.page === "projects") {
          setTimeout(function () { HT.reloadPage(); }, 150);
        }
      }
      renderJobbar();
      var active = S.jobs.some(function (j) { return ["queued", "running", "paused", "stopping"].indexOf(j.state) >= 0; });
      if (!active) {
        clearInterval(S.jobTimer); S.jobTimer = null;
        if (S.lastFinished) setTimeout(function () { if (S.lastFinished && !S.jobTimer) { S.lastFinished = null; renderJobbar(); } }, 5000);
      }
    } catch (e) { /* keep polling silent */ }
  };
  HT.startJobPolling = function () {
    if (S.jobTimer) return;
    S.jobTimer = setInterval(HT.pollJobs, 1100);
    HT.pollJobs();
  };
  HT.watchJob = function (job) {
    if (job) {
      var i = S.jobs.findIndex(function (j) { return j.id === job.id; });
      if (i >= 0) S.jobs[i] = job; else S.jobs.unshift(job);
      S.activeJobId = job.id;
      renderJobbar();
    }
    HT.startJobPolling();
  };

  // ------------------------------------------------------------------ project meta refresh (no full re-render)
  HT.refreshProjectMeta = async function () {
    if (!S.projectId) return null;
    try {
      var p = await HT.api("project", { query: { id: S.projectId } });
      S.project = p;
      HT.applyCounts(p.counts || {});
      return p;
    } catch (e) { return null; }
  };

  // ------------------------------------------------------------------ boot
  HT.refreshBoot = async function () {
    var boot = await HT.api("bootstrap");
    S.boot = boot;
    S.cfg = boot.config;
    S.providers = boot.providers || [];
    S.profiles = boot.profiles || [];
    S.langs = boot.langs || {};
    S.tools = boot.tools || {};
    S.projects = boot.projects || [];
    S.jobs = boot.jobs || [];
    return boot;
  };

  HT.init = async function () {
    if (!localStorage.getItem("ht-theme") && S.cfg) { /* set after boot */ }
    document.documentElement.setAttribute("data-theme", S.theme);
    document.documentElement.setAttribute("lang", S.lang);
    document.documentElement.setAttribute("dir", S.lang === "fa" ? "rtl" : "ltr");
    document.getElementById("sidebar-scrim").addEventListener("click", closeSidebar);
    window.addEventListener("hashchange", function () { HT.render(); });
    try {
      var boot = await HT.refreshBoot();
      if (!localStorage.getItem("ht-theme") && boot.config && boot.config.studio && boot.config.studio.theme) {
        S.theme = boot.config.studio.theme;
        document.documentElement.setAttribute("data-theme", S.theme);
      }
      if (!localStorage.getItem("ht-lang") && boot.config && boot.config.studio && boot.config.studio.ui_lang) {
        S.lang = boot.config.studio.ui_lang;
        document.documentElement.setAttribute("lang", S.lang);
        document.documentElement.setAttribute("dir", S.lang === "fa" ? "rtl" : "ltr");
      }
      if (boot.active && boot.active.length) HT.startJobPolling();
      await HT.render();
    } catch (e) {
      document.getElementById("view").innerHTML = '<div class="card"><div class="card-title">' + icon("alert", 18) +
        esc(HT.L("راه‌اندازی ناموفق بود", "Startup failed")) + '</div><div class="note bad">' + esc(e.message || String(e)) + "</div></div>";
    }
  };
})();
