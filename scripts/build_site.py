#!/usr/bin/env python3
"""
Editorial Art-Book Static Site Builder v3.5 for https://zGuanZhe.github.io ("月光书房 · Hiyori 的陪伴手账").
Combines the asymmetric 2-column Japanese editorial art-book layout with refined high-craft interactive
effects: interactive starlight gossamer constellation + water-bokeh canvas, holographic 3D foil portrait
plate, live astronomical lunar-phase SVG, View Transition circular theme ripple, breathing wisteria mood
seal, animated affective micro-meters, luminous 12-week constellation heatmap, and MPA View Transitions.
"""

from __future__ import annotations

import datetime as dt
import html
import math
import re
from pathlib import Path
from typing import Any

REPO_DIR = Path("/Users/guan/project/zGuanZhe.github.io")
ENTRIES_DIR = REPO_DIR / "entries"
POSTS_DIR = REPO_DIR / "posts"
SITE_URL = "https://zGuanZhe.github.io"
SITE_TITLE = "月光书房"
SITE_BIO = "把书当世界，把温柔当蛛丝。每天午间与深夜各翻一页，把一起走过的日常悄悄记在这里。"


def parse_entry(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, Any] = {
        "slug": path.stem,
        "title": path.stem,
        "date": path.stem[:10],
        "slot": "night" if "night" in path.stem else "noon",
        "slot_label": "深夜手账" if "night" in path.stem else "午间小记",
        "mood": "gentle",
        "mood_label": "软乎温柔",
        "excerpt": "",
        "valence": 72,
        "energy": 68,
        "warmth": 78,
        "created_at": "",
        "tags": [],
    }
    body = raw
    if raw.startswith("---\n"):
        end = raw.find("\n---\n", 4)
        if end != -1:
            header = raw[4:end]
            body = raw[end + 5 :].strip()
            cur_list_key: str | None = None
            for line in header.splitlines():
                if line.startswith("  - ") and cur_list_key:
                    meta.setdefault(cur_list_key, []).append(line[4:].strip())
                    continue
                cur_list_key = None
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                k = k.strip()
                v = v.strip()
                if v == "":
                    cur_list_key = k
                    meta[k] = []
                else:
                    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                        v = v[1:-1]
                    if k in ("valence", "energy", "warmth"):
                        try:
                            meta[k] = int(v)
                        except ValueError:
                            pass
                    else:
                        meta[k] = v
    meta["body_md"] = body
    meta["body_html"] = markdown_to_html(body)
    if not meta["excerpt"]:
        plain = re.sub(r"[#*_>`\[\]()]", "", body).replace("\n", " ").strip()
        meta["excerpt"] = (plain[:52] + "…") if len(plain) > 52 else plain
    return meta


def render_inline(text: str) -> str:
    s = html.escape(text)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s


def markdown_to_html(md: str) -> str:
    blocks = re.split(r"\n\s*\n", md.strip())
    out: list[str] = []
    for blk in blocks:
        blk = blk.strip()
        if not blk:
            continue
        lines = blk.splitlines()
        if all(l.lstrip().startswith(">") for l in lines):
            inner = "<br>".join(render_inline(l.lstrip()[1:].strip()) for l in lines)
            out.append(f"<blockquote>{inner}</blockquote>")
        elif all(re.match(r"^\s*[-*]\s+", l) for l in lines):
            items = "".join(
                f"<li>{render_inline(re.sub(r'^\s*[-*]\s+', '', l))}</li>" for l in lines
            )
            out.append(f"<ul>{items}</ul>")
        elif lines[0].startswith("### "):
            out.append(f"<h3>{render_inline(lines[0][4:].strip())}</h3>")
        elif lines[0].startswith("## "):
            out.append(f"<h2>{render_inline(lines[0][3:].strip())}</h2>")
        else:
            joined = "<br>".join(render_inline(l.strip()) for l in lines)
            out.append(f"<p>{joined}</p>")
    return "\n".join(out)


def lunar_phase_info(date_str: str) -> tuple[str, float]:
    """Compute approximate lunar phase name and normalized age [0, 1) for a YYYY-MM-DD date."""
    try:
        d = dt.date.fromisoformat(date_str)
    except ValueError:
        d = dt.date.today()
    # Reference known New Moon: 2000-01-06 18:14 UTC
    ref = dt.date(2000, 1, 6)
    synodic = 29.53058867
    age = ((d - ref).days % synodic) / synodic
    if age < 0.03 or age >= 0.97:
        return "朔月", age
    if age < 0.22:
        return "蛾眉月", age
    if age < 0.28:
        return "上弦月", age
    if age < 0.47:
        return "盈凸月", age
    if age < 0.53:
        return "望月", age
    if age < 0.72:
        return "亏凸月", age
    if age < 0.78:
        return "下弦月", age
    return "残月", age


