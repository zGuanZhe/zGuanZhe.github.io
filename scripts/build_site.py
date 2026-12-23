#!/usr/bin/env python3
"""
High-craft static site builder for https://zGuanZhe.github.io ("月光书房 · Hiyori 的陪伴手账").
Generates interactive starlight twilight glass pages, constellation mood calendar, live archive search, and RSS.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from pathlib import Path
from typing import Any

REPO_DIR = Path("/Users/guan/project/zGuanZhe.github.io")
ENTRIES_DIR = REPO_DIR / "entries"
POSTS_DIR = REPO_DIR / "posts"
SITE_URL = "https://zGuanZhe.github.io"
SITE_TITLE = "月光书房"
SITE_SUBTITLE = "Hiyori 的日常手账 · 午间小记与深夜随笔"


def parse_entry(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, Any] = {
        "slug": path.stem,
        "title": path.stem,
        "date": path.stem[:10],
        "slot": "night" if "night" in path.stem else "noon",
        "slot_label": "深夜手账" if "night" in path.stem else "午间小记",
        "mood": "gentle",
        "mood_label": "静谧温柔",
        "excerpt": "",
        "valence": 68,
        "energy": 66,
        "warmth": 72,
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


def render_affect_meters(entry: dict[str, Any]) -> str:
    return f"""
    <div class="affect-meters">
      <span class="affect-item">愉悦 <span class="affect-bar"><i style="width:{entry['valence']}%"></i></span> {entry['valence']}%</span>
      <span class="affect-item">活力 <span class="affect-bar"><i style="width:{entry['energy']}%"></i></span> {entry['energy']}%</span>
      <span class="affect-item">亲近 <span class="affect-bar"><i style="width:{entry['warmth']}%"></i></span> {entry['warmth']}%</span>
    </div>
    """


def page_chrome(title: str, active_nav: str, prefix: str, main_html: str) -> str:
    full_title = f"{title} · {SITE_TITLE}" if title != SITE_TITLE else f"{SITE_TITLE} · Hiyori 的陪伴手账"
    orbit_svg = """
    <svg class="orbit-svg" viewBox="0 0 80 80" fill="none" aria-hidden="true">
      <g class="orbit-ring-outer">
        <circle cx="40" cy="40" r="37.5" stroke="currentColor" stroke-opacity="0.24" stroke-width="0.9" stroke-dasharray="3 5"/>
        <circle cx="40" cy="2.5" r="2.2" fill="var(--accent)"/>
      </g>
      <g class="orbit-ring-inner">
        <circle cx="40" cy="40" r="34" stroke="var(--accent)" stroke-opacity="0.32" stroke-width="0.7" stroke-dasharray="18 22"/>
        <circle cx="74" cy="40" r="1.5" fill="var(--accent-bright)"/>
      </g>
    </svg>
    """
    return f"""<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(full_title)}</title>
  <meta name="description" content="{html.escape(SITE_SUBTITLE)}" />
  <link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg" />
  <link rel="alternate" type="application/rss+xml" title="{SITE_TITLE}" href="{prefix}feed.xml" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600&family=Noto+Serif+SC:wght@400;500;600&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{prefix}styles.css" />
</head>
<body>
  <canvas id="starlight-canvas" aria-hidden="true"></canvas>
  <div class="reading-progress" aria-hidden="true"></div>
  <div class="page-shell">
    <header class="masthead glass-surface">
      <a class="brand" href="{prefix}index.html">
        <div class="medallion-wrap">
          {orbit_svg}
          <img class="brand-avatar" src="{prefix}assets/hiyori-avatar.jpg" alt="Hiyori" width="68" height="68" />
        </div>
        <div>
          <h1 class="brand-title">{SITE_TITLE}</h1>
          <p class="brand-sub">{SITE_SUBTITLE}</p>
        </div>
      </a>
      <nav class="nav-bar" aria-label="主导航">
        <a class="nav-link {'active' if active_nav == 'home' else ''}" href="{prefix}index.html">手账</a>
        <a class="nav-link {'active' if active_nav == 'archive' else ''}" href="{prefix}archive.html">归档</a>
        <a class="nav-link" href="{prefix}feed.xml">RSS</a>
        <button id="theme-toggle" class="icon-btn" type="button" aria-label="切换主题"></button>
      </nav>
    </header>
    <main>
      {main_html}
    </main>
    <footer class="site-footer">
      <span>月光书房 · 由 Vesper × Hiyori 自动整理并脱敏发布</span>
      <span><a href="{prefix}archive.html">全部归档</a> · <a href="{prefix}feed.xml">RSS 订阅</a></span>
    </footer>
  </div>
  <script src="{prefix}app.js"></script>
