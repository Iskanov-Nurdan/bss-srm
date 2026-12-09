// Применяет тему до отрисовки (синхронно, без мигания). Логика совпадает с src/stores/ui.ts:
// по умолчанию светлая, ключ crm-theme, значения light | dark | system.
(function () {
  try {
    var t = localStorage.getItem("crm-theme");
    var dark = t === "dark" || (t === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    if (dark) document.documentElement.classList.add("dark");
  } catch (e) {}
})();
