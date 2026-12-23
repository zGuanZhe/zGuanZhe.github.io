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

  // 8. Studio-Grade Celestial Night Sky Canvas:
  //    Diagonal Milky Way nebula mist + 3-depth spectral starfield + 4-point optical diffraction spikes +
  //    periodic graceful shooting stars + pointer-awakened gossamer constellation + click starlight ripples
  const canvas = document.getElementById("moonlight-canvas");
  if (canvas && !reducedMotion) {
    const ctx = canvas.getContext("2d");
    let w = 0, h = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let mouse = { x: -9999, y: -9999 };
    let targetPx = 0, targetPy = 0, px = 0, py = 0;
    const ripples = [];
    const clickSparks = [];
    const meteors = [];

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
        targetPx = (e.clientX / Math.max(1, w) - 0.5) * 34;
        targetPy = (e.clientY / Math.max(1, h) - 0.5) * 26;
      },
      { passive: true }
    );
    window.addEventListener("pointerleave", () => {
      mouse.x = -9999;
      mouse.y = -9999;
    });
    window.addEventListener("pointerdown", (e) => {
      if (e.target && e.target.closest && e.target.closest("a, button, input")) return;
      ripples.push({ x: e.clientX, y: e.clientY, r: 5, maxR: 140, alpha: 0.44 });
      for (let k = 0; k < 7; k++) {
        const angle = (Math.PI * 2 * k) / 7 + Math.random() * 0.5;
        const spd = 0.55 + Math.random() * 1.1;
        clickSparks.push({
          x: e.clientX,
          y: e.clientY,
          vx: Math.cos(angle) * spd,
          vy: Math.sin(angle) * spd - 0.35,
          r: 0.9 + Math.random() * 1.2,
          life: 1.0,
          decay: 0.018 + Math.random() * 0.014,
          hue: Math.random() < 0.6 ? "214, 198, 255" : "162, 206, 255",
        });
      }
    });

    // Diagonal Milky Way nebula clouds (anchored to gentle band from lower-left to upper-right)
    const nebulae = Array.from({ length: 11 }, (_, i) => {
      const t = i / 10;
      return {
        nx: 0.08 + t * 0.88 + (Math.random() - 0.5) * 0.14,
        ny: 0.86 - t * 0.78 + (Math.random() - 0.5) * 0.16,
        r: 120 + Math.random() * 190,
        depth: 0.18 + (i % 3) * 0.16,
        phase: Math.random() * Math.PI * 2,
        speed: 0.0025 + Math.random() * 0.004,
        tint: i % 3 === 0 ? [138, 102, 246] : i % 3 === 1 ? [98, 148, 252] : [178, 134, 248],
      };
    });

    // Spectral palettes mimicking real night sky temperatures
    const starPalette = [
      "236, 242, 255", // moonlit ice-white
      "198, 180, 255", // twilight lavender
      "158, 196, 255", // sapphire blue
      "218, 212, 255", // silver-violet
      "255, 236, 204", // rare warm starlight gold
    ];
    const pickSpectral = () => {
      const roll = Math.random();
      if (roll < 0.34) return starPalette[0];
      if (roll < 0.64) return starPalette[1];
      if (roll < 0.86) return starPalette[2];
      if (roll < 0.95) return starPalette[3];
      return starPalette[4];
    };

    // 3-plane parallax starfield (165 stars: far dust, mid stars, hero diffraction stars)
    const stars = [];
    const addStar = (tier) => {
      // Slightly denser near diagonal Milky Way band for organic astronomy feel
      let x = Math.random() * w;
      let y = Math.random() * h;
      if (tier === 0 && Math.random() < 0.52) {
        const t = Math.random();
        x = (0.04 + t * 0.94 + (Math.random() - 0.5) * 0.28) * w;
        y = (0.92 - t * 0.86 + (Math.random() - 0.5) * 0.26) * h;
      }
      const depth = tier === 0 ? 0.12 : tier === 1 ? 0.34 : 0.62;
      const r = tier === 0 ? 0.45 + Math.random() * 0.65 : tier === 1 ? 0.95 + Math.random() * 0.9 : 1.55 + Math.random() * 0.95;
      stars.push({
        tier,
        x,
        y,
        vx: (Math.random() - 0.5) * (tier === 0 ? 0.04 : 0.11),
        vy: -(tier === 0 ? 0.015 : 0.045) - Math.random() * (tier === 0 ? 0.025 : 0.075),
        r,
        depth,
        phase: Math.random() * Math.PI * 2,
        phase2: Math.random() * Math.PI * 2,
        speed: 0.008 + Math.random() * (tier === 2 ? 0.022 : 0.015),
        hue: pickSpectral(),
        interactive: tier >= 1,
      });
    };

    for (let i = 0; i < 96; i++) addStar(0);
    for (let i = 0; i < 55; i++) addStar(1);
    for (let i = 0; i < 14; i++) addStar(2);

    // Shooting star spawner (graceful diagonal streak across upper sky)
    let nextMeteorAt = performance.now() + 900;
    const spawnMeteor = () => {
      const fromRight = Math.random() < 0.68;
      const startX = fromRight ? w * (0.48 + Math.random() * 0.48) : w * (0.06 + Math.random() * 0.42);
      const startY = h * (0.04 + Math.random() * 0.30);
      const angle = fromRight ? Math.PI * (0.74 + Math.random() * 0.10) : Math.PI * (0.16 + Math.random() * 0.10);
      const speed = 9.5 + Math.random() * 5.5;
      meteors.push({
        x: startX,
        y: startY,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        len: 105 + Math.random() * 85,
        life: 0,
        maxLife: 38 + Math.random() * 24,
        hue: Math.random() < 0.55 ? "214, 200, 255" : "172, 210, 255",
      });
    };

    const drawDiffractionStar = (x, y, radius, rgb, alpha, glowScale) => {
      // Soft halo bloom
      const halo = ctx.createRadialGradient(x, y, 0, x, y, radius * glowScale);
      halo.addColorStop(0, `rgba(${rgb}, ${(alpha * 0.92).toFixed(3)})`);
      halo.addColorStop(0.28, `rgba(${rgb}, ${(alpha * 0.32).toFixed(3)})`);
      halo.addColorStop(1, `rgba(${rgb}, 0)`);
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(x, y, radius * glowScale, 0, Math.PI * 2);
      ctx.fill();

      // Crisp 4-point optical diffraction spikes
      const spikeLen = radius * (4.6 + alpha * 3.0);
      ctx.save();
      ctx.translate(x, y);
      for (let axis = 0; axis < 2; axis++) {
        const g = ctx.createLinearGradient(-spikeLen, 0, spikeLen, 0);
        g.addColorStop(0, `rgba(${rgb}, 0)`);
        g.addColorStop(0.42, `rgba(${rgb}, ${(alpha * 0.38).toFixed(3)})`);
        g.addColorStop(0.5, `rgba(255, 255, 255, ${(alpha * 0.95).toFixed(3)})`);
        g.addColorStop(0.58, `rgba(${rgb}, ${(alpha * 0.38).toFixed(3)})`);
        g.addColorStop(1, `rgba(${rgb}, 0)`);
        ctx.strokeStyle = g;
        ctx.lineWidth = axis === 0 ? 1.0 : 0.85;
        ctx.beginPath();
        ctx.moveTo(-spikeLen, 0);
        ctx.lineTo(spikeLen, 0);
        ctx.stroke();
        ctx.rotate(Math.PI / 2);
      }
      ctx.restore();

      // Hot pinpoint core
      ctx.fillStyle = `rgba(255, 255, 255, ${Math.min(1, alpha * 1.15).toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(x, y, radius * 0.65, 0, Math.PI * 2);
      ctx.fill();
    };

    const tick = (now) => {
      ctx.clearRect(0, 0, w, h);
      px += (targetPx - px) * 0.035;
      py += (targetPy - py) * 0.035;
      const isLight = root.getAttribute("data-theme") === "light";

      // Layer A: Subtle diagonal Milky Way cosmic mist
      for (const n of nebulae) {
        n.phase += n.speed;
        const cx = n.nx * w + px * n.depth;
        const cy = n.ny * h + py * n.depth;
        const pulse = 0.72 + 0.28 * Math.sin(n.phase);
        const alpha = (isLight ? 0.032 : 0.058) * pulse;
        const grad = ctx.createRadialGradient(cx, cy, 0, cx, cy, n.r);
        grad.addColorStop(0, `rgba(${n.tint[0]}, ${n.tint[1]}, ${n.tint[2]}, ${alpha.toFixed(4)})`);
        grad.addColorStop(0.55, `rgba(${n.tint[0]}, ${n.tint[1]}, ${n.tint[2]}, ${(alpha * 0.35).toFixed(4)})`);
        grad.addColorStop(1, `rgba(${n.tint[0]}, ${n.tint[1]}, ${n.tint[2]}, 0)`);
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cx, cy, n.r, 0, Math.PI * 2);
        ctx.fill();
      }

      // Layer B: Multi-depth parallax starfield + cursor-awakened gossamer constellation
      const linkRadius = 176;
      const nearStars = [];

      for (let i = 0; i < stars.length; i++) {
        const s = stars[i];
        s.x += s.vx;
        s.y += s.vy;
        s.phase += s.speed;
        s.phase2 += s.speed * 0.57;
        if (s.y < -14) { s.y = h + 14; s.x = Math.random() * w; }
        if (s.x < -14) s.x = w + 14;
        if (s.x > w + 14) s.x = -14;

        const sx = s.x + px * s.depth;
        const sy = s.y + py * s.depth;
        // Organic dual-harmonic scintillation
        const twinkle = 0.38 + 0.42 * Math.sin(s.phase) + 0.20 * Math.sin(s.phase2);
        const clampedTwinkle = Math.max(0.18, Math.min(1, twinkle));
        const rgb = isLight ? "96, 68, 174" : s.hue;

        if (s.tier === 2 && !isLight) {
          drawDiffractionStar(sx, sy, s.r, rgb, 0.88 * clampedTwinkle, 5.2);
        } else if (s.tier === 1) {
          const a = (isLight ? 0.32 : 0.78) * clampedTwinkle;
          if (!isLight) {
            const glow = ctx.createRadialGradient(sx, sy, 0, sx, sy, s.r * 3.4);
            glow.addColorStop(0, `rgba(${rgb}, ${(a * 0.55).toFixed(3)})`);
            glow.addColorStop(1, `rgba(${rgb}, 0)`);
            ctx.fillStyle = glow;
            ctx.beginPath();
            ctx.arc(sx, sy, s.r * 3.4, 0, Math.PI * 2);
            ctx.fill();
          }
          ctx.fillStyle = `rgba(${rgb}, ${a.toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
          ctx.fill();
        } else {
          const a = (isLight ? 0.18 : 0.52) * clampedTwinkle;
          ctx.fillStyle = `rgba(${rgb}, ${a.toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
          ctx.fill();
        }

        if (s.interactive) {
          const distM = Math.hypot(sx - mouse.x, sy - mouse.y);
          if (distM < linkRadius) {
            const proximity = 1 - distM / linkRadius;
            const fade = proximity * proximity;
            ctx.beginPath();
            ctx.moveTo(sx, sy);
            ctx.lineTo(mouse.x, mouse.y);
            ctx.strokeStyle = `rgba(${rgb}, ${(fade * (isLight ? 0.18 : 0.32)).toFixed(3)})`;
            ctx.lineWidth = 0.72;
            ctx.stroke();
            nearStars.push({ sx, sy, rgb, fade });
          }
        }
      }

      // Gossamer web between stars inside cursor pocket
      for (let i = 0; i < nearStars.length; i++) {
        const a = nearStars[i];
        for (let j = i + 1; j < nearStars.length; j++) {
          const b = nearStars[j];
          const d = Math.hypot(a.sx - b.sx, a.sy - b.sy);
          if (d < 130) {
            const alpha = (1 - d / 130) * Math.min(a.fade, b.fade) * (isLight ? 0.16 : 0.30);
            ctx.beginPath();
            ctx.moveTo(a.sx, a.sy);
            ctx.lineTo(b.sx, b.sy);
            ctx.strokeStyle = `rgba(${a.rgb}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 0.65;
            ctx.stroke();
          }
        }
      }

      // Layer C: Periodic graceful shooting stars (dark sky only)
      if (!isLight && now >= nextMeteorAt) {
        spawnMeteor();
        nextMeteorAt = now + 4800 + Math.random() * 5600;
      }
      for (let i = meteors.length - 1; i >= 0; i--) {
        const m = meteors[i];
        m.x += m.vx;
        m.y += m.vy;
        m.life += 1;
        const progress = m.life / m.maxLife;
        if (progress >= 1 || m.x < -200 || m.x > w + 200 || m.y > h + 200) {
          meteors.splice(i, 1);
          continue;
        }
        const env = Math.sin(progress * Math.PI); // smooth fade-in and fade-out
        const mag = Math.hypot(m.vx, m.vy) || 1;
        const tailX = m.x - (m.vx / mag) * m.len * (0.65 + 0.35 * env);
        const tailY = m.y - (m.vy / mag) * m.len * (0.65 + 0.35 * env);
        const grad = ctx.createLinearGradient(m.x, m.y, tailX, tailY);
        grad.addColorStop(0, `rgba(255, 255, 255, ${(0.92 * env).toFixed(3)})`);
        grad.addColorStop(0.22, `rgba(${m.hue}, ${(0.62 * env).toFixed(3)})`);
        grad.addColorStop(1, `rgba(${m.hue}, 0)`);
        ctx.strokeStyle = grad;
        ctx.lineWidth = 1.65;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(m.x, m.y);
        ctx.lineTo(tailX, tailY);
        ctx.stroke();

        // Luminous meteor head flare
        const headGlow = ctx.createRadialGradient(m.x, m.y, 0, m.x, m.y, 7);
        headGlow.addColorStop(0, `rgba(255, 255, 255, ${(0.95 * env).toFixed(3)})`);
        headGlow.addColorStop(0.45, `rgba(${m.hue}, ${(0.45 * env).toFixed(3)})`);
        headGlow.addColorStop(1, `rgba(${m.hue}, 0)`);
        ctx.fillStyle = headGlow;
        ctx.beginPath();
        ctx.arc(m.x, m.y, 7, 0, Math.PI * 2);
        ctx.fill();
      }

      // Layer D: Click water-moonlight ripples & stardust sparks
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

      for (let i = clickSparks.length - 1; i >= 0; i--) {
        const sp = clickSparks[i];
        sp.x += sp.vx;
        sp.y += sp.vy;
        sp.vx *= 0.97;
        sp.vy *= 0.97;
        sp.life -= sp.decay;
        if (sp.life <= 0) {
          clickSparks.splice(i, 1);
          continue;
        }
        const rgb = isLight ? "96, 68, 174" : sp.hue;
        ctx.fillStyle = `rgba(${rgb}, ${(sp.life * 0.85).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, sp.r * sp.life, 0, Math.PI * 2);
        ctx.fill();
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