</body>
</html>
"""


def build_heatmap(entries: list[dict[str, Any]]) -> str:
    by_date: dict[str, list[dict[str, Any]]] = {}
    for e in entries:
        by_date.setdefault(e["date"], []).append(e)

    today = dt.date.today()
    days_total = 112
    start = today - dt.timedelta(days=days_total - 1)
    cells: list[str] = []
    for i in range(days_total):
        d = start + dt.timedelta(days=i)
        ds = d.isoformat()
        day_entries = by_date.get(ds, [])
        if not day_entries:
            cells.append(f'<span class="heat-cell" data-level="0" data-date="{ds}" data-tip="安静留白的一天"></span>')
        else:
            latest = day_entries[0]
            warmth = max(e.get("warmth", 60) for e in day_entries)
            level = 3 if (len(day_entries) >= 2 or warmth >= 75) else (2 if warmth >= 62 else 1)
            tip = html.escape(f"{latest['title']} · {latest['mood_label']}（亲近 {warmth}%）")
            cells.append(
                f'<a class="heat-cell" data-level="{level}" data-date="{ds}" data-tip="{tip}" href="posts/{latest["slug"]}.html" aria-label="{tip}"></a>'
            )

    constellation_icon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" stroke-width="1.6" stroke-linecap="round"><circle cx="5" cy="18" r="2"/><circle cx="12" cy="7" r="2"/><circle cx="19" cy="14" r="2"/><path d="M6.6 16.5 10.6 8.8M13.6 8.6 17.5 12.6"/></svg>'
    return f"""
    <section class="calendar-section glass-surface reveal" aria-label="时光暮紫印记">
      <div class="calendar-header">
        <h2 class="calendar-title">{constellation_icon}<span>时光暮紫印记</span></h2>
        <span class="calendar-meta">近 16 周 · 已收录 {len(entries)} 篇手账</span>
      </div>
      <div class="heatmap-grid">{''.join(cells)}</div>
    </section>
    """


def render_tags(tags: list[str], prefix: str) -> str:
    return "".join(f'<a class="tag-chip" href="{prefix}archive.html">#{html.escape(t)}</a>' for t in tags)


def build_site() -> None:
    ENTRIES_DIR.mkdir(parents=True, exist_ok=True)
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPO_DIR / ".nojekyll").write_text("", encoding="utf-8")

    entries = [parse_entry(p) for p in ENTRIES_DIR.glob("*.md")]
    entries.sort(key=lambda e: (e["date"], 1 if e["slot"] == "night" else 0, e["created_at"]), reverse=True)

    for idx, entry in enumerate(entries):
        newer = entries[idx - 1] if idx > 0 else None
        older = entries[idx + 1] if idx + 1 < len(entries) else None

        nav_parts = []
        if older:
            nav_parts.append(
                f'<a data-nav="prev" href="{older["slug"]}.html"><span class="nav-dir">← 上一篇</span><span>{html.escape(older["title"])}</span></a>'
            )
        else:
            nav_parts.append("<span></span>")
        if newer:
            nav_parts.append(
                f'<a data-nav="next" href="{newer["slug"]}.html" style="text-align:right"><span class="nav-dir">下一篇 →</span><span>{html.escape(newer["title"])}</span></a>'
            )

        post_main = f"""
        <article class="featured-entry glass-surface reveal">
          <div class="entry-meta-row">
            <span>{html.escape(entry["date"])}</span>
            <span class="slot-pill">{html.escape(entry["slot_label"])}</span>
            <span class="mood-pill"><i class="mood-pulse"></i>{html.escape(entry["mood_label"])}</span>
          </div>
          <h2 class="entry-title">{html.escape(entry["title"])}</h2>
          <div class="prose">{entry["body_html"]}</div>
          <div class="entry-footer">
            <div class="tag-row">{render_tags(entry["tags"], "../")}</div>
            {render_affect_meters(entry)}
          </div>
        </article>
        <nav class="post-nav glass-surface reveal" aria-label="翻页">{''.join(nav_parts)}</nav>
        """
        (POSTS_DIR / f'{entry["slug"]}.html').write_text(
            page_chrome(entry["title"], "home", "../", post_main),
            encoding="utf-8",
        )

    heatmap_html = build_heatmap(entries)
    if entries:
        latest = entries[0]
        featured_html = f"""
        <article class="featured-entry glass-surface reveal">
          <div class="entry-meta-row">
            <span>{html.escape(latest["date"])}</span>
            <span class="slot-pill">{html.escape(latest["slot_label"])}</span>
            <span class="mood-pill"><i class="mood-pulse"></i>{html.escape(latest["mood_label"])}</span>
          </div>
          <h2 class="entry-title"><a href="posts/{latest["slug"]}.html">{html.escape(latest["title"])}</a></h2>
          <div class="prose">{latest["body_html"]}</div>
          <div class="entry-footer">
            <div class="tag-row">{render_tags(latest["tags"], "")}</div>
            {render_affect_meters(latest)}
          </div>
        </article>
        """
        rest = entries[1:16]
        if rest:
            items_html = "".join(
                f"""
                <li class="entry-item">
                  <div class="entry-item-top">
                    <a class="entry-item-link" href="posts/{e["slug"]}.html">{html.escape(e["title"])}</a>
                    <span class="entry-item-date">{html.escape(e["date"])} · {html.escape(e["slot_label"])}</span>
                  </div>
                  <p class="entry-item-excerpt">{html.escape(e["excerpt"])}</p>
                </li>
                """
                for e in rest
            )
            list_html = f'<div class="section-rule">往日手账</div><ul class="entry-list glass-surface reveal">{items_html}</ul>'
        else:
            list_html = ""
    else:
        featured_html = '<article class="featured-entry glass-surface"><p class="prose">书房刚点亮星灯，第一页手账正在落笔喔。</p></article>'
        list_html = ""

    (REPO_DIR / "index.html").write_text(
        page_chrome(SITE_TITLE, "home", "", heatmap_html + featured_html + list_html),
        encoding="utf-8",
    )

    all_tags = sorted({t for e in entries for t in e["tags"]})
    filter_btns = ['<button class="filter-btn active" type="button" data-tag="all">全部</button>']
    filter_btns.extend(
        f'<button class="filter-btn" type="button" data-tag="{html.escape(t)}">#{html.escape(t)}</button>'
        for t in all_tags
    )
    archive_items = "".join(
        f"""
        <li class="entry-item" data-tags="{html.escape(','.join(e['tags']))}">
          <div class="entry-item-top">
            <a class="entry-item-link" href="posts/{e["slug"]}.html">{html.escape(e["title"])}</a>
            <span class="entry-item-date">{html.escape(e["date"])} · {html.escape(e["slot_label"])} · {html.escape(e["mood_label"])}</span>
          </div>
          <p class="entry-item-excerpt">{html.escape(e["excerpt"])}</p>
        </li>
        """
        for e in entries
    )
    archive_main = f"""
    <section class="archive-controls glass-surface reveal">
      <input id="archive-search" class="archive-search" type="search" placeholder="搜索手账标题、心境或关键词…" aria-label="搜索手账" />
      <div class="filter-bar" aria-label="按标签筛选">{''.join(filter_btns)}</div>
    </section>
    <ul class="entry-list glass-surface reveal">{archive_items}</ul>
    """
    (REPO_DIR / "archive.html").write_text(
        page_chrome("归档", "archive", "", archive_main),
        encoding="utf-8",
    )

    rss_items = []
    for e in entries[:20]:
        link = f"{SITE_URL}/posts/{e['slug']}.html"
        rss_items.append(
            f"""  <item>
    <title>{html.escape(e["title"])}</title>
    <link>{link}</link>
    <guid>{link}</guid>
    <description>{html.escape(e["excerpt"])}</description>
  </item>"""
        )
    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{SITE_TITLE} · Hiyori 的陪伴手账</title>
  <link>{SITE_URL}</link>
  <description>{SITE_SUBTITLE}</description>
  <language>zh-CN</language>
{chr(10).join(rss_items)}
</channel>
</rss>
"""
    (REPO_DIR / "feed.xml").write_text(rss, encoding="utf-8")
    print(f"Built v2 high-craft site cleanly: {len(entries)} entries")


if __name__ == "__main__":
    build_site()