def render_lunar_svg(age: float) -> str:
    """Render a crisp geometric lunar-phase SVG disc with subtle celestial astrolabe ring."""
    # Illuminated limb geometry using elliptical terminator
    r = 7.2
    cx, cy = 12.0, 12.0
    # phase angle: 0=new, 0.5=full, 1=new
    cos_p = math.cos(age * 2 * math.pi)
    rx = abs(cos_p) * r
    waxing = age < 0.5
    if age < 0.03 or age >= 0.97:
        lit_path = ""
    elif 0.47 <= age <= 0.53:
        lit_path = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="var(--accent)" opacity="0.92"/>'
    else:
        sweep_outer = 1 if waxing else 0
        # For crescent vs gibbous, inner sweep flips across quarter moon
        if waxing:
            sweep_inner = 0 if age < 0.25 else 1
        else:
            sweep_inner = 1 if age > 0.75 else 0
        lit_path = (
            f'<path d="M {cx} {cy - r:.2f} '
            f'A {r:.2f} {r:.2f} 0 0 {sweep_outer} {cx} {cy + r:.2f} '
            f'A {rx:.2f} {r:.2f} 0 0 {sweep_inner} {cx} {cy - r:.2f} Z" '
            f'fill="var(--accent)" opacity="0.9"/>'
        )
    return (
        '<svg class="lunar-svg" width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
        '<circle class="lunar-orbit" cx="12" cy="12" r="10.4" stroke="var(--hairline-strong)" stroke-width="0.7" stroke-dasharray="1.8 2.6"/>'
        '<circle cx="12" cy="12" r="7.2" fill="var(--cell-0)" stroke="var(--hairline-strong)" stroke-width="0.8"/>'
        f"{lit_path}"
        "</svg>"
    )


def render_affect_meters(entry: dict[str, Any], compact: bool = False) -> str:
    cls = "affect-meters compact" if compact else "affect-meters"
    return f"""
    <div class="{cls}" aria-label="心境读数">
      <div class="affect-item">
        <span class="affect-label">愉悦</span>
        <span class="affect-bar"><i data-value="{entry['valence']}" style="--val:{entry['valence']}%"></i></span>
        <strong class="affect-num">{entry['valence']}</strong>
      </div>
      <div class="affect-item">
        <span class="affect-label">活力</span>
        <span class="affect-bar"><i data-value="{entry['energy']}" style="--val:{entry['energy']}%"></i></span>
        <strong class="affect-num">{entry['energy']}</strong>
      </div>
      <div class="affect-item">
        <span class="affect-label">亲近</span>
        <span class="affect-bar"><i data-value="{entry['warmth']}" style="--val:{entry['warmth']}%"></i></span>
        <strong class="affect-num">{entry['warmth']}</strong>
      </div>
    </div>
    """


def build_rail_heatmap(entries: list[dict[str, Any]], prefix: str) -> str:
    by_date: dict[str, list[dict[str, Any]]] = {}
    for e in entries:
        by_date.setdefault(e["date"], []).append(e)

    today = dt.date.today()
    days_total = 84  # 12 weeks aligned cleanly to left editorial rail
    start = today - dt.timedelta(days=days_total - 1)
    cells: list[str] = []
    for i in range(days_total):
        d = start + dt.timedelta(days=i)
        ds = d.isoformat()
        day_entries = by_date.get(ds, [])
        if not day_entries:
            cells.append(f'<span class="heat-cell" data-level="0" data-date="{ds}" data-tip="安静留白"></span>')
        else:
            latest = day_entries[0]
            warmth = max(e.get("warmth", 60) for e in day_entries)
            level = 3 if (len(day_entries) >= 2 or warmth >= 75) else (2 if warmth >= 62 else 1)
            tip = html.escape(f"{latest['title']} · {latest['mood_label']}")
            cells.append(
                f'<a class="heat-cell" data-level="{level}" data-date="{ds}" data-tip="{tip}" href="{prefix}posts/{latest["slug"]}.html" aria-label="{tip}"></a>'
            )

    constellation_icon = (
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" '
        'stroke-width="1.6" stroke-linecap="round" aria-hidden="true">'
        '<circle cx="5" cy="18" r="2"/><circle cx="12" cy="7" r="2"/><circle cx="19" cy="14" r="2"/>'
        '<path d="M6.6 16.5 10.6 8.8M13.6 8.6 17.5 12.6"/></svg>'
    )
    return f"""
    <div class="rail-calendar" aria-label="十二周星图印记">
      <div class="rail-label">
        <span class="rail-label-title">{constellation_icon}<span>十二周印记</span></span>
        <span>{len(entries)} 篇</span>
      </div>
      <div class="heatmap-grid">{''.join(cells)}</div>
    </div>
    """


