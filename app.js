(() => {
  const root = document.documentElement;
  const saved = localStorage.getItem("hiyori_diary_theme");
  // Default to moonlit starlight study ("dark") to match Hiyori's twilight aesthetic.
  const initial = saved || "dark";
  root.setAttribute("data-theme", initial);

  const toggleBtn = document.getElementById("theme-toggle");
  if (toggleBtn) {
    const syncIcon = () => {
      const isLight = root.getAttribute("data-theme") === "light";
      toggleBtn.setAttribute("aria-label", isLight ? "切换到星夜书房" : "切换到日间纸面");
      toggleBtn.innerHTML = isLight
        ? '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'
        : '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>';
    };
    syncIcon();
    toggleBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      localStorage.setItem("hiyori_diary_theme", next);
      syncIcon();
    });
  }

  // 1. Scroll-linked reading progress beam
  const progressBar = document.querySelector(".reading-progress");
  if (progressBar) {
    const updateProgress = () => {
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const pct = Math.min(100, Math.max(0, (window.scrollY / max) * 100));
      progressBar.style.width = `${pct.toFixed(1)}%`;
    };
    window.addEventListener("scroll", updateProgress, { passive: true });
    updateProgress();
  }

  // 2. Cursor-tracking ambient spotlight on glass surfaces
  document.querySelectorAll(".glass-surface").forEach((el) => {
    el.addEventListener("pointermove", (e) => {
      const rect = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - rect.left}px`);
      el.style.setProperty("--my", `${e.clientY - rect.top}px`);
    });
  });

  // 3. Subtle 3D perspective tilt on Hiyori's celestial medallion
  const medallion = document.querySelector(".medallion-wrap");
  if (medallion && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    medallion.addEventListener("pointermove", (e) => {
      const r = medallion.getBoundingClientRect();
      const nx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      const ny = ((e.clientY - r.top) / r.height - 0.5) * 2;
      medallion.style.transform = `perspective(420px) rotateY(${(nx * 14).toFixed(1)}deg) rotateX(${(-ny * 14).toFixed(1)}deg) scale(1.04)`;
    });
    medallion.addEventListener("pointerleave", () => {
      medallion.style.transform = "";
    });
  }

  // 4. Interactive floating glass tooltip on constellation heatmap
  const cells = document.querySelectorAll(".heat-cell[data-tip]");
  if (cells.length) {
    const tip = document.createElement("div");
    tip.className = "heat-tooltip";
    document.body.appendChild(tip);

    cells.forEach((cell) => {
      cell.addEventListener("pointerenter", () => {
        const date = cell.getAttribute("data-date") || "";
        const text = cell.getAttribute("data-tip") || "";
        tip.innerHTML = `<span class="heat-tooltip-date">${date}</span><span>${text}</span>`;
        const r = cell.getBoundingClientRect();
        tip.style.left = `${r.left + r.width / 2}px`;
        tip.style.top = `${r.top}px`;
        tip.classList.add("visible");
      });
      cell.addEventListener("pointerleave", () => {
        tip.classList.remove("visible");
      });
    });
  }

  // 5. Staggered scroll-reveal
  const reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && reveals.length) {
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("in-view");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add("in-view"));
  }

  // 6. Archive live search & tag filtering
  const filterBtns = document.querySelectorAll(".filter-btn");
  const searchInput = document.getElementById("archive-search");
  const items = document.querySelectorAll(".entry-item[data-tags]");
  let activeTag = "all";

  const applyArchiveFilter = () => {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    items.forEach((item) => {
      const tags = (item.getAttribute("data-tags") || "").split(",");
      const haystack = (item.textContent || "").toLowerCase();
      const matchTag = activeTag === "all" || tags.includes(activeTag);
      const matchSearch = !q || haystack.includes(q);
      item.style.display = matchTag && matchSearch ? "" : "none";
    });
  };

  filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTag = btn.getAttribute("data-tag") || "all";
      filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
      applyArchiveFilter();
    });
  });
  if (searchInput) {
    searchInput.addEventListener("input", applyArchiveFilter);
  }

  // 7. Interactive 60fps Starlight & Moonlit Constellation Canvas
  const canvas = document.getElementById("starlight-canvas");
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (canvas && !reducedMotion) {
    const ctx = canvas.getContext("2d");
    let width = 0;
    let height = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let mouse = { x: -9999, y: -9999 };
    const count = 64;
    const stars = [];

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", (e) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
    }, { passive: true });
    window.addEventListener("pointerleave", () => {
      mouse.x = -9999;
      mouse.y = -9999;
    });

    for (let i = 0; i < count; i++) {
      stars.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.16,
        vy: -0.05 - Math.random() * 0.14,
        r: 0.8 + Math.random() * 1.7,
        phase: Math.random() * Math.PI * 2,
        speed: 0.008 + Math.random() * 0.015,
        hue: Math.random() < 0.55 ? "186, 162, 255" : "156, 194, 255",
      });
    }

    const tick = () => {
      ctx.clearRect(0, 0, width, height);
      const isLight = root.getAttribute("data-theme") === "light";
      const baseAlpha = isLight ? 0.34 : 0.72;

      for (let i = 0; i < stars.length; i++) {
        const s = stars[i];
        s.x += s.vx;
        s.y += s.vy;
        s.phase += s.speed;
        if (s.y < -12) { s.y = height + 12; s.x = Math.random() * width; }
        if (s.x < -12) s.x = width + 12;
        if (s.x > width + 12) s.x = -12;

        const twinkle = 0.45 + 0.55 * Math.sin(s.phase);
        const rgb = isLight ? "104, 72, 184" : s.hue;
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${(baseAlpha * twinkle).toFixed(3)})`;
        ctx.fill();

        // Subtle constellation filament near cursor
        const dxm = s.x - mouse.x;
        const dym = s.y - mouse.y;
        const distM = Math.hypot(dxm, dym);
        if (distM < 170) {
          ctx.beginPath();
          ctx.moveTo(s.x, s.y);
          ctx.lineTo(mouse.x, mouse.y);
          ctx.strokeStyle = `rgba(${rgb}, ${((1 - distM / 170) * (isLight ? 0.16 : 0.28)).toFixed(3)})`;
          ctx.lineWidth = 0.75;
          ctx.stroke();

          for (let j = i + 1; j < stars.length; j++) {
            const o = stars[j];
            const d = Math.hypot(s.x - o.x, s.y - o.y);
            if (d < 120) {
              ctx.beginPath();
              ctx.moveTo(s.x, s.y);
              ctx.lineTo(o.x, o.y);
              ctx.strokeStyle = `rgba(${rgb}, ${((1 - d / 120) * (isLight ? 0.12 : 0.22)).toFixed(3)})`;
              ctx.lineWidth = 0.65;
              ctx.stroke();
            }
          }
        }
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  // 8. Keyboard prev/next on reading pages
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
