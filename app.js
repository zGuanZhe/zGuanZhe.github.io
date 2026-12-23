(() => {
  const root = document.documentElement;
  const saved = localStorage.getItem("hiyori_diary_theme");
  const initial = saved || "dark";
  root.setAttribute("data-theme", initial);

  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    const syncLabel = () => {
      const isLight = root.getAttribute("data-theme") === "light";
      themeBtn.textContent = isLight ? "夜读" : "纸面";
      themeBtn.setAttribute("aria-label", isLight ? "切换到深夜月光主题" : "切换到日间纸面主题");
    };
    syncLabel();
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      localStorage.setItem("hiyori_diary_theme", next);
      syncLabel();
    });
  }

  // Hairline scroll reading progress
  const beam = document.querySelector(".reading-beam");
  if (beam) {
    const syncBeam = () => {
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      beam.style.width = `${Math.min(100, Math.max(0, (window.scrollY / max) * 100)).toFixed(1)}%`;
    };
    window.addEventListener("scroll", syncBeam, { passive: true });
    syncBeam();
  }

  // Restrained 3D gallery-plate parallax on Hiyori portrait
  const plate = document.querySelector(".plate-frame");
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (plate && !reducedMotion) {
    plate.addEventListener("pointermove", (e) => {
      const r = plate.getBoundingClientRect();
      const nx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      const ny = ((e.clientY - r.top) / r.height - 0.5) * 2;
      plate.style.transform = `perspective(700px) rotateY(${(nx * 5.5).toFixed(2)}deg) rotateX(${(-ny * 5.5).toFixed(2)}deg)`;
    });
    plate.addEventListener("pointerleave", () => {
      plate.style.transform = "";
    });
  }

  // Floating tooltip on 12-week mood matrix
  const cells = document.querySelectorAll(".heat-cell[data-tip]");
  if (cells.length) {
    const tip = document.createElement("div");
    tip.className = "heat-tooltip";
    document.body.appendChild(tip);
    cells.forEach((cell) => {
      cell.addEventListener("pointerenter", () => {
        tip.innerHTML = `<span class="heat-tooltip-date">${cell.getAttribute("data-date") || ""}</span><span>${cell.getAttribute("data-tip") || ""}</span>`;
        const r = cell.getBoundingClientRect();
        tip.style.left = `${r.left + r.width / 2}px`;
        tip.style.top = `${r.top}px`;
        tip.classList.add("visible");
      });
      cell.addEventListener("pointerleave", () => tip.classList.remove("visible"));
    });
  }

  // Gentle scroll reveal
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
      { threshold: 0.05 }
    );
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add("in-view"));
  }

  // Archive search + tag filter
  const searchInput = document.getElementById("archive-search");
  const filterBtns = document.querySelectorAll(".filter-btn");
  const rows = document.querySelectorAll(".ledger-row[data-tags]");
  let activeTag = "all";
  const filterArchive = () => {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    rows.forEach((row) => {
      const tags = (row.getAttribute("data-tags") || "").split(",");
      const text = (row.textContent || "").toLowerCase();
      row.style.display = (activeTag === "all" || tags.includes(activeTag)) && (!q || text.includes(q)) ? "" : "none";
    });
  };
  filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTag = btn.getAttribute("data-tag") || "all";
      filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
      filterArchive();
    });
  });
  if (searchInput) searchInput.addEventListener("input", filterArchive);

  // Ethereal Moonlit Water-Light Bokeh Canvas (echoing rh2.png poolside moonlight, zero spiderweb clutter)
  const canvas = document.getElementById("moonlight-canvas");
  if (canvas && !reducedMotion) {
    const ctx = canvas.getContext("2d");
    let w = 0, h = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let targetPx = 0, targetPy = 0, px = 0, py = 0;

    const resize = () => {
      w = window.innerWidth;
      h = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", (e) => {
      targetPx = (e.clientX / Math.max(1, w) - 0.5) * 28;
      targetPy = (e.clientY / Math.max(1, h) - 0.5) * 22;
    }, { passive: true });

    // Soft layered moonlit bokeh orbs + delicate distant starlight motes
    const orbs = Array.from({ length: 14 }, (_, i) => ({
      x: Math.random() * w,
      y: Math.random() * h,
      r: 42 + Math.random() * 110,
      vx: (Math.random() - 0.5) * 0.14,
      vy: -0.06 - Math.random() * 0.10,
      depth: 0.35 + (i % 4) * 0.25,
      phase: Math.random() * Math.PI * 2,
      speed: 0.004 + Math.random() * 0.007,
      tint: i % 2 === 0 ? [154, 122, 248] : [118, 162, 250],
    }));

    const motes = Array.from({ length: 28 }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      r: 0.7 + Math.random() * 1.3,
      vy: -0.04 - Math.random() * 0.09,
      phase: Math.random() * Math.PI * 2,
      speed: 0.012 + Math.random() * 0.018,
    }));

    const tick = () => {
      ctx.clearRect(0, 0, w, h);
      px += (targetPx - px) * 0.035;
      py += (targetPy - py) * 0.035;
      const isLight = root.getAttribute("data-theme") === "light";

      for (const o of orbs) {
        o.x += o.vx;
        o.y += o.vy;
        o.phase += o.speed;
        if (o.y < -o.r * 1.4) { o.y = h + o.r * 1.2; o.x = Math.random() * w; }
        if (o.x < -o.r * 1.4) o.x = w + o.r;
        if (o.x > w + o.r * 1.4) o.x = -o.r;

        const cx = o.x + px * o.depth;
        const cy = o.y + py * o.depth;
        const pulse = 0.65 + 0.35 * Math.sin(o.phase);
        const alpha = (isLight ? 0.048 : 0.062) * pulse;
        const grad = ctx.createRadialGradient(cx, cy, 0, cx, cy, o.r);
        grad.addColorStop(0, `rgba(${o.tint[0]}, ${o.tint[1]}, ${o.tint[2]}, ${alpha.toFixed(4)})`);
        grad.addColorStop(1, `rgba(${o.tint[0]}, ${o.tint[1]}, ${o.tint[2]}, 0)`);
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cx, cy, o.r, 0, Math.PI * 2);
        ctx.fill();
      }

      for (const m of motes) {
        m.y += m.vy;
        m.phase += m.speed;
        if (m.y < -8) { m.y = h + 8; m.x = Math.random() * w; }
        const a = (isLight ? 0.22 : 0.48) * (0.35 + 0.65 * Math.sin(m.phase));
        ctx.fillStyle = isLight ? `rgba(94, 65, 163, ${a.toFixed(3)})` : `rgba(214, 200, 255, ${a.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(m.x + px * 0.4, m.y + py * 0.4, m.r, 0, Math.PI * 2);
        ctx.fill();
      }

      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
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