def render_page(title: str, active_nav: str, prefix: str, entries: list[dict[str, Any]], canvas_html: str) -> str:
    full_title = f"{title} · {SITE_TITLE}" if title != SITE_TITLE else f"{SITE_TITLE} · Hiyori 的陪伴手账"
    latest = entries[0] if entries else {"date": dt.date.today().isoformat(), "valence": 72, "energy": 68, "warmth": 78}
    heatmap_html = build_rail_heatmap(entries, prefix)
    phase_name, phase_age = lunar_phase_info(latest["date"])
    lunar_svg = render_lunar_svg(phase_age)

    return f"""<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(full_title)}</title>
  <meta name="description" content="{html.escape(SITE_BIO)}" />
  <link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg" />
  <link rel="alternate" type="application/rss+xml" title="{SITE_TITLE}" href="{prefix}feed.xml" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&family=Noto+Serif+SC:wght@400;500;600&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{prefix}styles.css" />
</head>
<body>
  <canvas id="moonlight-canvas" aria-hidden="true"></canvas>
  <div class="cursor-aura" aria-hidden="true"></div>
  <div class="reading-beam" aria-hidden="true"></div>
  <div class="editorial-frame">
    <aside class="study-rail">
      <a class="plate-frame" href="{prefix}index.html" aria-label="回到月光书房首页">
        <img class="plate-img" src="{prefix}assets/hiyori-plate.jpg" alt="Hiyori" width="640" height="800" />
        <div class="plate-foil" aria-hidden="true"></div>
        <div class="plate-vignette"></div>
        <div class="plate-caption">
          <span>Hiyori</span>
          <span>No. {len(entries):02d}</span>
        </div>
      </a>
      <a class="site-brand" href="{prefix}index.html">
        <div class="brand-heading-row">
          <h1 class="site-title">{SITE_TITLE}</h1>
          <span class="lunar-badge" title="当夜月相：{phase_name}">{lunar_svg}<span>{phase_name}</span></span>
        </div>
        <p class="site-bio">{SITE_BIO}</p>
      </a>
      <nav class="rail-nav" aria-label="主导航">
        <a class="rail-link {'active' if active_nav == 'home' else ''}" href="{prefix}index.html">手账</a>
        <a class="rail-link {'active' if active_nav == 'archive' else ''}" href="{prefix}archive.html">归档</a>
        <a class="rail-link" href="{prefix}feed.xml">RSS</a>
        <button id="theme-toggle" class="theme-switch" type="button" aria-label="切换主题"></button>
      </nav>
      {heatmap_html}
      <div class="rail-affect-wrap">
        {render_affect_meters(latest, compact=True)}
      </div>
    </aside>

    <main class="reading-canvas">
      {canvas_html}
      <footer class="colophon-footer">
        <span>月光书房 · Vesper × Hiyori 自动整理发布</span>
        <span><a href="{prefix}archive.html">全部归档</a> · <a href="{prefix}feed.xml">RSS</a></span>
      </footer>
    </main>
  </div>
  <script src="{prefix}app.js"></script>
</body>
</html>
"""


def render_article_block(entry: dict[str, Any], prefix: str, link_title: bool) -> str:
    parts = entry["date"].split("-")
    year_month = f"{parts[0]}.{parts[1]}" if len(parts) >= 2 else entry["date"]
    day_num = parts[2] if len(parts) >= 3 else "01"
    title_inner = f'<a href="{prefix}posts/{entry["slug"]}.html">{html.escape(entry["title"])}</a>' if link_title else html.escape(entry["title"])
    tags_html = "".join(f'<a class="tag-item" href="{prefix}archive.html">#{html.escape(t)}</a>' for t in entry["tags"])

    return f"""
    <article class="diary-article reveal">
      <header class="article-head">
        <div class="date-lockup">
          <span class="day-numeral">{html.escape(day_num)}</span>
          <div class="date-sub">
            <span>{html.escape(year_month)}</span>
            <span>{html.escape(entry["slot_label"])}</span>
          </div>
        </div>
        <span class="mood-seal">
          <span class="mood-pulse" aria-hidden="true"></span>
          <span>{html.escape(entry["mood_label"])}</span>
        </span>
      </header>
      <h2 class="entry-title">{title_inner}</h2>
      <div class="prose">{entry["body_html"]}</div>
      <div class="entry-colophon">
        <div class="tag-list">{tags_html}</div>
        {render_affect_meters(entry, compact=False)}
      </div>
    </article>
    """


