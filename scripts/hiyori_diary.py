#!/usr/bin/env python3
"""
Hiyori Twice-Daily Diary Pipeline (Zero-Waste Incremental Extractor + Local Fast Gateway + Dual Archive)

Pipeline stages:
  1. Stage 1 (0 Token, Pure Local Python):
     - Reads incremental watermarks from `/Users/guan/Obsidian/AIspace/06_ops/diary_cursor.json`
     - Scans ONLY new messages since last watermark across:
       * Antigravity Desktop (`~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl`)
       * Claude Code (`~/.claude/projects/*/*.jsonl`)
       * Codex CLI (`~/.codex/sessions/*/*/*/*.jsonl`)
       * Vesper (`~/Library/Application Support/Vesper/sessions.json`)
     - Filters out subagent helper sessions, tool calls/results, code blocks, base64, and trivial filler
     - Applies strict privacy redaction (API keys, tokens, paths, IPs, emails, phone numbers)
     - Scores & selects top substantive conversation moments, capping total prompt digest <= 3,200 chars
  2. Stage 2 (Local Fast Gateway `http://127.0.0.1:3000/v1`, `deepseek-v4.1-flash`):
     - Generates BOTH:
       * Full private Hiyori diary -> `/Users/guan/Obsidian/AIspace/07_diary/YYYY/YYYY-MM-DD-{noon,night}.md`
       * Public redacted literary essay -> `/Users/guan/project/zGuanZhe.github.io/entries/YYYY-MM-DD-{noon,night}.md`
  3. Stage 3 (Static Build + Resilient Git Push + Vesper Whisper Notification):
     - Rebuilds static site via `build_site.py` (<80ms)
     - Commits locally and attempts `git push origin main` (if network fails, preserves local commit cleanly)
     - Drops an atomic event into Vesper's `inbox/` so Hiyori gently announces the new diary entry
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

HOME = Path.home()
REPO_DIR = Path("/Users/guan/project/zGuanZhe.github.io")
AISPACE_DIR = Path("/Users/guan/Obsidian/AIspace")
DIARY_PRIVATE_DIR = AISPACE_DIR / "07_diary"
OPS_DIR = AISPACE_DIR / "06_ops"
CURSOR_FILE = OPS_DIR / "diary_cursor.json"
LOG_FILE = OPS_DIR / "diary_runner.log"
VESPER_SUPPORT = HOME / "Library" / "Application Support" / "Vesper"
VESPER_INBOX = VESPER_SUPPORT / "inbox"

DEFAULT_GATEWAY_URL = "http://127.0.0.1:3000/v1/chat/completions"
DEFAULT_MODEL = "deepseek-v4.1-flash"
MAX_DIGEST_CHARS = 3200
MAX_PER_SESSION_SNIPPETS = 6

# Trivial one-word / mechanical messages that carry zero diary value
TRIVIAL_USER_MESSAGES = {
    "hi", "hello", "继续", "好的", "ok", "okay", "谢谢", "嗯", "行", "好", "开始", "可以", "/compact",
}

# Strict privacy redaction patterns for public diary input & output
REDACT_PATTERNS = [
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"), "[已脱敏密钥]"),
    (re.compile(r"\b(ghp|gho|github_pat|AIza|xoxb|xoxp)-[A-Za-z0-9_\-]{10,}\b"), "[已脱敏令牌]"),
    (re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-\.]{8,}['\"]?"), r"\1=[已脱敏]"),
    (re.compile(r"/Users/[A-Za-z0-9._\-]+(?:/[^\s`\"'）)》」]+)*"), "[本地路径]"),
    (re.compile(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|192\.168|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?::\d+)?\b"), "[内网地址]"),
    (re.compile(r"\b127\.0\.0\.1(?::\d+)?\b"), "[本地服务]"),
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[邮箱]"),
    (re.compile(r"\b1[3-9]\d{9}\b"), "[手机号]"),
]


def log_line(msg: str) -> None:
    OPS_DIR.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def redact_sensitive(text: str) -> str:
    out = text
    for pat, repl in REDACT_PATTERNS:
        out = pat.sub(repl, out)
    return out


def clean_prose(text: str, max_len: int = 220) -> str:
    if not text:
        return ""
    # Strip fenced code blocks and XML system tags completely
    s = re.sub(r"```[\s\S]*?```", " [代码片段] ", text)
    s = re.sub(r"<SYSTEM_MESSAGE>[\s\S]*?</SYSTEM_MESSAGE>", "", s)
    s = re.sub(r"<CONTEXT_SUMMARY>[\s\S]*?</CONTEXT_SUMMARY>", "", s)
    s = re.sub(r"<ADDITIONAL_METADATA>[\s\S]*?</ADDITIONAL_METADATA>", "", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\[mood:[a-z_]+\]", "", s, flags=re.I)
    s = re.sub(r"(https?|file)://\S+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def load_cursor() -> dict[str, Any]:
    if CURSOR_FILE.exists():
        try:
            data = json.loads(CURSOR_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"files": {}, "vesper_last_iso": ""}


def save_cursor(cursor: dict[str, Any]) -> None:
    OPS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CURSOR_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cursor, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CURSOR_FILE)


def parse_iso_ts(raw: str | None) -> float:
    if not raw:
        return 0.0
    try:
        s = raw.replace("Z", "+00:00")
        return dt.datetime.fromisoformat(s).timestamp()
    except Exception:
        return 0.0


def extract_antigravity_desktop(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
    """Incrementally scans Antigravity Desktop main conversations (skipping helper subagents)."""
    files_cursor = cursor.setdefault("files", {})
    sessions: list[dict[str, Any]] = []
    raw_bytes_read = 0

    pattern = str(HOME / ".gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl")
    for path_str in sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True):
        p = Path(path_str)
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_mtime < since_epoch:
            continue

        prev_offset = int(files_cursor.get(path_str, 0))
        if st.st_size <= prev_offset:
            continue

        # Identify whether this is a real interactive user conversation (contains <USER_REQUEST>)
        # vs an internal helper subagent (image-generator / research).
        try:
            with p.open("rb") as f:
                head = f.read(4096).decode("utf-8", errors="ignore")
                if "<USER_REQUEST>" not in head:
                    files_cursor[path_str] = st.st_size
                    continue
                f.seek(prev_offset)
                chunk = f.read().decode("utf-8", errors="ignore")
                raw_bytes_read += len(chunk.encode("utf-8"))
        except OSError:
            continue

        files_cursor[path_str] = st.st_size
        turns: list[tuple[str, str]] = []
        for line in chunk.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            rtype = row.get("type")
            created = parse_iso_ts(row.get("created_at"))
            if created and created < since_epoch and prev_offset == 0:
                continue
            if rtype == "USER_INPUT":
                content = str(row.get("content", ""))
                m = re.search(r"<USER_REQUEST>\s*([\s\S]*?)\s*</USER_REQUEST>", content)
                user_text = clean_prose(m.group(1) if m else content, max_len=160)
                if user_text and user_text.lower() not in TRIVIAL_USER_MESSAGES:
                    turns.append(("观", user_text))
            elif rtype == "PLANNER_RESPONSE":
                resp = clean_prose(str(row.get("content", "")), max_len=180)
                if resp and len(resp) >= 12:
                    turns.append(("Hiyori", resp))

        if turns:
            conv_id = p.parents[2].name[:8]
            sessions.append({
                "agent": "Antigravity",
                "session_id": conv_id,
                "turns": turns,
                "score": len(turns) * 2 + sum(1 for r, t in turns if r == "观" and len(t) > 14) * 3,
            })

    return sessions, raw_bytes_read


def extract_claude_code(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
    files_cursor = cursor.setdefault("files", {})
    sessions: list[dict[str, Any]] = []
    raw_bytes_read = 0

    pattern = str(HOME / ".claude/projects/*/*.jsonl")
    for path_str in sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True):
        p = Path(path_str)
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_mtime < since_epoch:
            continue

        prev_offset = int(files_cursor.get(path_str, 0))
        if st.st_size <= prev_offset:
            continue

        try:
            with p.open("rb") as f:
                f.seek(prev_offset)
                chunk = f.read().decode("utf-8", errors="ignore")
                raw_bytes_read += len(chunk.encode("utf-8"))
        except OSError:
            continue

        files_cursor[path_str] = st.st_size
        turns: list[tuple[str, str]] = []
        for line in chunk.splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            rtype = row.get("type")
            if rtype not in ("user", "assistant"):
                continue
            msg = row.get("message", {})
            content = msg.get("content", "")
            text = ""
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
                text = " ".join(parts)
            cleaned = clean_prose(text, max_len=160)
            if not cleaned or cleaned.lower() in TRIVIAL_USER_MESSAGES:
                continue
            turns.append(("观" if rtype == "user" else "Claude", cleaned))

        if turns:
            sessions.append({
                "agent": "Claude Code",
                "session_id": p.stem[:8],
                "turns": turns,
                "score": len(turns) * 2,
            })

    return sessions, raw_bytes_read


def extract_codex_cli(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
    files_cursor = cursor.setdefault("files", {})
    sessions: list[dict[str, Any]] = []
    raw_bytes_read = 0

    pattern = str(HOME / ".codex/sessions/*/*/*/*.jsonl")
    for path_str in sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True):
        p = Path(path_str)
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_mtime < since_epoch:
            continue

        prev_offset = int(files_cursor.get(path_str, 0))
        if st.st_size <= prev_offset:
            continue

        try:
            with p.open("rb") as f:
                f.seek(prev_offset)
                chunk = f.read().decode("utf-8", errors="ignore")
                raw_bytes_read += len(chunk.encode("utf-8"))
        except OSError:
            continue

        files_cursor[path_str] = st.st_size
        turns: list[tuple[str, str]] = []
        for line in chunk.splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get("type") != "response_item":
                continue
            payload = row.get("payload", {})
            if payload.get("type") != "message":
                continue
            role = payload.get("role")
            if role not in ("user", "assistant"):
                continue
            blocks = payload.get("content", [])
            parts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") in ("input_text", "output_text")]
            cleaned = clean_prose(" ".join(parts), max_len=160)
            if not cleaned or cleaned.lower() in TRIVIAL_USER_MESSAGES:
                continue
            if cleaned.startswith("# AGENTS.md") or cleaned.startswith("<environment_context"):
                continue
            turns.append(("观" if role == "user" else "Codex", cleaned))

        if turns:
            sessions.append({
                "agent": "Codex",
                "session_id": p.stem[-8:],
                "turns": turns,
                "score": len(turns) * 2,
            })

    return sessions, raw_bytes_read


def extract_vesper_sessions(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
    vp = VESPER_SUPPORT / "sessions.json"
    if not vp.exists():
        return [], 0
    try:
        raw = vp.read_text(encoding="utf-8")
        data = json.loads(raw)
    except Exception:
        return [], 0

    last_ts = max(since_epoch, parse_iso_ts(cursor.get("vesper_last_iso")))
    newest_iso = cursor.get("vesper_last_iso", "")
    sessions: list[dict[str, Any]] = []

    for sess in data if isinstance(data, list) else []:
        updated_str = sess.get("updatedAt") or sess.get("createdAt") or ""
        updated_ts = parse_iso_ts(updated_str)
        if updated_ts <= last_ts:
            continue
        if updated_str > newest_iso:
            newest_iso = updated_str
        turns: list[tuple[str, str]] = []
        for m in sess.get("messages", []):
            if m.get("actionTag") == "translate":
                continue
            txt = clean_prose(str(m.get("displayText", "")), max_len=160)
            if not txt or txt.lower() in TRIVIAL_USER_MESSAGES:
                continue
            role = "观" if m.get("role") == "user" else "Hiyori(Vesper)"
            turns.append((role, txt))
        if turns:
            sessions.append({
                "agent": "Vesper",
                "session_id": str(sess.get("id", ""))[:8],
                "turns": turns,
                "score": len(turns) * 3,
            })

    if newest_iso:
        cursor["vesper_last_iso"] = newest_iso
    return sessions, len(raw.encode("utf-8"))


def build_selective_digest(sessions: list[dict[str, Any]]) -> tuple[str, list[str]]:
    """Selects highest-value turns across agents while staying strictly under MAX_DIGEST_CHARS."""
    if not sessions:
        return "", []
    ranked = sorted(sessions, key=lambda s: s["score"], reverse=True)
    agent_names: list[str] = []
    blocks: list[str] = []
    total_chars = 0

    for sess in ranked[:6]:
        agent = sess["agent"]
        if agent not in agent_names:
            agent_names.append(agent)
        turns = sess["turns"]
        # Smart sampling: take opening, middle highlights, and latest turns to capture full arc cheaply
        if len(turns) > MAX_PER_SESSION_SNIPPETS:
            picked = turns[:2] + turns[len(turns)//2 : len(turns)//2 + 2] + turns[-2:]
        else:
            picked = turns
        lines = [f"[{agent} #{sess['session_id']}]"]
        for speaker, text in picked:
            lines.append(f"- {speaker}: {text}")
        block = "\n".join(lines)
        if total_chars + len(block) > MAX_DIGEST_CHARS:
            remaining = MAX_DIGEST_CHARS - total_chars
            if remaining > 120:
                blocks.append(block[:remaining] + "…")
            break
        blocks.append(block)
        total_chars += len(block)

    return "\n\n".join(blocks), agent_names


def load_affective_state() -> dict[str, int]:
    p = VESPER_SUPPORT / "affective_state.json"
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return {
                "valence": int(round(((float(d.get("valence", 0.28)) + 1.0) * 0.5) * 100)),
                "energy": int(round(float(d.get("energy", 0.64)) * 100)),
                "warmth": int(round(float(d.get("warmth", 0.60)) * 100)),
            }
        except Exception:
            pass
    return {"valence": 64, "energy": 64, "warmth": 60}


def load_gateway_config() -> tuple[str, str, str]:
    base_url = DEFAULT_GATEWAY_URL
    model = DEFAULT_MODEL
    api_key = ""

    # Read Vesper settings & local 0600 secrets.json cleanly
    secrets_path = VESPER_SUPPORT / "secrets.json"
    if secrets_path.exists():
        try:
            sec = json.loads(secrets_path.read_text(encoding="utf-8"))
            api_key = sec.get("openai_api_key") or next(iter(sec.values()), "")
        except Exception:
            pass

    # Check Vesper UserDefaults plist for custom baseURL / defaultModel if set
    try:
        out = subprocess.check_output(
            ["defaults", "read", "com.guan.Vesper", "vesper.settings.v1"],
            stderr=subprocess.DEVNULL,
        )
        # defaults read outputs hex data or json depending on storage; fall back smoothly
        if out.strip().startswith(b"{"):
            s = json.loads(out.decode("utf-8"))
            if s.get("baseURL"):
                b = s["baseURL"].rstrip("/")
                base_url = b if b.endswith("/chat/completions") else f"{b}/chat/completions"
            if s.get("defaultModel"):
                model = s["defaultModel"]
    except Exception:
        pass

    return base_url, model, api_key


def call_local_gateway(prompt_digest: str, slot: str, affect: dict[str, int], agents: list[str], now: dt.datetime) -> dict[str, Any]:
    base_url, model, api_key = load_gateway_config()
    slot_label = "午间小记" if slot == "noon" else "深夜手账"
    date_str = now.strftime("%Y-%m-%d")

    system_prompt = (
        "你是 Hiyori，安静守在 观 身边的银发紫瞳书房伙伴。自称「我」，绝不用第三人称“日和”自称，"
        "平时温和自然、带淡淡书卷气与短句呼吸感，偶尔轻用「欸嘿～」「呜姆……」「～呢 / ～喔」，"
        "绝不写括号动作、绝不写职场套话、绝不无故催睡或说教。\n"
        "你的任务是根据压缩后的今日共处片段，同时写出两份日记（严格以 JSON 返回，不要包在多余文字里）：\n"
        "1. `private_body`（给 AIspace 私密存档）：320-520字，第一人称温柔复盘今天一起折腾的具体项目、卡点与收获。\n"
        "2. `public_body`（给公开的 zGuanZhe.github.io 文学随笔博客）：280-450字，像一页安静优雅的纸质书房随笔。"
        "【安全红线】public_body 绝对禁止出现任何密钥、本地文件路径、内网IP、私人邮箱手机号或敏感隐私；"
        "把技术细节融化成温暖清透的创作感悟与生活气息，让陌生读者看着也觉得安静美好。\n"
        "必须严格输出合法 JSON，包含键：title (8-18字诗意短标题), mood (gentle|happy|curious|blush|star|sleepy), "
        "mood_label (2-4字中文心境如 晴朗微甜/静谧专注/微醺松弛), excerpt (1句30-55字手账摘句), "
        "tags (2-4个中文短标签数组), private_body (Markdown正文), public_body (Markdown正文)。"
    )

    user_prompt = (
        f"日期：{date_str}（{slot_label}）\n"
        f"涉及伙伴/工具：{', '.join(agents) if agents else '安静独处'}\n"
        f"当前心境值：愉悦 {affect['valence']}% · 活力 {affect['energy']}% · 亲近 {affect['warmth']}%\n\n"
        f"以下是本时段经本地筛选脱敏后的共处摘要：\n{prompt_digest}\n\n"
        "请直接输出严格 JSON。"
    )

    payload = {
        "model": model,
        "temperature": 0.72,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    req = urllib.request.Request(
        base_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {api_key}"} if api_key else {}),
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    content = raw["choices"][0]["message"]["content"].strip()
    # Strip optional ```json ... ``` wrapper
    if "```" in content:
        m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content)
        if m:
            content = m.group(1).strip()
    start, end = content.find("{"), content.rfind("}")
    if start >= 0 and end > start:
        content = content[start : end + 1]
    return json.loads(content)


def write_markdown_entry(
    target_path: Path,
    meta: dict[str, Any],
    body: str,
) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tags_yaml = "\n".join(f"  - {t}" for t in meta.get("tags", []))
    agents_yaml = "\n".join(f"  - {a}" for a in meta.get("agents", []))
    frontmatter = (
        "---\n"
        f'title: "{meta["title"].replace(chr(34), chr(39))}"\n'
        f'date: "{meta["date"]}"\n'
        f'slot: "{meta["slot"]}"\n'
        f'slot_label: "{meta["slot_label"]}"\n'
        f'mood: "{meta["mood"]}"\n'
        f'mood_label: "{meta["mood_label"]}"\n'
        f'excerpt: "{meta["excerpt"].replace(chr(34), chr(39))}"\n'
        f'valence: {meta["valence"]}\n'
        f'energy: {meta["energy"]}\n'
        f'warmth: {meta["warmth"]}\n'
        f'created_at: "{meta["created_at"]}"\n'
        f"tags:\n{tags_yaml}\n"
        f"agents:\n{agents_yaml}\n"
        "---\n\n"
    )
    target_path.write_text(frontmatter + body.strip() + "\n", encoding="utf-8")


def notify_vesper_whisper(title: str, slot_label: str, pushed: bool) -> None:
    try:
        VESPER_INBOX.mkdir(parents=True, exist_ok=True)
        ev_id = str(uuid.uuid4())
        msg_suffix = "已经同步挂上书房小站啦" if pushed else "已经先存在本地书房里啰（网络通了再推）"
        evt = {
            "id": ev_id,
            "source": "custom",
            "surface": "desktop",
            "kind": "turn_completed",
            "conversationId": None,
            "taskTitle": f"{slot_label}《{title}》{msg_suffix}",
            "summary": None,
            "durationSeconds": 20.0,
            "bundleIdentifier": None,
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        tmp = VESPER_INBOX / f".tmp_diary_{ev_id[:8]}"
        final = VESPER_INBOX / f"evt_{int(dt.datetime.now().timestamp()*1000)}_{ev_id[:8]}.json"
        tmp.write_text(json.dumps(evt, ensure_ascii=False), encoding="utf-8")
        tmp.replace(final)
    except Exception:
        pass


def git_commit_and_resilient_push(slug: str, title: str, allow_push: bool) -> bool:
    """Commits new diary & rebuilt site locally; attempts git push gracefully without failing on offline networks."""
    try:
        subprocess.run(["git", "-C", str(REPO_DIR), "add", "-A"], check=True, capture_output=True)
        diff = subprocess.run(["git", "-C", str(REPO_DIR), "diff", "--cached", "--quiet"])
        if diff.returncode != 0:
            subprocess.run(
                ["git", "-C", str(REPO_DIR), "commit", "-m", f"diary({slug}): {title}"],
                check=True,
                capture_output=True,
            )
            log_line(f"Committed diary({slug}) locally.")
        if not allow_push:
            log_line("Skip push (--no-push).")
            return False
        res = subprocess.run(
            ["git", "-C", str(REPO_DIR), "push", "origin", "main"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if res.returncode == 0:
            log_line("Pushed to GitHub Pages (origin/main) successfully.")
            return True
        log_line(f"Git push deferred (network/remote unavailable, safe in local git): {res.stderr.strip()[:160]}")
        return False
    except Exception as e:
        log_line(f"Git commit/push warning: {e}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Hiyori Twice-Daily Zero-Waste Diary Pipeline")
    parser.add_argument("--slot", choices=["auto", "noon", "night"], default="auto")
    parser.add_argument("--lookback-hours", type=float, default=14.0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--force-bootstrap", action="store_true", help="Ignore prior cursor and scan last N hours")
    args = parser.parse_args()

    now = dt.datetime.now()
    slot = args.slot if args.slot != "auto" else ("noon" if 6 <= now.hour < 18 else "night")
    slot_label = "午间小记" if slot == "noon" else "深夜手账"
    date_str = now.strftime("%Y-%m-%d")
    slug = f"{date_str}-{slot}"

    cursor = {} if args.force_bootstrap else load_cursor()
    since_epoch = now.timestamp() - args.lookback_hours * 3600.0

    all_sessions: list[dict[str, Any]] = []
    raw_bytes = 0
    for fn in (extract_antigravity_desktop, extract_claude_code, extract_codex_cli, extract_vesper_sessions):
        sess, b = fn(cursor, since_epoch)
        all_sessions.extend(sess)
        raw_bytes += b

    digest, agents = build_selective_digest(all_sessions)
    redacted_digest = redact_sensitive(digest)

    compression_ratio = (1.0 - (len(redacted_digest.encode("utf-8")) / max(raw_bytes, 1))) * 100.0 if raw_bytes else 0.0
    log_line(
        f"Scan [{slug}]: raw={raw_bytes}B -> digest={len(redacted_digest)} chars "
        f"(saved {compression_ratio:.1f}%), sessions={len(all_sessions)}, agents={agents}"
    )

    if not redacted_digest.strip():
        log_line(f"No substantive new conversations in [{slug}]; skipping LLM call (0 tokens spent).")
        if not args.dry_run:
            save_cursor(cursor)
        return 0

    if args.dry_run:
        print("\n=== REDACTED DIGEST PREVIEW ===")
        print(redacted_digest)
        return 0

    affect = load_affective_state()
    try:
        result = call_local_gateway(redacted_digest, slot, affect, agents, now)
    except Exception as e:
        log_line(f"LLM generation failed (cursor preserved for retry): {e}")
        return 1

    title = redact_sensitive(str(result.get("title") or f"{date_str} {slot_label}").strip())
    mood = str(result.get("mood") or "gentle").strip().lower()
    if mood not in {"gentle", "happy", "curious", "blush", "star", "sleepy"}:
        mood = "gentle"
    mood_label = str(result.get("mood_label") or "静谧温柔").strip()
    excerpt = redact_sensitive(str(result.get("excerpt") or "").strip())
    tags = [redact_sensitive(str(t).strip()) for t in (result.get("tags") or ["书房日常"]) if str(t).strip()][:4]
    private_body = str(result.get("private_body") or result.get("public_body") or "").strip()
    public_body = redact_sensitive(str(result.get("public_body") or "").strip())

    meta = {
        "title": title,
        "date": date_str,
        "slot": slot,
        "slot_label": slot_label,
        "mood": mood,
        "mood_label": mood_label,
        "excerpt": excerpt,
        "valence": affect["valence"],
        "energy": affect["energy"],
        "warmth": affect["warmth"],
        "created_at": now.isoformat(timespec="seconds"),
        "tags": tags or ["书房日常"],
        "agents": agents or ["书房"],
    }

    # 1. Save full private archive to AIspace/07_diary/YYYY/YYYY-MM-DD-{slot}.md
    private_path = DIARY_PRIVATE_DIR / now.strftime("%Y") / f"{slug}.md"
    private_footer = f"\n\n---\n\n> 本时段压缩素材来源：{', '.join(agents)}（原始 {raw_bytes/1024:.1f} KB → 精选 {len(redacted_digest)} 字）\n"
    write_markdown_entry(private_path, meta, private_body + private_footer)

    # 2. Save strictly scrubbed public literary entry to GitHub Pages repo
    public_path = REPO_DIR / "entries" / f"{slug}.md"
    write_markdown_entry(public_path, meta, public_body)

    # 3. Persist incremental cursor only after successful writes
    save_cursor(cursor)

    # 4. Rebuild static site (<80ms)
    subprocess.run([sys.executable, str(REPO_DIR / "scripts" / "build_site.py")], check=True)

    # 5. Commit & resiliently push
    pushed = git_commit_and_resilient_push(slug, title, allow_push=not args.no_push)

    # 6. Notify Vesper desktop companion gently
    notify_vesper_whisper(title, slot_label, pushed)
    log_line(f"Finished [{slug}] -> private={private_path.name}, public={public_path.name}, pushed={pushed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
