// Apply the saved palette before the first paint, even on nested post pages.
const root = document.documentElement;
try {
  root.dataset.theme = localStorage.getItem("theme") || "light";
} catch {
  root.dataset.theme = "light";
}

document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector(".theme-toggle");
  toggle.hidden = false;
  toggle.setAttribute("aria-pressed", root.dataset.theme === "dark");

  toggle.addEventListener("click", () => {
    const dark = root.dataset.theme !== "dark";
    root.dataset.theme = dark ? "dark" : "light";
    toggle.setAttribute("aria-pressed", dark);
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch {
      // Browsing with storage disabled still supports switching this page.
    }
  });
});
