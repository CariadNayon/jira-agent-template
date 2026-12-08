/* Jira-Agent: Anpassung der Databricks-Chat-UI (e2e-chatbot-app-next), eingefügt von jira_agent/web.py.
   - blendet Seitenleiste (Chatverlauf) und die Hinweise "Ephemeral"/"Feedback disabled" aus
   - Kopfzeile: links der Agent name, rechts "Guide", "New Chat" und das Zahnrad
   - Banner "Connect Jira", solange kein Jira-Token gesetzt ist
   - Dateien anhängen (Büroklammer, Strg+V, Drag & Drop) -> /jira/api/upload, Verweis "[Datei: name]" im Text
   - Skill-Vorschläge beim Tippen von "/" (aus /jira/api/skills)
   - Bestätigungs-Button für "ja <CODE>"
   Die UI wird beim App-Start geklont; falls sich ihr Markup ändert, erscheinen die Buttons fest oben rechts. */
(function () {
  if (window.__jiraUi) return;
  window.__jiraUi = true;

  var agentName = "Jira Agent";
  var appVersion = String(window.__jiraAppVersion || "");

  /* ---------- Stil ---------- */
  var themeLink = document.createElement("link");
  themeLink.rel = "stylesheet"; themeLink.href = "/jira/static/theme.css";
  document.head.appendChild(themeLink);
  var style = document.createElement("style");
  style.textContent = [
    /* Seitenleiste (Desktop inkl. Platzhalter, mobil als Sheet) und mobiler Toggle ausblenden */
    '.peer:has([data-sidebar="sidebar"]){display:none!important}',
    '[data-sidebar="sidebar"][data-mobile="true"]{display:none!important}',
    'header [data-testid="sidebar-toggle-button"]{display:none!important}',
    /* Hinweise "Ephemeral" und "Feedback disabled" */
    'header a[href*="agent-framework/chat-app"]{display:none!important}',
    /* Neuer-Chat-Button der Vorlage auch am Desktop zeigen */
    'header .ml-auto > button.md\\:hidden{display:inline-flex!important;order:2;margin-left:0!important}',
    /* Inhalt ohne Seitenleiste links etwas einrücken */
    '@media (min-width:768px){main > div.md\\:mr-2{margin-left:.5rem}}',
    '#jira-agent-brand{display:inline-flex;align-items:baseline;gap:7px;min-width:0;max-width:45vw}',
    '#jira-agent-title{font-size:16px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}',
    '#jira-app-version{font-size:11px;font-weight:400;opacity:.65;white-space:nowrap;flex-shrink:0;font-variant-numeric:tabular-nums}',
    '#jira-app-version[hidden]{display:none}',
    '.jira-hdr-btn{height:32px;display:inline-flex;align-items:center;gap:6px;padding:0 10px;border-radius:8px;cursor:pointer;' +
      'border:1px solid rgba(128,128,128,.35);background:transparent;color:inherit;font-size:13px}',
    '.jira-hdr-btn:hover{background:rgba(128,128,128,.12)}',
    '#jira-guide-btn{order:1}#jira-log-btn{order:2}#jira-gear{order:3;padding:0 8px}#jira-theme-btn{order:4;padding:0 8px}',
    '.jira-hdr-btn[hidden]{display:none}',
    '.jira-hdr-btn.jira-warn{order:0;background:var(--background-warning);border-color:var(--border-warning);color:var(--foreground-warning)}',
    '.jira-hdr-btn.jira-warn:hover{background:var(--border-warning)}',
    '.jira-fixed{position:fixed;top:10px;z-index:2147483000;background:var(--background);box-shadow:0 1px 4px rgba(0,0,0,.15)}',
    '#jira-theme-btn.jira-fixed{right:14px}#jira-gear.jira-fixed{right:60px}#jira-guide-btn.jira-fixed{right:106px}#jira-log-btn.jira-fixed{right:196px}#jira-azure-pill.jira-fixed{right:456px}#jira-jira-pill.jira-fixed{right:606px}',
    '#jira-overlay{position:fixed;inset:0;z-index:2147483001;    background:var(--overlay);display:none;align-items:center;justify-content:center}',
        '#jira-panel{width:min(820px,94vw);height:min(680px,90vh);background:var(--background);border:1px solid var(--border);border-radius:10px;overflow:hidden;box-shadow:0 8px 30px rgba(0,0,0,.25)}',
        '#jira-panel iframe{border:0;width:100%;height:100%}',
    '.jira-confirm-row{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0}',
        '.jira-confirm{margin:0;padding:6px 12px;border-radius:6px;border:0;background:var(--primary);color:var(--primary-foreground);cursor:pointer;font-size:13px}',
        '.jira-confirm:hover{background:var(--primary-hover)}',
    '.jira-confirm.jira-decline{background:transparent;color:inherit;border:1px solid rgba(128,128,128,.5)}',
    '.jira-confirm.jira-decline:hover{background:rgba(128,128,128,.15)}',
    /* Jira-Banner */
    '#jira-banner,#jira-azure{position:fixed;top:64px;left:50%;transform:translateX(-50%);z-index:60;width:min(720px,92vw);box-sizing:border-box;' +
      'display:none;align-items:center;gap:8px;flex-wrap:wrap;padding:10px 12px;border-radius:10px;font-size:13px;' +
      'background:var(--background-warning);color:var(--foreground-warning);border:1px solid var(--border-warning);box-shadow:0 2px 8px rgba(0,0,0,.12)}',
    '#jira-banner{top:var(--jira-top,64px)}',
    '#jira-banner.ok,#jira-azure.ok{background:var(--background-success);color:var(--foreground-success);border-color:var(--border-success)}',
    '#jira-azure b{margin-right:4px}',
    '#jira-azure button{padding:6px 12px;border-radius:6px;border:0;background:var(--primary);color:var(--primary-foreground);cursor:pointer;font:inherit}',
    '#jira-azure button:disabled{opacity:.6;cursor:default}',
    '#jira-banner,#jira-azure{padding-right:36px}',
    '#jira-azure button[data-x],#jira-banner button[data-x]{position:absolute;top:8px;right:8px;margin:0;padding:0 6px;background:transparent;color:inherit;font-size:20px;line-height:1;opacity:.6}',
    '#jira-azure button[data-x]:hover,#jira-banner button[data-x]:hover{opacity:1}',
    '#jira-azure.ok button,#jira-azure.ok span{display:none}',
    '#jira-azure .msg{width:100%;font-size:12px}',
    '#jira-azure .msg:empty{display:none}',
    '#jira-banner b{margin-right:4px}',
    '#jira-banner form{display:contents}',
    '#jira-banner input.jira-user{position:absolute;width:1px;height:1px;min-width:0;padding:0;border:0;opacity:0;overflow:hidden}',
    '#jira-banner input{flex:1;min-width:200px;padding:6px 8px;border:1px solid var(--border-warning);border-radius:6px;font:inherit;background:var(--background);color:var(--foreground)}',
    '#jira-banner input[type="checkbox"]{flex:none;min-width:0;width:auto;margin-right:4px;padding:0}',
    '#jira-banner label{font-size:12px;display:flex;align-items:center}',
    '#jira-banner .remember-help{width:100%;font-size:12px}',
    '#jira-banner .remember-help[hidden]{display:none}',
    '#jira-banner.ok input,#jira-banner.ok button,#jira-banner.ok a,#jira-banner.ok label,#jira-banner.ok>span{display:none}',
    '#jira-banner button{padding:6px 12px;border-radius:6px;border:0;background:var(--primary);color:var(--primary-foreground);cursor:pointer;font:inherit}',
    '#jira-banner a{color:inherit;text-decoration:underline;cursor:pointer}',
    '#jira-banner .msg{width:100%;font-size:12px}',
    /* Upload */
    '#jira-attach{width:32px;height:32px;border-radius:999px;border:0;background:transparent;color:inherit;cursor:pointer;' +
      'display:inline-flex;align-items:center;justify-content:center;opacity:.75}',
    '#jira-attach:hover{opacity:1;background:rgba(128,128,128,.15)}',
    '#jira-model{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 10px;border:0;border-radius:999px;' +
      'background:transparent;color:inherit;font:inherit;font-size:13px;cursor:pointer;opacity:.8;white-space:nowrap}',
    '#jira-auto-btn{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 10px;border:0;border-radius:999px;' +
      'background:transparent;color:inherit;font:inherit;font-size:13px;cursor:pointer;opacity:.8;white-space:nowrap}',
    '#jira-auto-btn:hover{opacity:1;background:rgba(128,128,128,.15)}',
    '#jira-auto-btn.on{opacity:1;background:var(--background-warning);color:var(--foreground-warning)}',
    '#jira-model[hidden]{display:none}',
    '#jira-model:hover,#jira-model[aria-expanded="true"]{opacity:1;background:rgba(128,128,128,.15)}',
    '#jira-model svg{transition:transform .15s}',
    '#jira-model[aria-expanded="true"] svg{transform:rotate(180deg)}',
    '#jira-model-menu{position:fixed;z-index:2147483001;min-width:250px;max-height:min(60vh,420px);overflow:auto;padding:6px;' +
      'border-radius:14px;border:1px solid var(--border,rgba(128,128,128,.3));background:var(--popover,#fff);' +
      'color:var(--popover-foreground,#222);box-shadow:0 10px 32px rgba(0,0,0,.16);font-size:13px}',
    '#jira-model-menu[hidden]{display:none}',
    '#jira-model-menu .hd{padding:6px 10px 4px;font-size:11px;letter-spacing:.04em;text-transform:uppercase;opacity:.6}',
    '#jira-model-menu button{display:flex;align-items:center;justify-content:space-between;gap:14px;width:100%;padding:8px 10px;' +
      'border:0;border-radius:9px;background:transparent;color:inherit;font:inherit;text-align:left;cursor:pointer}',
    '#jira-model-menu button:hover,#jira-model-menu button.act{background:var(--accent,rgba(128,128,128,.15))}',
    '#jira-model-menu .tag{font-size:11px;opacity:.6;margin-left:8px}',
    '#jira-model-menu .chk{width:14px;flex:none;opacity:0}',
    '#jira-model-menu button[aria-selected="true"] .chk{opacity:1}',
    '#jira-toast{position:fixed;bottom:110px;left:50%;transform:translateX(-50%);z-index:2147483002;padding:8px 14px;border-radius:8px;' +
      'background:var(--tooltip);color:var(--tooltip-foreground);font-size:13px;display:none;max-width:90vw}',
    'form.jira-drop{outline:2px dashed var(--primary);outline-offset:4px}',
    '#jira-chips{display:flex;flex-wrap:wrap;gap:8px;padding:10px 12px 0}',
    '#jira-chips .chip{display:flex;align-items:center;gap:8px;max-width:240px;padding:4px 6px 4px 4px;border-radius:10px;' +
      'background:rgba(128,128,128,.12);font-size:12px}',
    '#jira-chips .chip img{width:40px;height:40px;object-fit:cover;border-radius:6px;display:block}',
    '#jira-chips .chip .ico{width:40px;height:40px;border-radius:6px;display:flex;align-items:center;justify-content:center;' +
      'background:rgba(128,128,128,.2);font-size:18px}',
    '#jira-chips .chip .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}',
    '#jira-chips .chip button{border:0;background:transparent;color:inherit;cursor:pointer;font-size:16px;line-height:1;opacity:.6;padding:2px 4px}',
    '#jira-chips .chip button:hover{opacity:1}',
    /* Skill-Vorschläge */
    '#jira-skills{position:fixed;z-index:2147483002;display:none;max-height:260px;overflow:auto;min-width:280px;max-width:520px;' +
      'background:var(--popover);color:var(--popover-foreground);border:1px solid var(--border);border-radius:10px;box-shadow:0 6px 20px rgba(0,0,0,.18);font-size:13px;padding:4px}',
    '#jira-skills div{padding:6px 10px;border-radius:6px;cursor:pointer}',
    '#jira-skills div.active,#jira-skills div:hover{background:var(--accent)}',
    '#jira-skills small{color:var(--muted-foreground);margin-left:6px}',
    '#jira-skills .team{font-size:10px;color:var(--primary);border:1px solid var(--primary);border-radius:4px;padding:0 4px;margin-left:6px}',
    /* Stresstest */
    '#jira-stress-btn{order:2}#jira-stress-btn.jira-fixed{right:306px}',
    '#jira-stress-overlay{position:fixed;inset:0;z-index:2147483001;background:var(--overlay);display:none;align-items:center;justify-content:center}',
    '#jira-stress-dialog{width:min(640px,94vw);max-height:90vh;display:flex;flex-direction:column;gap:10px;padding:16px;box-sizing:border-box;' +
      'background:var(--background);color:var(--foreground);border:1px solid var(--border);border-radius:10px;box-shadow:0 8px 30px rgba(0,0,0,.25);font-size:13px}',
    '#jira-stress-dialog h2{margin:0;font-size:16px}',
    '#jira-stress-dialog p{margin:0;opacity:.8;line-height:1.5}',
    '#jira-stress-dialog textarea{width:100%;min-height:240px;resize:vertical;box-sizing:border-box;padding:8px;border:1px solid var(--border);border-radius:6px;' +
      'background:var(--background);color:inherit;font:12px/1.5 ui-monospace,Consolas,monospace}',
    '#jira-stress-dialog input[type="number"]{width:56px;padding:2px 6px;border:1px solid var(--border);border-radius:6px;background:var(--background);color:inherit;font:inherit}',
    '.jira-stress-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
    '.jira-stress-row .sp{flex:1}',
    '.jira-stress-row .cnt{opacity:.7}',
    '.jira-stress-row [hidden]{display:none}',
    '.jira-stress-row .jira-confirm{margin:0}',
    '#jira-stress-panel{position:fixed;right:14px;top:68px;z-index:2147483000;width:min(340px,92vw);max-height:70vh;display:none;flex-direction:column;gap:8px;' +
      'padding:12px;box-sizing:border-box;background:var(--background);color:var(--foreground);border:1px solid var(--border);border-radius:10px;' +
      'box-shadow:0 6px 24px rgba(0,0,0,.22);font-size:12px}',
    '#jira-stress-panel .hd{display:flex;align-items:center;gap:8px}',
    '#jira-stress-panel .hd b{font-size:13px}',
    '#jira-stress-panel .hd .pr{flex:1;opacity:.75}',
    '#jira-stress-panel .hd button{border:0;background:transparent;color:inherit;cursor:pointer;font-size:16px;line-height:1;opacity:.6}',
    '#jira-stress-panel .bar{height:6px;border-radius:3px;background:rgba(128,128,128,.25);overflow:hidden;flex:none}',
    '#jira-stress-panel .bar i{display:block;height:100%;width:0;background:var(--primary);transition:width .3s}',
    '#jira-stress-panel .cur{opacity:.85;line-height:1.4;max-height:3.6em;overflow:hidden;flex:none}',
    '#jira-stress-panel ol{margin:0;padding:0;list-style:none;overflow:auto;min-height:0;flex:1}',
    '#jira-stress-panel.min ol,#jira-stress-panel.min .cur{display:none}',
    '#jira-stress-panel li{display:flex;gap:6px;padding:2px 0;align-items:baseline}',
    '#jira-stress-panel li .st{width:16px;flex:none;text-align:center}',
    '#jira-stress-panel li .tx{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
    '#jira-stress-panel li .tm{flex:none;opacity:.6;font-size:11px}',
    '#jira-stress-panel li.wait{opacity:.55}',
    '#jira-stress-panel li.run{font-weight:600}',
    '#jira-stress-panel li.err .st,#jira-stress-panel li.err .tm{color:var(--foreground-warning,#b45309);opacity:1}',
  ].join("\n");
  document.head.appendChild(style);

  /* ---------- Overlay für Settings und Guide ---------- */
  var overlay = document.createElement("div");
  overlay.id = "jira-overlay";
  overlay.innerHTML = '<div id="jira-panel"><iframe title="Jira Agent"></iframe></div>';
  var frame = overlay.querySelector("iframe");
  function openPanel(url) {
    var parts = url.split("#");
    frame.src = parts[0] + "?t=" + Date.now() + (parts[1] ? "#" + parts[1] : "");
    overlay.style.display = "flex";
  }
  function closePanel() { overlay.style.display = "none"; frame.src = "about:blank"; }
  overlay.addEventListener("click", function (e) { if (e.target === overlay) closePanel(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closePanel(); });
  window.addEventListener("message", function (e) {
    if (e.origin !== location.origin) return;
    if (e.data === "jira-settings-close") { closePanel(); loadMe(); loadSkills(); }
    if (e.data === "jira-settings-saved") { loadMe(); loadSkills(); }
  });

  /* ---------- Buttons ---------- */
  var GEAR_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 ' +
    '1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 ' +
    '1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 ' +
    '2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 ' +
    '2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>';
  var HELP_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';

  function makeButton(id, html, title, onClick) {
    var b = document.createElement("button");
    b.id = id; b.type = "button"; b.className = "jira-hdr-btn"; b.title = title;
    b.setAttribute("aria-label", title); b.innerHTML = html;
    b.addEventListener("click", onClick);
    return b;
  }
  var guideBtn = makeButton("jira-guide-btn", HELP_SVG + "<span>Guide</span>", "Guide: customize and extend your agent",
    function () { openPanel("/jira/guide"); });
  var gearBtn = makeButton("jira-gear", GEAR_SVG, "Settings (name, Jira, model, rules, skills)",
    function () { openPanel("/jira/settings"); });
  var BOLT_SVG =
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>';
  var autoBtn = document.createElement("button");
  autoBtn.id = "jira-auto-btn"; autoBtn.type = "button"; autoBtn.innerHTML = BOLT_SVG + "<span>Auto-approve</span>";
  autoBtn.title = "Approve the agent's proposed Jira changes automatically (limited, off by default)";
  autoBtn.setAttribute("aria-label", "Auto-approve"); autoBtn.setAttribute("aria-pressed", "false");
  var DL_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>';
  var logBtn = makeButton("jira-log-btn", DL_SVG + "<span>Chat log</span>",
    "Download a log of this chat for debugging: system prompt, tool calls, results, errors and timings", function () { downloadChatLog(); });
  var STRESS_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>';
  var stressBtn = makeButton("jira-stress-btn", STRESS_SVG + "<span>Stress test</span>",
    "Send a list of prompts one after another and follow the progress live", function () { openStress(); });
  /* Hell/Dunkel: die Chat-UI (next-themes) hört auf "storage"-Ereignisse zum Schlüssel "theme" und setzt die Klasse "dark",
     speichert dabei aber nicht selbst – das tut der Schalter. */
  var MOON_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';
  var SUN_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>';
  function isDark() { return document.documentElement.classList.contains("dark"); }
  var themeBtn = makeButton("jira-theme-btn", MOON_SVG, "", function () {
    var next = isDark() ? "light" : "dark";
    try { localStorage.setItem("theme", next); } catch (e) {}
    window.dispatchEvent(new StorageEvent("storage", { key: "theme", newValue: next }));
    setTimeout(function () {
      if (isDark() !== (next === "dark")) document.documentElement.classList.toggle("dark", next === "dark");   // Fallback
      syncThemeBtn();
    }, 50);
  });
  function syncThemeBtn() {
    var label = isDark() ? "Switch to light mode" : "Switch to dark mode";
    var icon = isDark() ? SUN_SVG : MOON_SVG;
    if (themeBtn.innerHTML !== icon) themeBtn.innerHTML = icon;
    themeBtn.title = label; themeBtn.setAttribute("aria-label", label);
  }
  syncThemeBtn();
  new MutationObserver(syncThemeBtn).observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  /* Debug-Protokoll des Chats (liegt nur im Speicher des Servers) als Datei laden. */
  function downloadChatLog() {
    var host = document.querySelector("[data-jira-chat-id]");
    var chatId = host && host.getAttribute("data-jira-chat-id");
    function fetchLog(id) {
      return fetch("/jira/api/chatlog" + (id ? "?chat_id=" + encodeURIComponent(id) : ""), { credentials: "same-origin" }).then(function (r) {
        if (r.ok) {
          var m = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "");
          return r.blob().then(function (b) { return { blob: b, name: m ? m[1] : "jira-agent-chat-log.log", fallback: !id }; });
        }
        return r.json().then(function (d) { return d; }, function () { return null; }).then(function (d) {
          var err = new Error((d && d.detail) || "No log available."); err.status = r.status; throw err;
        });
      });
    }
    fetchLog(chatId).catch(function (e) {
      if (e.status === 404 && chatId) return fetchLog("");   // sonst das zuletzt aktive Gespräch
      throw e;
    }).then(function (x) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(x.blob); a.download = x.name; document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
      showToast(x.fallback && chatId ? "Downloaded the log of your most recent chat." : "Chat log downloaded.", 4000);
    }).catch(function (e) { showToast(e.message || "Could not download the log.", 7000); });
  }
  /* Fehlt Azure oder Jira, zeigt der Kopf einen kleinen Knopf; das Banner öffnet sich nur auf Klick und verdeckt nichts ungefragt. */
  var azPill = makeButton("jira-azure-pill", "<span>Sign in to Azure</span>", "The team AI key is missing: sign in to Azure", function () {});
  var jiraPill = makeButton("jira-jira-pill", "<span>Connect Jira</span>", "Jira is not connected: enter your token", function () {});
  [azPill, jiraPill].forEach(function (b) { b.classList.add("jira-warn"); b.hidden = true; });
  var titleEl = document.createElement("span");
  titleEl.id = "jira-agent-title";
  var versionEl = document.createElement("span");
  versionEl.id = "jira-app-version";
  var brandEl = document.createElement("span");
  brandEl.id = "jira-agent-brand";
  brandEl.appendChild(titleEl);
  brandEl.appendChild(versionEl);

  /* ---------- Kopfzeile einrichten (idempotent, läuft nach jedem React-Neuaufbau) ---------- */
  function ensureLayout() {
    if (!document.body) return;
    if (!overlay.isConnected) document.body.appendChild(overlay);
    var header = document.querySelector("header.sticky") || document.querySelector("header");
    var right = header && header.querySelector(".ml-auto");
    if (right) {
      [azPill, jiraPill, logBtn, stressBtn, guideBtn, gearBtn, themeBtn].forEach(function (b) {
        b.classList.remove("jira-fixed");
        if (b.parentNode !== right) right.appendChild(b);
      });
      if (brandEl.parentNode !== header) header.insertBefore(brandEl, header.firstChild);
    } else {
      [azPill, jiraPill, logBtn, stressBtn, guideBtn, gearBtn, themeBtn].forEach(function (b) {
        b.classList.add("jira-fixed");
        if (b.parentNode !== document.body) document.body.appendChild(b);
      });
    }
    if (titleEl.textContent !== agentName) titleEl.textContent = agentName;
    var label = appVersion ? "v" + appVersion : "";
    if (versionEl.textContent !== label) {
      versionEl.textContent = label;
      versionEl.title = "App version " + appVersion;
      versionEl.setAttribute("aria-label", "App version " + appVersion);
    }
    versionEl.hidden = !appVersion;
    if (document.title !== agentName) document.title = agentName;
  }

  function loadMe() {
    fetch("/jira/api/me", { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error("Status unavailable"); return r.json(); })
      .then(function (d) {
        if (!d) return;
        if (d.agent_name) agentName = String(d.agent_name);
        if (d.app_version) appVersion = String(d.app_version);
        ensureLayout();
        updateModelPicker(d);
        if (d.azure_key_ready) azOpen = false;
        if (d.has_jira_token) bannerOpen = false;
        showAzure(!!d.azure_login_available && !d.azure_key_ready);
        bannerRemember.disabled = !d.remember_jira_available;
        bannerRemember.checked = !!d.has_saved_jira_token;
        bannerRemember.parentNode.title = d.remember_jira_available
          ? "Reconnect automatically for up to " + (d.remember_jira_days || 30) + " days after signing in."
          : (d.remember_jira_message || "Remember is not set up yet.");
        bannerRememberReason.textContent = d.remember_jira_message || "Remember is not set up yet. ";
        bannerRememberHelp.hidden = !!d.remember_jira_available;
        if (d.jira_connection_message && !d.has_jira_token) bannerMsg.textContent = d.jira_connection_message;
        showBanner(!d.has_jira_token);
      })
      .catch(function () {
        bannerRemember.disabled = true;
        bannerRememberReason.textContent = "Unable to check Remember availability. Reload the app or sign in again. ";
        bannerRememberHelp.hidden = false;
        showBanner(true);
      });
  }

  /* ---------- Hilfen ---------- */
  var toast = document.createElement("div");
  toast.id = "jira-toast";
  var toastTimer = null;
  function showToast(text, ms) {
    if (!toast.isConnected) document.body.appendChild(toast);
    toast.textContent = text; toast.style.display = "block";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.style.display = "none"; }, ms || 3000);
  }
  function textarea() { return document.querySelector("form textarea") || document.querySelector("textarea"); }
  function setText(ta, text) {
    var setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set;
    setter.call(ta, text);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }

  /* ---------- Azure-Banner (nur lokal): fehlt der Team-Key, per Knopf anmelden ---------- */
  var azBanner = document.createElement("div");
  azBanner.id = "jira-azure";
  azBanner.innerHTML = '<b>Azure:</b><span>Sign in to load the team AI key.</span>' +
    '<button type="button" data-az>Sign in to Azure</button>' +
    '<button type="button" data-x aria-label="Dismiss" title="Dismiss">\u00D7</button><div class="msg"></div>';
  var azBtn = azBanner.querySelector("[data-az]"), azMsg = azBanner.querySelector(".msg");
  var azWanted = false, azOpen = false;
  azBanner.querySelector("[data-x]").addEventListener("click", function () { azOpen = false; showAzure(azWanted); });
  azPill.addEventListener("click", function () {
    azOpen = !azOpen;
    if (azOpen) { bannerOpen = false; showBanner(bannerWanted); }
    showAzure(azWanted);
  });
  function showAzure(show) {
    azWanted = show; azPill.hidden = !show;
    var done = azBanner.classList.contains("ok");
    if (!azBanner.isConnected && document.body) document.body.appendChild(azBanner);
    if (show && azOpen) azBanner.style.display = "flex"; else if (!done) azBanner.style.display = "none";
    var shown = azBanner.style.display === "flex";
    document.documentElement.style.setProperty("--jira-top", (64 + (shown ? azBanner.offsetHeight + 8 : 0)) + "px");
  }
  // Der Key kann auch außerhalb der Seite auftauchen (Neustart, Terminal): Status erneut prüfen.
  setInterval(function () { if (azWanted && !azBtn.disabled) loadMe(); }, 5000);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) loadMe(); });
  azBtn.addEventListener("click", function () {
    azBtn.disabled = true;
    azMsg.textContent = "The Azure sign-in opens in your browser. Finish it there (up to 3 minutes) \u2026";
    azOpen = true; showAzure(true);
    fetch("/jira/api/azure-login", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (res) {
        if (!res.ok) { azMsg.textContent = (res.d && res.d.detail) || "Azure sign-in failed. Please contact nayon.lenz@cariad.technology for help."; return; }
        azBanner.classList.add("ok"); azBanner.querySelector("b").textContent = "Azure connected";
        azMsg.textContent = "Team key loaded.";
        setTimeout(function () {
          azBanner.classList.remove("ok"); azBanner.querySelector("b").textContent = "Azure:"; azMsg.textContent = ""; azOpen = false; showAzure(false);
        }, 3500);
        loadMe();
      })
      .catch(function () { azMsg.textContent = "Azure sign-in failed. Please contact nayon.lenz@cariad.technology for help."; })
      .finally(function () { azBtn.disabled = false; if (!azBanner.classList.contains("ok")) showAzure(true); });
  });

  /* ---------- Jira-Banner: solange kein Token gesetzt ist ---------- */
  var banner = document.createElement("div");
  banner.id = "jira-banner";
  banner.innerHTML =
    '<b>Connect Jira:</b><span>Enter your Jira Personal Access Token.</span>' +
    '<button type="button" data-x aria-label="Dismiss" title="Dismiss">\u00D7</button>' +
    '<form data-token-form method="post" novalidate>' +
    '<input class="jira-user" type="text" name="username" value="jira-token" autocomplete="username" readonly tabindex="-1" aria-hidden="true">' +
    '<input type="password" name="password" autocomplete="current-password" placeholder="Paste your Jira token here …" aria-label="Jira Personal Access Token">' +
    '<button type="submit">Connect</button></form><a data-help>Where can I find my token?</a>' +
    '<label><input type="checkbox" data-remember disabled>Remember for my account</label>' +
    '<div class="remember-help"><span data-remember-reason role="status">Checking whether Remember is available … </span> ' +
    '<a data-remember-setup href="/jira/guide#remember-tokens-setup">Setup help</a></div><div class="msg"></div>';
  var bannerInput = banner.querySelector('input[type="password"]');
  var bannerRemember = banner.querySelector("[data-remember]");
  var bannerRememberHelp = banner.querySelector(".remember-help");
  var bannerRememberReason = banner.querySelector("[data-remember-reason]");
  var bannerMsg = banner.querySelector(".msg");
  var bannerWanted = false, bannerOpen = false;
  banner.querySelector("[data-x]").addEventListener("click", function () { bannerOpen = false; showBanner(bannerWanted); });
  jiraPill.addEventListener("click", function () {
    bannerOpen = !bannerOpen;
    if (bannerOpen) { azOpen = false; showAzure(azWanted); }
    showBanner(bannerWanted);
    if (bannerOpen) bannerInput.focus();
  });
  function showBanner(show) {
    bannerWanted = show; jiraPill.hidden = !show;
    if (!banner.isConnected && document.body) document.body.appendChild(banner);
    if (show && bannerOpen) { banner.className = ""; banner.querySelector("b").textContent = "Connect Jira:"; banner.style.display = "flex"; }
    else if (!banner.classList.contains("ok")) banner.style.display = "none";
  }
  /* Ohne Seitenwechsel erkennen Browser das Absenden oft nicht; deshalb das Speichern im Passwortmanager (mit Rückfrage des Browsers) ausdrücklich anbieten. */
  function offerPasswordSave(token) {
    try {
      if (window.PasswordCredential && navigator.credentials && navigator.credentials.store) {
        navigator.credentials.store(new PasswordCredential({ id: "jira-token", name: "Jira token", password: token })).catch(function () {});
      }
    } catch (e) { /* optional */ }
  }
  function connectJira() {
    var token = bannerInput.value.trim();
    if (!token) { bannerMsg.textContent = "Please enter your token first."; return; }
    bannerMsg.textContent = "Checking …";
    fetch("/jira/api/credentials", {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ jira_token: token, remember_jira: bannerRemember.checked && !bannerRemember.disabled })
    }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (res) {
        if (!res.ok) { bannerMsg.textContent = (res.d && res.d.detail) || "Connection failed."; return; }
        offerPasswordSave(token);
        bannerInput.value = "";
        banner.className = "ok";
        banner.querySelector("b").textContent = "Jira connected";
        bannerMsg.textContent = "Connected as " + res.d.jira_user + (res.d.jira_remembered ? ". Remembered for your account." : ". Session only.");
        setTimeout(function () { banner.style.display = "none"; }, 3500);
        bannerWanted = false;
        loadMe();
      })
      .catch(function () { bannerMsg.textContent = "Connection failed."; });
  }
  // Echtes Formular, damit der Passwortmanager des Browsers das Speichern des Tokens anbietet.
  banner.querySelector("form").addEventListener("submit", function (e) { e.preventDefault(); connectJira(); });
  banner.querySelector("[data-help]").addEventListener("click", function () { openPanel("/jira/guide#jira-token"); });
  banner.querySelector("[data-remember-setup]").addEventListener("click", function (event) {
    event.preventDefault(); openPanel("/jira/guide#remember-tokens-setup");
  });

  /* ---------- Dateien hochladen: Büroklammer, Strg+V, Drag & Drop ---------- */
  var fileInput = document.createElement("input");
  fileInput.type = "file"; fileInput.multiple = true; fileInput.style.display = "none";
  fileInput.accept = ".png,.jpg,.jpeg,.webp,.csv,.tsv,.xlsx,.xlsm,.pdf,.txt,.md,.json,.xml,.yaml,.yml,.log,.html,.sql,.py";
  fileInput.addEventListener("change", function () { uploadFiles(fileInput.files); fileInput.value = ""; });
  var CLIP_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>';
  var attachBtn = document.createElement("button");
  attachBtn.id = "jira-attach"; attachBtn.type = "button"; attachBtn.innerHTML = CLIP_SVG;
  attachBtn.title = "Attach a file (images, CSV, Excel, PDF, text), paste with Ctrl+V or drag and drop";
  attachBtn.setAttribute("aria-label", "Attach a file");
  attachBtn.addEventListener("click", function () { fileInput.click(); });

  /* ---------- Modellwahl im Chat-Feld (gilt ab der nächsten Nachricht) ---------- */
  var CHEVRON = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>';
  var CHECK = '<svg class="chk" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5L20 7"/></svg>';
  var modelBtn = document.createElement("button");
  modelBtn.id = "jira-model"; modelBtn.type = "button"; modelBtn.hidden = true;
  modelBtn.title = "Model for your next messages"; modelBtn.setAttribute("aria-label", "Model");
  modelBtn.setAttribute("aria-haspopup", "listbox"); modelBtn.setAttribute("aria-expanded", "false");
  var modelMenu = document.createElement("div");
  modelMenu.id = "jira-model-menu"; modelMenu.hidden = true; modelMenu.setAttribute("role", "listbox");
  var modelCurrent = "", modelDefaults = {}, modelNames = [], modelActive = -1;
  function updateModelPicker(d) {
    var provider = (d.providers || []).find(function (p) { return p.name === (d.settings || {}).llm_provider; });
    modelNames = (d.model_choices || []).slice();
    modelDefaults = d.defaults || {};
    modelCurrent = d.effective_deployment || "";
    if (modelCurrent && modelNames.indexOf(modelCurrent) < 0) modelNames.push(modelCurrent);
    modelBtn.hidden = !modelNames.length || !!(provider && provider.needs_own_key);
    if (modelBtn.hidden) closeModelMenu();
    renderModelButton();
  }
  function renderModelButton() {
    modelBtn.innerHTML = "";
    var label = document.createElement("span"); label.textContent = modelCurrent || "Model";
    modelBtn.appendChild(label); modelBtn.insertAdjacentHTML("beforeend", CHEVRON);
  }
  function modelTag(name) {
    if (name === modelDefaults.azure_deployment) return "Fast \u00B7 default";
    if (name === modelDefaults.detailed_deployment) return "Detailed";
    return "";
  }
  function openModelMenu() {
    modelMenu.textContent = "";
    var hd = document.createElement("div"); hd.className = "hd"; hd.textContent = "Model for your next messages";
    modelMenu.appendChild(hd);
    modelNames.forEach(function (n) {
      var item = document.createElement("button"); item.type = "button"; item.setAttribute("role", "option");
      item.setAttribute("aria-selected", n === modelCurrent ? "true" : "false"); item.dataset.name = n;
      var left = document.createElement("span"), nm = document.createElement("span"); nm.textContent = n; left.appendChild(nm);
      var tag = modelTag(n);
      if (tag) { var tg = document.createElement("span"); tg.className = "tag"; tg.textContent = tag; left.appendChild(tg); }
      item.appendChild(left); item.insertAdjacentHTML("beforeend", CHECK);
      item.addEventListener("click", function () { chooseModel(n); });
      modelMenu.appendChild(item);
    });
    if (!modelMenu.isConnected) document.body.appendChild(modelMenu);
    modelMenu.hidden = false; modelBtn.setAttribute("aria-expanded", "true");
    var r = modelBtn.getBoundingClientRect();
    modelMenu.style.left = Math.max(8, Math.min(r.left, window.innerWidth - modelMenu.offsetWidth - 8)) + "px";
    modelMenu.style.bottom = (window.innerHeight - r.top + 8) + "px";
    modelActive = modelNames.indexOf(modelCurrent); markModelActive();
  }
  function closeModelMenu() { modelMenu.hidden = true; modelBtn.setAttribute("aria-expanded", "false"); }
  function markModelActive() {
    Array.prototype.forEach.call(modelMenu.querySelectorAll("button"), function (b, i) { b.classList.toggle("act", i === modelActive); });
  }
  function chooseModel(chosen) {
    closeModelMenu(); modelBtn.focus();
    if (chosen === modelCurrent) return;
    var before = modelCurrent;
    modelCurrent = chosen; renderModelButton();
    fetch("/jira/api/model", {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ deployment: chosen })
    }).then(function (r) { return r.json().then(function (d) { return r.ok ? d : Promise.reject(d.detail || "Error"); }); })
      .then(function (d) {
        modelCurrent = d.effective_deployment || chosen; renderModelButton();
        showToast("Model: " + modelCurrent + (d.saved === false ? " (this session only)" : ""), 3000);
      })
      .catch(function (e) { modelCurrent = before; renderModelButton(); showToast(String(e), 6000); });
  }
  modelBtn.addEventListener("click", function () { if (modelMenu.hidden) openModelMenu(); else closeModelMenu(); });
  document.addEventListener("click", function (e) {
    if (!modelMenu.hidden && !modelMenu.contains(e.target) && !modelBtn.contains(e.target)) closeModelMenu();
  }, true);
  document.addEventListener("keydown", function (e) {
    if (modelMenu.hidden) { if (e.target === modelBtn && e.key === "ArrowUp") { e.preventDefault(); openModelMenu(); } return; }
    if (e.key === "Escape") { e.stopPropagation(); closeModelMenu(); modelBtn.focus(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); e.stopPropagation();
      modelActive = (modelActive + (e.key === "ArrowDown" ? 1 : -1) + modelNames.length) % modelNames.length; markModelActive();
    } else if (e.key === "Enter" && modelActive >= 0) { e.preventDefault(); e.stopPropagation(); chooseModel(modelNames[modelActive]); }
  }, true);
  window.addEventListener("resize", closeModelMenu);

  var uploadsInFlight = 0;
  var attachments = {};   // Chat-ID -> [{name, reference, file, url}]; die Referenz wird erst beim Senden angehängt
  function currentChatId() {
    var host = document.querySelector("[data-jira-chat-id]");
    return host && host.getAttribute("data-jira-chat-id");
  }
  function chatAttachments() { var id = currentChatId(); return (id && attachments[id]) || []; }
  function clearAttachments(id) {
    (attachments[id] || []).forEach(function (a) { if (a.url) URL.revokeObjectURL(a.url); });
    attachments[id] = [];
  }
  function renderChips() {
    var ta = textarea(), form = ta && ta.closest("form"), list = chatAttachments();
    var bar = document.getElementById("jira-chips");
    if (!form || !list.length) { if (bar) bar.remove(); return; }
    if (!bar) { bar = document.createElement("div"); bar.id = "jira-chips"; }
    if (bar.parentNode !== form) form.insertBefore(bar, form.firstChild);
    var key = list.map(function (a) { return a.reference; }).join("|");
    if (bar.getAttribute("data-key") === key) return;
    bar.setAttribute("data-key", key); bar.textContent = "";
    list.forEach(function (a) {
      var chip = document.createElement("div"); chip.className = "chip";
      if (a.file && /^image\//.test(a.file.type)) {
        a.url = a.url || URL.createObjectURL(a.file);
        var img = document.createElement("img"); img.src = a.url; img.alt = ""; chip.appendChild(img);
      } else {
        var ico = document.createElement("span"); ico.className = "ico"; ico.textContent = "\uD83D\uDCC4"; chip.appendChild(ico);
      }
      var nm = document.createElement("span"); nm.className = "nm"; nm.textContent = a.name; nm.title = a.name; chip.appendChild(nm);
      var rm = document.createElement("button");
      rm.type = "button"; rm.textContent = "\u00D7"; rm.title = "Remove attachment"; rm.setAttribute("aria-label", "Remove " + a.name);
      rm.addEventListener("click", function () {
        var id = currentChatId(), items = attachments[id] || [], i = items.indexOf(a);
        if (i >= 0) { if (a.url) URL.revokeObjectURL(a.url); items.splice(i, 1); }
        renderChips(); var t = textarea(); if (t) t.focus();
      });
      chip.appendChild(rm); bar.appendChild(chip);
    });
  }
  document.addEventListener("submit", function (e) {
    var form = e.target, ta = form && form.querySelector && form.querySelector("textarea");
    if (!ta) return;
    if (uploadsInFlight) {
      e.preventDefault(); e.stopImmediatePropagation(); showToast("Please wait until the attachments have finished uploading.", 5000);
      return;
    }
    var id = currentChatId(), list = chatAttachments();
    // Approvals ("yes CODE") must stay exactly as typed, so attachments wait for the next real message.
    if (!list.length || /^\s*(?:yes|ja)\s+[A-F0-9]{6}\s*[.!]?\s*$/i.test(ta.value)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    var refs = list.map(function (a) { return a.reference; }).join(" ");
    setText(ta, (ta.value.trim() ? ta.value.replace(/\s*$/, " ") : "") + refs);
    setTimeout(function () {
      clearAttachments(id); renderChips();
      if (form.requestSubmit) form.requestSubmit();
    }, 60);
  }, true);
  function uploadFiles(files) {
    files = Array.prototype.slice.call(files || []).map(function (f) {
      if (f.name) return f;
      var ext = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp" }[f.type] || "bin";
      return new File([f], "pasted-" + Date.now() + "." + ext, { type: f.type });
    });
    if (!files.length) return;
    var host = document.querySelector("[data-jira-chat-id]");
    var chatId = host && host.getAttribute("data-jira-chat-id");
    if (!chatId) { showToast("The chat is not ready yet. Please reload the page.", 6000); return; }
    var allowed = /\.(png|jpe?g|webp|csv|tsv|xlsx|xlsm|pdf|txt|md|json|xml|ya?ml|log|html|sql|py)$/i;
    var invalid = files.find(function (f) { return !allowed.test(f.name || ""); });
    if (invalid) { showToast("Unsupported file type: " + invalid.name + ". Please use PNG, JPEG or WebP for images.", 7000); return; }
    var oversized = files.find(function (f) { return f.size > (/\.(png|jpe?g|webp)$/i.test(f.name) ? 5 : 20) * 1024 * 1024; });
    if (oversized) { showToast("File too large: " + oversized.name + ". Images: maximum 5 MB; other files: 20 MB.", 7000); return; }
    uploadsInFlight += 1;
    var pending = files.map(function (f) {
      return fetch("/jira/api/upload?name=" + encodeURIComponent(f.name) + "&chat_id=" + encodeURIComponent(chatId), {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": f.type || "application/octet-stream" }, body: f
      }).then(function (r) { return r.json().then(function (d) { return r.ok ? d : Promise.reject(d.detail || "Error"); }); });
    });
    showToast("Uploading " + files.length + " file(s) …", 10000);
    Promise.allSettled(pending).then(function (results) {
      var done = results.filter(function (r) { return r.status === "fulfilled"; }).map(function (r) { return r.value; });
      var failed = results.filter(function (r) { return r.status === "rejected"; });
      // Navigating during upload must never attach files to a different chat's composer.
      var current = document.querySelector("[data-jira-chat-id]");
      if (!current || current.getAttribute("data-jira-chat-id") !== chatId) {
        showToast("These files belong to the previous chat. Please attach them again in the current chat.", 7000); return;
      }
      var ta = textarea();
      if (done.length) {
        var list = attachments[chatId] = attachments[chatId] || [];
        results.forEach(function (r, i) {
          if (r.status === "fulfilled") list.push({ name: r.value.name, reference: r.value.reference, file: files[i] });
        });
        renderChips();
        if (ta) ta.focus();
      }
      var text = done.length ? "Uploaded: " + done.map(function (d) { return d.name; }).join(", ") : "";
      if (failed.length) text += (text ? " · " : "") + "Failed: " + failed.map(function (r) { return String(r.reason); }).join("; ");
      showToast(text, failed.length ? 8000 : 3000);
    }).finally(function () { uploadsInFlight -= 1; });
  }
  /* Capture-Phase: die Chat-UI selbst hat keinen Upload-Endpunkt, daher Dateien vorher abfangen */
  document.addEventListener("paste", function (e) {
    var files = e.clipboardData && e.clipboardData.files;
    if (!files || !files.length || !(e.target && e.target.closest && e.target.closest("form"))) return;
    e.preventDefault(); e.stopImmediatePropagation();
    uploadFiles(files);
  }, true);
  document.addEventListener("dragover", function (e) {
    var form = e.target && e.target.closest && e.target.closest("form");
    if (!form || !e.dataTransfer || Array.prototype.indexOf.call(e.dataTransfer.types, "Files") < 0) return;
    e.preventDefault(); form.classList.add("jira-drop");
  }, true);
  document.addEventListener("dragleave", function (e) {
    var form = e.target && e.target.closest && e.target.closest("form");
    if (form) form.classList.remove("jira-drop");
  }, true);
  document.addEventListener("drop", function (e) {
    var form = e.target && e.target.closest && e.target.closest("form");
    if (!form || !e.dataTransfer || !e.dataTransfer.files.length) return;
    e.preventDefault(); e.stopImmediatePropagation(); form.classList.remove("jira-drop");
    uploadFiles(e.dataTransfer.files);
  }, true);
  function ensureAttach() {
    renderChips();
    if (!fileInput.isConnected) document.body.appendChild(fileInput);
    var send = document.querySelector('[data-testid="send-button"], [data-testid="stop-button"]');
    if (!send || !send.parentNode) return;
    // Links in der Leiste (Werkzeugbereich der Oberfläche): Büroklammer und Modellwahl; Senden bleibt rechts.
    var tools = send.parentNode.firstElementChild;
    if (!tools || tools === send || tools.tagName !== "DIV") {
      if (attachBtn.nextSibling !== send) send.parentNode.insertBefore(attachBtn, send);
    } else if (attachBtn.parentNode !== tools) tools.appendChild(attachBtn);
    if (modelBtn.previousSibling !== attachBtn) attachBtn.parentNode.insertBefore(modelBtn, attachBtn.nextSibling);
    if (autoBtn.previousSibling !== modelBtn) modelBtn.parentNode.insertBefore(autoBtn, modelBtn.nextSibling);
  }

  /* ---------- Skills: Vorschläge beim Tippen von "/" ---------- */
  var skills = [];
  var popup = document.createElement("div");
  popup.id = "jira-skills";
  var matches = [], active = 0;
  function loadSkills() {
    fetch("/jira/api/skills", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(function (d) { skills = Array.isArray(d) ? d : []; })
      .catch(function () {});
  }
  function hidePopup() { popup.style.display = "none"; matches = []; }
  /* Das "/wort" direkt vor dem Cursor: am Textanfang oder nach einem Leerzeichen/Zeilenumbruch (nicht in Pfaden). */
  function skillToken(ta) {
    var pos = ta.selectionStart == null ? ta.value.length : ta.selectionStart;
    var m = /(?:^|\s)\/([a-z0-9-]*)$/.exec(ta.value.slice(0, pos));
    return m ? { query: m[1], start: pos - m[1].length - 1, end: pos } : null;
  }
  function choose(i) {
    var ta = textarea(), s = matches[i];
    if (!ta || !s) return;
    var t = skillToken(ta);
    if (!t) return hidePopup();
    var tail = ta.value.slice(t.end);
    var insert = "/" + s.name + (/^\s/.test(tail) ? "" : " ");
    var caret = t.start + insert.length + (/^\s/.test(tail) ? 1 : 0);
    hidePopup();
    setText(ta, ta.value.slice(0, t.start) + insert + tail);
    ta.focus();
    try { ta.setSelectionRange(caret, caret); } catch (e) { /* optional */ }
    hidePopup();
  }
  function renderPopup(ta) {
    var m = skillToken(ta);
    if (!m || !skills.length) return hidePopup();
    matches = skills.filter(function (s) { return s.name.indexOf(m.query) === 0; });
    if (!matches.length) return hidePopup();
    active = Math.min(active, matches.length - 1);
    popup.innerHTML = "";
    matches.forEach(function (s, i) {
      var row = document.createElement("div");
      if (i === active) row.className = "active";
      var b = document.createElement("b"); b.textContent = "/" + s.name; row.appendChild(b);
      if (s.quelle === "team") { var t = document.createElement("span"); t.className = "team"; t.textContent = "Team"; row.appendChild(t); }
      var d = document.createElement("small"); d.textContent = s.beschreibung; row.appendChild(d);
      row.addEventListener("mousedown", function (e) { e.preventDefault(); choose(i); });
      popup.appendChild(row);
    });
    if (!popup.isConnected) document.body.appendChild(popup);
    var r = ta.getBoundingClientRect();
    popup.style.left = r.left + "px";
    popup.style.bottom = (window.innerHeight - r.top + 8) + "px";
    popup.style.display = "block";
  }
  document.addEventListener("input", function (e) {
    if (e.target && e.target.tagName === "TEXTAREA" && e.target.closest("form")) { active = 0; renderPopup(e.target); }
  }, true);
  document.addEventListener("keydown", function (e) {
    if (popup.style.display !== "block" || !(e.target && e.target.tagName === "TEXTAREA")) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); e.stopImmediatePropagation();
      active = (active + (e.key === "ArrowDown" ? 1 : matches.length - 1)) % matches.length; renderPopup(e.target);
    } else if (e.key === "Enter" || e.key === "Tab") {
      e.preventDefault(); e.stopImmediatePropagation(); choose(active);
    } else if (e.key === "Escape") { e.stopImmediatePropagation(); hidePopup(); }
  }, true);
  document.addEventListener("click", function (e) { if (!popup.contains(e.target)) hidePopup(); }, true);

  /* ---------- Bestätigungs-Button für "ja <CODE>" ---------- */
  var CODE_RE = /\b(?:yes|ja)\s+([A-F0-9]{6})\b/g;
  var used = {}, autoPending = {};
  var AUTO_LIMIT = 5;
  var autoLeft = 0;
  try { autoLeft = Math.max(0, parseInt(sessionStorage.getItem("jiraAutoApprove") || "0", 10) || 0); } catch (e) { autoLeft = 0; }
  function setAuto(n) {
    autoLeft = Math.max(0, n);
    try { sessionStorage.setItem("jiraAutoApprove", String(autoLeft)); } catch (e) { /* optional */ }
    autoBtn.classList.toggle("on", autoLeft > 0);
    autoBtn.setAttribute("aria-pressed", autoLeft > 0 ? "true" : "false");
    autoBtn.querySelector("span").textContent = autoLeft > 0 ? "Auto-approve \u00B7 " + autoLeft + " left" : "Auto-approve";
  }
  autoBtn.addEventListener("click", function () {
    if (autoLeft > 0) { setAuto(0); showToast("Auto-approve turned off.", 3000); return; }
    if (confirm("Turn on auto-approve for the next " + AUTO_LIMIT + " actions in this browser tab?\n\n" +
        "The agent will then change Jira without asking you each time. Text in Jira tickets or files could trick the agent " +
        "into proposing unwanted changes. It turns off by itself afterwards, and when you close the tab.")) {
      setAuto(AUTO_LIMIT); showToast("Auto-approve is on for the next " + AUTO_LIMIT + " actions.", 4000);
    }
  });
  setAuto(autoLeft);
  function sendText(text) {
    var ta = textarea();
    if (!ta) return;
    var setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set;
    setter.call(ta, text);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    setTimeout(function () {
      var form = ta.closest("form");
      var btn = (form && form.querySelector('button[type="submit"]')) ||
        document.querySelector('button[aria-label*="end" i], button[data-testid*="send" i]');
      if (btn && !btn.disabled) btn.click();
      else if (form && form.requestSubmit) form.requestSubmit();
      else ta.focus();
    }, 80);
  }
  /* Nur die letzte Antwort des Agenten kann einen gültigen Vorschlag enthalten (Codes sind einmalig, 10 Minuten gültig). */
  function latestAssistant() {
    var list = document.querySelectorAll('[data-testid="message-user"],[data-testid="message-assistant"]');
    var last = list[list.length - 1];
    return last && last.getAttribute("data-testid") === "message-assistant" ? last : null;
  }
  function approve(code) {
    used[code] = true;
    document.querySelectorAll(".jira-confirm-row").forEach(function (x) { x.remove(); });
    sendText("yes " + code);
  }
  function autoApprove(code) {
    if (stress.running || used[code] || autoPending[code] || autoLeft <= 0) return;
    autoPending[code] = true;
    showToast("Auto-approving yes " + code + " …", 2500);
    setTimeout(function () {
      if (autoLeft <= 0 || used[code] || !latestAssistant()) { delete autoPending[code]; return; }
      setAuto(autoLeft - 1);
      approve(code);
      if (autoLeft === 0) showToast("Auto-approve limit reached and turned off.", 5000);
    }, 800);
  }
  /* Textknoten einzeln lesen: textContent klebt benachbarte Absätze ohne Trennzeichen zusammen ("…FBB98AThis…"). */
  function messageText(msg) {
    var pieces = [];
    Array.prototype.forEach.call(msg.querySelectorAll('[data-testid="message-content"]'), function (c) {
      var walker = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) pieces.push(walker.currentNode.nodeValue);
    });
    return pieces.join("\n");
  }
  function scanCodes() {
    var msg = latestAssistant();
    document.querySelectorAll(".jira-confirm-row").forEach(function (row) { if (!msg || !msg.contains(row)) row.remove(); });
    if (!msg || document.querySelector('[data-testid="stop-button"]')) return;
    var contents = msg.querySelectorAll('[data-testid="message-content"]');
    if (!contents.length) return;
    var text = messageText(msg);
    var codes = [], m;
    CODE_RE.lastIndex = 0;
    while ((m = CODE_RE.exec(text))) if (codes.indexOf(m[1]) < 0 && !used[m[1]]) codes.push(m[1]);
    var row = msg.querySelector(".jira-confirm-row");
    if (!codes.length) { if (row) row.remove(); return; }
    if (autoLeft > 0) { autoApprove(codes[0]); return; }
    if (!row) {
      row = document.createElement("div");
      row.className = "jira-confirm-row";
      contents[contents.length - 1].parentNode.insertAdjacentElement("afterend", row);
    }
    if (row.dataset.codes === codes.join(",")) return;
    row.dataset.codes = codes.join(",");
    row.textContent = "";
    codes.forEach(function (code) {
      var b = document.createElement("button");
      b.className = "jira-confirm";
      b.dataset.code = code;
      b.textContent = "Approve action (yes " + code + ")";
      b.addEventListener("click", function () { approve(code); });
      row.appendChild(b);
    });
    var decline = document.createElement("button");
    decline.className = "jira-confirm jira-decline";
    decline.textContent = "Decline";
    decline.addEventListener("click", function () {
      codes.forEach(function (c) { used[c] = true; });
      row.remove();
      sendText("No, do not make this change.");
    });
    row.appendChild(decline);
  }

  /* ---------- Stresstest: Prompts nacheinander senden, Fortschritt live anzeigen ---------- */
  var STRESS_KEY = "jiraStressPrompts";
  var STRESS_MAX = 100, STEP_TIMEOUT_MS = 300000;
  var stress = { running: false, stop: false };
  var sOverlay = document.createElement("div");
  sOverlay.id = "jira-stress-overlay";
  sOverlay.innerHTML =
    '<div id="jira-stress-dialog" role="dialog" aria-label="Stress test"><h2>Stress test</h2>' +
    '<p>One prompt per line; empty lines and lines starting with <code>#</code> are skipped. Each line is sent as its own message once the ' +
    'previous answer is complete. <code>{{CODE}}</code> becomes the approval code of the latest proposal, e.g. <code>yes {{CODE}}</code>. ' +
    'For a clean run, open a new chat first. Afterwards download the chat log.</p>' +
    '<textarea spellcheck="false" placeholder="Who am I in Jira?&#10;Show me my open tickets&#10;# a comment"></textarea>' +
    '<div class="jira-stress-row"><label>Pause between messages <input type="number" min="0" max="60" value="1"> s</label>' +
    '<span class="sp"></span><span class="cnt"></span>' +
    '<button type="button" class="jira-confirm jira-decline" data-cancel>Cancel</button>' +
    '<button type="button" class="jira-confirm" data-run>Run stress test</button></div></div>';
  var sText = sOverlay.querySelector("textarea"), sPause = sOverlay.querySelector('input[type="number"]'), sCount = sOverlay.querySelector(".cnt");
  var sPanel = document.createElement("div");
  sPanel.id = "jira-stress-panel";
  sPanel.innerHTML =
    '<div class="hd"><b>Stress test</b><span class="pr"></span><button type="button" data-min title="Collapse or expand">\u2013</button></div>' +
    '<div class="bar"><i></i></div><div class="cur"></div><ol></ol>' +
    '<div class="jira-stress-row"><button type="button" class="jira-confirm jira-decline" data-stop>Stop</button>' +
    '<button type="button" class="jira-confirm" data-log hidden>Download chat log</button>' +
    '<button type="button" class="jira-confirm jira-decline" data-edit hidden>Edit prompts</button>' +
    '<button type="button" class="jira-confirm jira-decline" data-close hidden>Close</button></div>';
  var sProgress = sPanel.querySelector(".pr"), sBar = sPanel.querySelector(".bar i"), sCur = sPanel.querySelector(".cur"), sList = sPanel.querySelector("ol");
  function sBtn(name) { return sPanel.querySelector("[data-" + name + "]"); }

  function parsePrompts(text) {
    return String(text || "").split(/\r?\n/).map(function (l) { return l.trim(); })
      .filter(function (l) { return l && l.charAt(0) !== "#"; });
  }
  function updateStressCount() {
    var n = parsePrompts(sText.value).length;
    sCount.textContent = n + (n === 1 ? " prompt" : " prompts") + (n > STRESS_MAX ? " (max " + STRESS_MAX + ")" : "");
  }
  function saveStressText() { try { localStorage.setItem(STRESS_KEY, sText.value); } catch (e) { /* optional */ } }
  function openStress() {
    if (!sOverlay.isConnected) document.body.appendChild(sOverlay);
    if (!sPanel.isConnected) document.body.appendChild(sPanel);
    if (stress.running) { showToast("A stress test is already running.", 3000); return; }
    if (!sText.value) { try { sText.value = localStorage.getItem(STRESS_KEY) || ""; } catch (e) { /* optional */ } }
    updateStressCount();
    sPanel.style.display = "none";
    sOverlay.style.display = "flex";
    sText.focus();
  }
  function closeStressDialog() { sOverlay.style.display = "none"; }
  sText.addEventListener("input", function () { updateStressCount(); saveStressText(); });
  sOverlay.addEventListener("click", function (e) { if (e.target === sOverlay) closeStressDialog(); });
  sOverlay.querySelector("[data-cancel]").addEventListener("click", closeStressDialog);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && sOverlay.style.display === "flex") closeStressDialog(); });
  sOverlay.querySelector("[data-run]").addEventListener("click", function () {
    var steps = parsePrompts(sText.value);
    if (!steps.length) { showToast("Please enter at least one prompt.", 3000); return; }
    if (steps.length > STRESS_MAX) { showToast("Please use at most " + STRESS_MAX + " prompts.", 4000); return; }
    saveStressText();
    var pause = Math.min(60, Math.max(0, parseFloat(sPause.value) || 0));
    runStress(steps, pause * 1000);
  });
  sBtn("min").addEventListener("click", function () { sPanel.classList.toggle("min"); });
  sBtn("stop").addEventListener("click", function () {
    stress.stop = true;
    var stopBtn = document.querySelector('[data-testid="stop-button"]');
    if (stopBtn) stopBtn.click();
  });
  sBtn("log").addEventListener("click", function () { downloadChatLog(); });
  sBtn("edit").addEventListener("click", openStress);
  sBtn("close").addEventListener("click", function () { sPanel.style.display = "none"; });

  function sleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }
  function isStreaming() { return !!document.querySelector('[data-testid="stop-button"]'); }
  function userCount() { return document.querySelectorAll('[data-testid="message-user"]').length; }
  function waitFor(cond, timeoutMs) {
    return new Promise(function (resolve) {
      var t0 = Date.now();
      (function tick() {
        if (cond()) return resolve(true);
        if (stress.stop || Date.now() - t0 > timeoutMs) return resolve(false);
        setTimeout(tick, 200);
      })();
    });
  }
  /* Fertig = der Stopp-Knopf ist 1,5 s am Stück weg (zwischen Tool-Aufrufen bleibt er sichtbar). */
  function waitIdle(timeoutMs) {
    return new Promise(function (resolve) {
      var t0 = Date.now(), quietSince = 0;
      (function tick() {
        if (stress.stop) return resolve("stopped");
        if (isStreaming()) quietSince = 0; else if (!quietSince) quietSince = Date.now();
        if (quietSince && Date.now() - quietSince >= 1500) return resolve("ok");
        if (Date.now() - t0 > timeoutMs) return resolve("timeout");
        setTimeout(tick, 250);
      })();
    });
  }
  function latestCode() {
    var msg = latestAssistant(), found = "", m;
    if (!msg) return "";
    var text = messageText(msg);
    CODE_RE.lastIndex = 0;
    while ((m = CODE_RE.exec(text))) found = m[1];
    return found;
  }
  function fmtSecs(ms) { return ms >= 1000 ? (ms / 1000).toFixed(ms >= 10000 ? 0 : 1) + " s" : ""; }

  function renderStress(results, current, summary) {
    var done = results.filter(function (r) { return r.state === "ok" || r.state === "err"; }).length;
    sBar.style.width = Math.round(100 * done / results.length) + "%";
    sProgress.textContent = summary || (current >= 0 ? "Message " + (current + 1) + " of " + results.length : "");
    sCur.textContent = current >= 0 && !summary ? results[current].text : "";
    sList.textContent = "";
    var ICON = { wait: "\u00B7", run: "\u25B6", ok: "\u2713", err: "!", stop: "\u25A0" };
    results.forEach(function (r, i) {
      var li = document.createElement("li");
      li.className = r.state === "err" ? "err" : r.state === "run" ? "run" : r.state === "wait" ? "wait" : "";
      var st = document.createElement("span"); st.className = "st"; st.textContent = ICON[r.state] || "";
      var tx = document.createElement("span"); tx.className = "tx"; tx.textContent = (i + 1) + ". " + r.text; tx.title = r.note ? r.text + " \u2014 " + r.note : r.text;
      var tm = document.createElement("span"); tm.className = "tm"; tm.textContent = r.note || fmtSecs(r.ms);
      li.appendChild(st); li.appendChild(tx); li.appendChild(tm);
      sList.appendChild(li);
      if (r.state === "run") li.scrollIntoView({ block: "nearest" });
    });
  }

  async function runStress(steps, pauseMs) {
    stress.running = true; stress.stop = false;
    var results = steps.map(function (t) { return { text: t, state: "wait", ms: 0, note: "" }; });
    var finished = false;
    closeStressDialog();
    sPanel.classList.remove("min");
    sPanel.style.display = "flex";
    sBtn("stop").hidden = false;
    ["log", "edit", "close"].forEach(function (n) { sBtn(n).hidden = true; });
    renderStress(results, -1, "Starting\u2026");
    try {
      if (isStreaming()) await waitIdle(STEP_TIMEOUT_MS);
      for (var i = 0; i < steps.length && !stress.stop; i++) {
        var r = results[i], text = steps[i], t0 = Date.now();
        r.state = "run"; renderStress(results, i);
        if (text.indexOf("{{CODE}}") >= 0) {
          var code = latestCode();
          if (code) used[code] = true; else r.note = "no approval code found";
          text = text.split("{{CODE}}").join(code || "000000");
        }
        var before = userCount();
        sendText(text);
        if (!(await waitFor(function () { return userCount() > before; }, 20000))) {
          r.state = stress.stop ? "stop" : "err";
          if (!stress.stop) { r.note = "not sent"; showToast("The message could not be sent. Stress test stopped.", 6000); }
          break;
        }
        var idle = await waitIdle(STEP_TIMEOUT_MS);
        r.ms = Date.now() - t0;
        if (idle === "stopped") { r.state = "stop"; break; }
        if (idle === "timeout") {
          r.state = "err"; r.note = "no answer after " + STEP_TIMEOUT_MS / 60000 + " min";
          var stopBtn = document.querySelector('[data-testid="stop-button"]');
          if (stopBtn) stopBtn.click();
        } else r.state = "ok";
        renderStress(results, i);
        if (i < steps.length - 1 && pauseMs > 0) await sleep(pauseMs);
      }
      finished = !stress.stop && results.every(function (r) { return r.state === "ok" || r.state === "err"; });
    } finally {
      stress.running = false;
      var ok = results.filter(function (r) { return r.state === "ok"; }).length;
      var bad = results.filter(function (r) { return r.state === "err"; }).length;
      var total = results.reduce(function (s, r) { return s + r.ms; }, 0);
      var summary = (finished ? "Done" : "Stopped") + " \u00B7 " + ok + " of " + results.length + " answered" +
        (bad ? " \u00B7 " + bad + " problem" + (bad > 1 ? "s" : "") : "") + (total ? " \u00B7 " + fmtSecs(total) : "");
      results.forEach(function (r) { if (r.state === "run") r.state = "stop"; });
      renderStress(results, -1, summary);
      sBtn("stop").hidden = true;
      ["log", "edit", "close"].forEach(function (n) { sBtn(n).hidden = false; });
      showToast(finished ? "Stress test finished. Download the chat log." : "Stress test stopped.", 6000);
    }
  }

  /* ---------- Start und Beobachtung ---------- */
  var pending = false;
  function refresh() {
    pending = false; ensureLayout(); scanCodes(); ensureAttach();
    if (bannerWanted && !banner.isConnected) document.body.appendChild(banner);
  }
  new MutationObserver(function () {
    if (pending) return;
    pending = true;
    setTimeout(refresh, 300);
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  function start() { if (!document.body) return setTimeout(start, 50); refresh(); loadMe(); loadSkills(); }
  start();
})();
