(() => {
  const root = document.documentElement;
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const saved = localStorage.getItem("hiyori_diary_theme");
  const initial = saved || "dark";
  root.setAttribute("data-theme", initial);

  // 1. Theme toggle with crisp Moon/Sun SVG + View Transition circular ripple reveal
  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    const moonSvg =
      '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';
    const sunSvg =
      '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>';

    const syncButton = () => {
      const isLight = root.getAttribute("data-theme") === "light";
      themeBtn.innerHTML = isLight ? `${moonSvg}<span>夜读</span>` : `${sunSvg}<span>纸面</span>`;
      themeBtn.setAttribute("aria-label", isLight ? "切换到深夜月光书房" : "切换到日间纸面书房");
    };
    syncButton();

    themeBtn.addEventListener("click", (e) => {
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      const applyTheme = () => {
        root.setAttribute("data-theme", next);
        localStorage.setItem("hiyori_diary_theme", next);
        syncButton();
      };

      if (!reducedMotion && typeof document.startViewTransition === "function") {
        const x = e.clientX || window.innerWidth / 2;
        const y = e.clientY || 0;
        const endRadius = Math.hypot(
          Math.max(x, window.innerWidth - x),
          Math.max(y, window.innerHeight - y)
        );
        const transition = document.startViewTransition(applyTheme);
        transition.ready.then(() => {
          document.documentElement.animate(
            {
              clipPath: [
                `circle(0px at ${x}px ${y}px)`,
                `circle(${endRadius}px at ${x}px ${y}px)`,
              ],
            },
            {
              duration: 520,
              easing: "cubic-bezier(0.22, 1, 0.36, 1)",
              pseudoElement: "::view-transition-new(root)",
            }
          );
        });
      } else {
        applyTheme();
      }
    });
  }

  // 2. Scroll-linked multi-stop luminous reading beam
  const beam = document.querySelector(".reading-beam");
  if (beam) {
    const syncBeam = () => {
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      beam.style.width = `${Math.min(100, Math.max(0, (window.scrollY / max) * 100)).toFixed(1)}%`;
    };
    window.addEventListener("scroll", syncBeam, { passive: true });
    syncBeam();
  }

  // 3. Whisper-soft cursor-tracking ambient aura across the open editorial page
  if (!reducedMotion) {
    window.addEventListener(
      "pointermove",
      (e) => {
        document.body.classList.add("pointer-active");
        root.style.setProperty("--cx", `${e.clientX}px`);
        root.style.setProperty("--cy", `${e.clientY}px`);
      },
      { passive: true }
    );
    window.addEventListener("pointerleave", () => {
      document.body.classList.remove("pointer-active");
    });
  }

  // 4. Collectible 3D gallery-plate parallax + pearlescent foil glare tracking
  const plate = document.querySelector(".plate-frame");
  if (plate && !reducedMotion) {
    plate.addEventListener("pointermove", (e) => {
      const r = plate.getBoundingClientRect();
      const rx = (e.clientX - r.left) / r.width;
      const ry = (e.clientY - r.top) / r.height;
      const nx = (rx - 0.5) * 2;
      const ny = (ry - 0.5) * 2;
      plate.style.setProperty("--px", `${(rx * 100).toFixed(1)}%`);
      plate.style.setProperty("--py", `${(ry * 100).toFixed(1)}%`);
      plate.style.transform = `perspective(760px) rotateY(${(nx * 7.5).toFixed(2)}deg) rotateX(${(-ny * 7.5).toFixed(2)}deg) translateY(-2px)`;
    });
    plate.addEventListener("pointerleave", () => {
      plate.style.transform = "";
    });
  }

  // 5. Interactive floating glass tooltip on 12-week constellation heatmap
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

  // 6. Scroll reveal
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

  // 7. Archive live search & tag filtering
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

  // 8. Hybrid 60fps Canvas: Moonlit Water-Bokeh + Interactive Starlight Gossamer Constellation + Click Ripple
  const canvas = document.getElementById("moonlight-canvas");
  if (canvas && !reducedMotion) {
    const ctx = canvas.getContext("2d");
    let w = 0, h = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let mouse = { x: -9999, y: -9999 };
    let targetPx = 0, targetPy = 0, px = 0, py = 0;
    const ripples = [];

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
    window.addEventListener(
      "pointermove",
      (e) => {
        mouse.x = e.clientX;
        mouse.y = e.clientY;
        targetPx = (e.clientX / Math.max(1, w) - 0.5) * 26;
        targetPy = (e.clientY / Math.max(1, h) - 0.5) * 20;
      },
      { passive: true }
    );
    window.addEventListener("pointerleave", () => {
      mouse.x = -9999;
      mouse.y = -9999;
    });
    window.addEventListener("pointerdown", (e) => {
      if (e.target && e.target.closest && e.target.closest("a, button, input")) return;
      ripples.push({ x: e.clientX, y: e.clientY, r: 6, maxR: 135, alpha: 0.42 });
    });

    // Soft layered moonlit bokeh blooms
    const orbs = Array.from({ length: 10 }, (_, i) => ({
      x: Math.random() * w,
      y: Math.random() * h,
      r: 55 + Math.random() * 115,
      vx: (Math.random() - 0.5) * 0.12,
      vy: -0.04 - Math.random() * 0.08,
      depth: 0.35 + (i % 4) * 0.22,
      phase: Math.random() * Math.PI * 2,
      speed: 0.004 + Math.random() * 0.006,
      tint: i % 2 === 0 ? [154, 122, 248] : [118, 162, 250],
    }));

    // Twinkling starlight nodes that weave gossamer threads strictly near the live cursor
    const stars = Array.from({ length: 56 }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      vx: (Math.random() - 0.5) * 0.15,
      vy: -0.04 - Math.random() * 0.12,
      r: 0.75 + Math.random() * 1.45,
      phase: Math.random() * Math.PI * 2,
      speed: 0.009 + Math.random() * 0.016,
      hue: Math.random() < 0.58 ? "192, 170, 255" : "152, 192, 255",
    }));

    const tick = () => {
      ctx.clearRect(0, 0, w, h);
      px += (targetPx - px) * 0.035;
      py += (targetPy - py) * 0.035;
      const isLight = root.getAttribute("data-theme") === "light";

      // Layer A: Soft ambient water-moonlight bokeh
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
        const alpha = (isLight ? 0.045 : 0.068) * pulse;
        const grad = ctx.createRadialGradient(cx, cy, 0, cx, cy, o.r);
        grad.addColorStop(0, `rgba(${o.tint[0]}, ${o.tint[1]}, ${o.tint[2]}, ${alpha.toFixed(4)})`);
        grad.addColorStop(1, `rgba(${o.tint[0]}, ${o.tint[1]}, ${o.tint[2]}, 0)`);
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cx, cy, o.r, 0, Math.PI * 2);
        ctx.fill();
      }

      // Layer B: Starlight particles + pointer-awakened gossamer constellation threads
      const baseAlpha = isLight ? 0.34 : 0.72;
      const linkRadius = 168;
      const nearStars = [];

      for (let i = 0; i < stars.length; i++) {
        const s = stars[i];
        s.x += s.vx;
        s.y += s.vy;
        s.phase += s.speed;
        if (s.y < -12) { s.y = h + 12; s.x = Math.random() * w; }
        if (s.x < -12) s.x = w + 12;
        if (s.x > w + 12) s.x = -12;

        const sx = s.x + px * 0.22;
        const sy = s.y + py * 0.22;
        const twinkle = 0.42 + 0.58 * Math.sin(s.phase);
        const rgb = isLight ? "96, 68, 174" : s.hue;

        ctx.beginPath();
        ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${(baseAlpha * twinkle).toFixed(3)})`;
        ctx.fill();

        const distM = Math.hypot(sx - mouse.x, sy - mouse.y);
        if (distM < linkRadius) {
          const proximity = 1 - distM / linkRadius;
          const fade = proximity * proximity;
          ctx.beginPath();
          ctx.moveTo(sx, sy);
          ctx.lineTo(mouse.x, mouse.y);
          ctx.strokeStyle = `rgba(${rgb}, ${(fade * (isLight ? 0.18 : 0.30)).toFixed(3)})`;
          ctx.lineWidth = 0.72;
          ctx.stroke();
          nearStars.push({ sx, sy, rgb, fade });
        }
      }

      // Connect nearby stars within the pointer constellation pocket
      for (let i = 0; i < nearStars.length; i++) {
        const a = nearStars[i];
        for (let j = i + 1; j < nearStars.length; j++) {
          const b = nearStars[j];
          const d = Math.hypot(a.sx - b.sx, a.sy - b.sy);
          if (d < 124) {
            const alpha = (1 - d / 124) * Math.min(a.fade, b.fade) * (isLight ? 0.16 : 0.28);
            ctx.beginPath();
            ctx.moveTo(a.sx, a.sy);
            ctx.lineTo(b.sx, b.sy);
            ctx.strokeStyle = `rgba(${a.rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.65;
            ctx.stroke();
          }
        }
      }

      // Layer C: Gentle moonlit water-ripple rings on background click
      for (let i = ripples.length - 1; i >= 0; i--) {
        const rp = ripples[i];
        rp.r += (rp.maxR - rp.r) * 0.065 + 0.9;
        rp.alpha *= 0.945;
        if (rp.alpha < 0.012 || rp.r >= rp.maxR) {
          ripples.splice(i, 1);
          continue;
        }
        const rgb = isLight ? "96, 68, 174" : "196, 178, 255";
        ctx.beginPath();
        ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${rgb}, ${rp.alpha.toFixed(3)})`;
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  // 9. Keyboard prev/next on reading pages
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