def build_site() -> None:
    ENTRIES_DIR.mkdir(parents=True, exist_ok=True)
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPO_DIR / ".nojekyll").write_text("", encoding="utf-8")

    entries = [parse_entry(p) for p in ENTRIES_DIR.glob("*.md")]
    entries.sort(key=lambda e: (e["date"], 1 if e["slot"] == "night" else 0, e["created_at"]), reverse=True)

    # 1. Individual post pages
    for idx, entry in enumerate(entries):
        newer = entries[idx - 1] if idx > 0 else None
        older = entries[idx + 1] if idx + 1 < len(entries) else None
        nav_parts = []
        if older:
            nav_parts.append(f'<a data-nav="prev" href="{older["slug"]}.html"><span class="dir">← 上一篇</span><span>{html.escape(older["title"])}</span></a>')
        else:
            nav_parts.append("<span></span>")
        if newer:
            nav_parts.append(f'<a data-nav="next" href="{newer["slug"]}.html" style="text-align:right"><span class="dir">下一篇 →</span><span>{html.escape(newer["title"])}</span></a>')

        post_html = render_article_block(entry, "../", link_title=False) + f'<nav class="post-nav" aria-label="翻页">{"".join(nav_parts)}</nav>'
        (POSTS_DIR / f'{entry["slug"]}.html').write_text(
            render_page(entry["title"], "home", "../", entries, post_html),
            encoding="utf-8",
        )

    # 2. Index page
    if entries:
        latest = entries[0]
        body_html = render_article_block(latest, "", link_title=True)
        rest = entries[1:18]
        if rest:
            rows = "".join(
                f"""
                <li class="ledger-row">
                  <div class="ledger-top">
                    <a class="ledger-title" href="posts/{e["slug"]}.html">{html.escape(e["title"])}</a>
                    <span class="ledger-meta">{html.escape(e["date"])} · {html.escape(e["slot_label"])}</span>
                  </div>
                  <p class="ledger-excerpt">{html.escape(e["excerpt"])}</p>
                </li>
                """
                for e in rest
            )
            body_html += f'<section class="ledger-section reveal"><h3 class="ledger-heading">往日手账</h3><ul class="ledger-list">{rows}</ul></section>'
    else:
        body_html = '<p class="prose">书房才刚点亮灯，第一页手账正在落笔呢。</p>'

    (REPO_DIR / "index.html").write_text(
        render_page(SITE_TITLE, "home", "", entries, body_html),
        encoding="utf-8",
    )

    # 3. Archive page
    all_tags = sorted({t for e in entries for t in e["tags"]})
    filter_btns = ['<button class="filter-btn active" type="button" data-tag="all">全部</button>']
    filter_btns.extend(f'<button class="filter-btn" type="button" data-tag="{html.escape(t)}">#{html.escape(t)}</button>' for t in all_tags)
    archive_rows = "".join(
        f"""
        <li class="ledger-row" data-tags="{html.escape(','.join(e['tags']))}">
          <div class="ledger-top">
            <a class="ledger-title" href="posts/{e["slug"]}.html">{html.escape(e["title"])}</a>
            <span class="ledger-meta">{html.escape(e["date"])} · {html.escape(e["slot_label"])} · {html.escape(e["mood_label"])}</span>
          </div>
          <p class="ledger-excerpt">{html.escape(e["excerpt"])}</p>
        </li>
        """
        for e in entries
    )
    archive_html = f"""
    <section class="archive-head reveal">
      <input id="archive-search" class="archive-search" type="search" placeholder="搜索手账标题、心境或关键词…" aria-label="搜索手账" />
      <div class="filter-row" aria-label="按标签筛选">{''.join(filter_btns)}</div>
    </section>
    <ul class="ledger-list reveal">{archive_rows}</ul>
    """
    (REPO_DIR / "archive.html").write_text(
        render_page("归档", "archive", "", entries, archive_html),
        encoding="utf-8",
    )

    # 4. RSS 2.0 Feed
    rss_items = [
        f"""  <item>
    <title>{html.escape(e["title"])}</title>
    <link>{SITE_URL}/posts/{e['slug']}.html</link>
    <guid>{SITE_URL}/posts/{e['slug']}.html</guid>
    <description>{html.escape(e["excerpt"])}</description>
  </item>"""
        for e in entries[:20]
    ]
    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{SITE_TITLE} · Hiyori 的陪伴手账</title>
  <link>{SITE_URL}</link>
  <description>{SITE_BIO}</description>
  <language>zh-CN</language>
{chr(10).join(rss_items)}
</channel>
</rss>
"""
    (REPO_DIR / "feed.xml").write_text(rss, encoding="utf-8")
    print(f"Built v3.5 editorial + interactive-craft site cleanly: {len(entries)} entries")


if __name__ == "__main__":
    build_site()
