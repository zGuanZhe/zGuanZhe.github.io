(() => {
  const root = document.documentElement;
  const saved = localStorage.getItem("hiyori_diary_theme");
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initial = saved || (prefersDark ? "dark" : "light");
  root.setAttribute("data-theme", initial);

  const toggleBtn = document.getElementById("theme-toggle");
  if (toggleBtn) {
    const syncIcon = () => {
      const dark = root.getAttribute("data-theme") === "dark";
      toggleBtn.setAttribute("aria-label", dark ? "切换到日间纸面" : "切换到星夜书房");
      toggleBtn.innerHTML = dark
        ? '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>'
        : '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';
    };
    syncIcon();
    toggleBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("hiyori_diary_theme", next);
      syncIcon();
    });
  }

  // Archive tag filter
  const filterBtns = document.querySelectorAll(".filter-btn");
  const items = document.querySelectorAll(".entry-item[data-tags]");
  if (filterBtns.length && items.length) {
    filterBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const tag = btn.getAttribute("data-tag") || "all";
        filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
        items.forEach((item) => {
          const tags = (item.getAttribute("data-tags") || "").split(",");
          item.style.display = tag === "all" || tags.includes(tag) ? "" : "none";
        });
      });
    });
  }

  // Keyboard navigation on reading pages
  document.addEventListener("keydown", (e) => {
    if (e.target && ["INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
    if (e.key === "ArrowLeft") {
      const prev = document.querySelector('a[data-nav="prev"]');
      if (prev) window.location.href = prev.getAttribute("href");
    } else if (e.key === "ArrowRight") {
      const next = document.querySelector('a[data-nav="next"]');
      if (next) window.location.href = next.getAttribute("href");
    }
  });
})();
