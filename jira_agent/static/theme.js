/* Übernimmt den Hell/Dunkel-Modus der Chat-UI für Einstellungen und Guide (siehe theme.css).
   Im Overlay gilt die Klasse "dark" der Chat-Seite; als eigener Tab zählt die gespeicherte Wahl
   (localStorage "theme") bzw. die Systemeinstellung. */
(function () {
  var root = document.documentElement;
  var media = window.matchMedia("(prefers-color-scheme: dark)");

  function chatPage() {
    try { return window.parent !== window ? window.parent.document.documentElement : null; } catch (e) { return null; }
  }
  function isDark() {
    var chat = chatPage();
    if (chat) return chat.classList.contains("dark");
    var saved = null;
    try { saved = localStorage.getItem("theme"); } catch (e) {}
    return saved === "dark" || (saved !== "light" && media.matches);
  }
  function apply() { root.classList.toggle("dark", isDark()); }

  apply();
  media.addEventListener("change", apply);
  var chat = chatPage();
  if (chat) new MutationObserver(apply).observe(chat, { attributes: true, attributeFilter: ["class"] });
})();
