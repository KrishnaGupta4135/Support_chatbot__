// Theme handling + Lucide icon initialization. Loaded on every page.
(function () {
  const KEY = "support_chatbot_theme";
  const root = document.documentElement;

  function apply(theme) {
    if (theme === "dark") root.classList.add("dark");
    else root.classList.remove("dark");
  }

  const stored = localStorage.getItem(KEY);
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  apply(stored || (prefersDark ? "dark" : "light"));

  window.toggleTheme = function () {
    const next = root.classList.contains("dark") ? "light" : "dark";
    localStorage.setItem(KEY, next);
    apply(next);
    if (window.lucide) window.lucide.createIcons();
  };

  function renderIcons() {
    if (window.lucide) window.lucide.createIcons();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", renderIcons);
  } else {
    renderIcons();
  }

  window.renderIcons = renderIcons;
})();
