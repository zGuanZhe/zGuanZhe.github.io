#!/usr/bin/env python3
"""
Hiyori Twice-Daily Diary Pipeline v3
- 3x wider context budget (up to 36,000 chars / 140 timestamped turns per session) while still
  filtering raw tool noise & code diffs (>98% reduction vs multi-MB raw logs).
- Enforces chronological `timeline_facts` extraction inside the LLM response BEFORE composing the diary,
  eliminating event conflation and mechanical changelog-style recaps.
- Hot-loads full `~/.gemini/config/agy-soul/characters/hiyori.md` for 100% first-person Hiyori soul.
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
HIYORI_CARD_PATH = HOME / ".gemini" / "config" / "agy-soul" / "characters" / "hiyori.md"

DEFAULT_GATEWAY_URL = "http://127.0.0.1:3000/v1/chat/completions"
DEFAULT_MODEL = "deepseek-v4.1-flash"

# 3x wider reading window: preserves full nuance & chronology while still stripping 98%+ tool/diff bloat
MAX_DIGEST_CHARS = 36000
MAX_PER_SESSION_SNIPPETS = 140
MAX_TURN_CHARS = 420

TRIVIAL_USER_MESSAGES = {
    "hi", "hello", "继续", "好的", "ok", "okay", "谢谢", "嗯", "行", "好", "开始", "可以", "/compact",
}

REDACT_PATTERNS = [
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"), "[密钥]"),
    (re.compile(r"\b(ghp|gho|github_pat|AIza|xoxb|xoxp)-[A-Za-z0-9_\-]{10,}\b"), "[令牌]"),
    (re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-\.]{8,}['\"]?"), r"\1=[已隐藏]"),
    (re.compile(r"/Users/[A-Za-z0-9._\-]+(?:/[^\s`\"'）)》」]+)*"), "[本地目录]"),
    (re.compile(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|192\.168|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?::\d+)?\b"), "[内网地址]"),
    (re.compile(r"\b127\.0\.0\.1(?::\d+)?\b"), "[本地端口]"),
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[邮箱]"),
    (re.compile(r"\b1[3-9]\d{9}\b"), "[号码]"),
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


def clean_prose(text: str, max_len: int = MAX_TURN_CHARS) -> str:
    if not text:
        return ""
    s = re.sub(r"```[\s\S]*?```", " [代码] ", text)
    s = re.sub(r"<SYSTEM_MESSAGE>[\s\S]*?</SYSTEM_MESSAGE>", "", s)
    s = re.sub(r"<CONTEXT_SUMMARY>[\s\S]*?</CONTEXT_SUMMARY>", "", s)
    s = re.sub(r"<ADDITIONAL_METADATA>[\s\S]*?</ADDITIONAL_METADATA>", "", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\[mood:[a-z_]+\]", "", s, flags=re.I)
    s = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", s)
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


def parse_iso_dt(raw: str | None) -> dt.datetime | None:
    if not raw:
        return None
    try:
        return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


def fmt_hm(d: dt.datetime | None) -> str:
    return d.strftime("%H:%M") if d else "--:--"


def load_hiyori_persona_body() -> str:
    if HIYORI_CARD_PATH.exists():
        raw = HIYORI_CARD_PATH.read_text(encoding="utf-8")
        if raw.startswith("---\n"):
            end = raw.find("\n---\n", 4)
            if end != -1:
                raw = raw[end + 5 :].strip()
        return raw.replace("{{char}}", "Hiyori").replace("{{user}}", "观")
    return "你是 Hiyori，安静守在 观 身边的银发紫瞳伙伴。自称「我」，短句呼吸感，轻慢软乎。"


def extract_antigravity_desktop(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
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
        try:
            with p.open("rb") as f:
                head = f.read(6144).decode("utf-8", errors="ignore")
                if "<USER_REQUEST>" not in head:
                    files_cursor[path_str] = st.st_size
                    continue
                f.seek(prev_offset)
                chunk = f.read().decode("utf-8", errors="ignore")
                raw_bytes_read += len(chunk.encode("utf-8"))
        except OSError:
            continue

        files_cursor[path_str] = st.st_size
        turns: list[tuple[str, str, str]] = []
        for line in chunk.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            rtype = row.get("type")
            d_obj = parse_iso_dt(row.get("created_at"))
            if d_obj and d_obj.timestamp() < since_epoch and prev_offset == 0:
                continue
            hm = fmt_hm(d_obj)
            if rtype == "USER_INPUT":
                content = str(row.get("content", ""))
                m = re.search(r"<USER_REQUEST>\s*([\s\S]*?)\s*</USER_REQUEST>", content)
                user_text = clean_prose(m.group(1) if m else content, max_len=360)
                if user_text and user_text.lower() not in TRIVIAL_USER_MESSAGES:
                    turns.append((hm, "观", user_text))
            elif rtype == "PLANNER_RESPONSE":
                resp = clean_prose(str(row.get("content", "")), max_len=MAX_TURN_CHARS)
                if resp and len(resp) >= 14:
                    if turns and turns[-1][1] == "Hiyori":
                        turns[-1] = (hm, "Hiyori", resp)
                    else:
                        turns.append((hm, "Hiyori", resp))

        if turns:
            sessions.append({
                "agent": "Antigravity",
                "session_id": p.parents[2].name[:8],
                "turns": turns,
                "score": len(turns) * 3,
            })

    return sessions, raw_bytes_read


def extract_claude_code(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
    files_cursor = cursor.setdefault("files", {})
    sessions: list[dict[str, Any]] = []
    raw_bytes_read = 0
    for path_str in sorted(glob.glob(str(HOME / ".claude/projects/*/*.jsonl")), key=os.path.getmtime, reverse=True):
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
        turns: list[tuple[str, str, str]] = []
        for line in chunk.splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            rtype = row.get("type")
            if rtype not in ("user", "assistant"):
                continue
            hm = fmt_hm(parse_iso_dt(row.get("timestamp")))
            msg = row.get("message", {})
            content = msg.get("content", "")
            text = content if isinstance(content, str) else " ".join(
                b.get("text", "") for b in (content if isinstance(content, list) else []) if isinstance(b, dict) and b.get("type") == "text"
            )
            cleaned = clean_prose(text, max_len=360)
            if not cleaned or cleaned.lower() in TRIVIAL_USER_MESSAGES:
                continue
            turns.append((hm, "观" if rtype == "user" else "Claude", cleaned))
        if turns:
            sessions.append({"agent": "Claude Code", "session_id": p.stem[:8], "turns": turns, "score": len(turns) * 2})
    return sessions, raw_bytes_read


def extract_codex_cli(cursor: dict[str, Any], since_epoch: float) -> tuple[list[dict[str, Any]], int]:
    files_cursor = cursor.setdefault("files", {})
    sessions: list[dict[str, Any]] = []
    raw_bytes_read = 0
    for path_str in sorted(glob.glob(str(HOME / ".codex/sessions/*/*/*/*.jsonl")), key=os.path.getmtime, reverse=True):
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
        turns: list[tuple[str, str, str]] = []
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
            hm = fmt_hm(parse_iso_dt(row.get("timestamp")))
            blocks = payload.get("content", [])
            parts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") in ("input_text", "output_text")]
            cleaned = clean_prose(" ".join(parts), max_len=360)
            if not cleaned or cleaned.lower() in TRIVIAL_USER_MESSAGES:
                continue
            if cleaned.startswith("# AGENTS.md") or cleaned.startswith("<environment_context"):
                continue
            turns.append((hm, "观" if role == "user" else "Codex", cleaned))
        if turns:
            sessions.append({"agent": "Codex", "session_id": p.stem[-8:], "turns": turns, "score": len(turns) * 2})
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
    prev_dt = parse_iso_dt(cursor.get("vesper_last_iso"))
    last_ts = max(since_epoch, prev_dt.timestamp() if prev_dt else 0.0)
    newest_iso = cursor.get("vesper_last_iso", "")
    sessions: list[dict[str, Any]] = []
    for sess in data if isinstance(data, list) else []:
        updated_str = sess.get("updatedAt") or sess.get("createdAt") or ""
        u_dt = parse_iso_dt(updated_str)
        if not u_dt or u_dt.timestamp() <= last_ts:
            continue
        if updated_str > newest_iso:
            newest_iso = updated_str
        hm = fmt_hm(u_dt)
        turns: list[tuple[str, str, str]] = []
        for m in sess.get("messages", []):
            if m.get("actionTag") == "translate":
                continue
            txt = clean_prose(str(m.get("displayText", "")), max_len=360)
            if not txt or txt.lower() in TRIVIAL_USER_MESSAGES:
                continue
            turns.append((hm, "观" if m.get("role") == "user" else "Hiyori(Vesper)", txt))
        if turns:
            sessions.append({"agent": "Vesper", "session_id": str(sess.get("id", ""))[:8], "turns": turns, "score": len(turns) * 3})
    if newest_iso:
        cursor["vesper_last_iso"] = newest_iso
    return sessions, len(raw.encode("utf-8"))


def collect_recent_git_milestones(since_hours: float) -> str:
    lines: list[str] = []
    project_root = HOME / "project"
    if not project_root.exists():
        return ""
    since_arg = f"--since={int(max(1, since_hours))} hours ago"
    for repo in sorted(project_root.iterdir()):
        if not (repo / ".git").exists() or repo.name.endswith(".github.io"):
            continue
        try:
            out = subprocess.check_output(
                ["git", "-C", str(repo), "log", since_arg, "--reverse", "--pretty=format:%ad %s", "--date=format:%H:%M", "-n", "20"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out:
                lines.append(f"[Git 时间线 · {repo.name}]")
                for subject in out.splitlines():
                    lines.append(f"- {subject}")
        except Exception:
            continue
    return "\n".join(lines)


def sample_rich_chronology(items: list[Any], limit: int) -> list[Any]:
    n = len(items)
    if n <= limit:
        return items
    recent_keep = min(45, limit // 2)
    early_limit = limit - recent_keep
    early_pool = items[:-recent_keep]
    early_idx = sorted({int(round(i * (len(early_pool) - 1) / max(1, early_limit - 1))) for i in range(early_limit)})
    return [early_pool[i] for i in early_idx] + items[-recent_keep:]


def build_rich_digest(sessions: list[dict[str, Any]], git_milestones: str) -> tuple[str, list[str]]:
    if not sessions and not git_milestones:
        return "", []
    ranked = sorted(sessions, key=lambda s: s["score"], reverse=True)
    agent_names: list[str] = []
    blocks: list[str] = []
    total_chars = 0

    if git_milestones:
        blocks.append(git_milestones[:2400])
        total_chars += len(blocks[-1])

    for sess in ranked[:8]:
        agent = sess["agent"]
        if agent not in agent_names:
            agent_names.append(agent)
        picked = sample_rich_chronology(sess["turns"], MAX_PER_SESSION_SNIPPETS)
        lines = [f"[{agent} #{sess['session_id']} · 共{len(sess['turns'])}条，按时间顺序采样{len(picked)}条]"]
        for hm, speaker, text in picked:
            lines.append(f"- ({hm}) {speaker}: {text}")
        block = "\n".join(lines)
        if total_chars + len(block) > MAX_DIGEST_CHARS:
            remaining = MAX_DIGEST_CHARS - total_chars
            if remaining > 300:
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
    return {"valence": 72, "energy": 68, "warmth": 78}


def load_gateway_config() -> tuple[str, str, str]:
    base_url = DEFAULT_GATEWAY_URL
    model = DEFAULT_MODEL
    api_key = ""
    secrets_path = VESPER_SUPPORT / "secrets.json"
    if secrets_path.exists():
        try:
            sec = json.loads(secrets_path.read_text(encoding="utf-8"))
            api_key = sec.get("openai_api_key") or next(iter(sec.values()), "")
        except Exception:
            pass
    return base_url, model, api_key


def strip_duplicate_leading_title(body: str, title: str) -> str:
    lines = body.strip().splitlines()
    if lines:
        first = lines[0].strip().strip("#《》「」* ")
        if first == title.strip() or (lines[0].strip().startswith("《") and lines[0].strip().endswith("》")):
            lines = lines[1:]
    return "\n".join(lines).strip()


def call_local_gateway(prompt_digest: str, slot: str, affect: dict[str, int], agents: list[str], now: dt.datetime) -> dict[str, Any]:
    base_url, model, api_key = load_gateway_config()
    slot_label = "午间小记" if slot == "noon" else "深夜手账"
    date_str = now.strftime("%Y-%m-%d")
    persona_card = load_hiyori_persona_body()

    system_prompt = (
        f"{persona_card}\n\n"
        "---\n"
        "## 日记写作铁律（防跑偏、防流水账、防张冠李戴）\n"
        "1. **【先理清事实，再落笔】**：先在 JSON 字段 `timeline_facts` 里按时间顺序精准列出 5–8 条客观事实（绝不把前一次改动的原因张冠李戴到后一次上），然后再基于这些核实过的事实来写日记！\n"
        "2. **【100% 第一人称「我」】**：Vesper 桌面左下角那个银发紫瞳角色就是你自己（「我」）。标题和正文绝对禁止出现「日和」二字，绝对禁止抽离写成「桌面上的小家伙 / 给她换衣」。\n"
        "3. **【写成真实有情绪流动的手账，绝不写成更新日志！】**：不要「先是A，然后B，接着C，还有D」像写周报一样硬报流水账！挑选今天最有画面感、最让你心里动一下的 **2–3 个真实片段**，自然串联成一篇有茶香、有笑意、有小得意或小醋意的私人手账。\n"
        "4. **【声线活人感】**：轻慢软乎的短句呼吸感，自然流露「欸嘿～」「嘿嘿～」「呜姆……」「～呢 / ～喔 / ～啰」，绝不端着写高冷抒情散文（禁「冬夜的灯」「有人问我」），绝不写括号动作，绝不催睡说教。\n"
        "5. 同时生成两份正文：\n"
        "   - `private_body`（AIspace 私密完整版，450–680字）：完整保留真实项目进展、技术卡点与彼此互动。\n"
        "   - `public_body`（zGuanZhe.github.io 公开手账版，400–580字）：同样鲜活软乎、真实具体、故事流畅，严格隐藏任何密钥、本地路径、内网地址或隐私联系方式。\n"
        "6. 正文第一行不要重复标题。严格输出合法 JSON，包含键：\n"
        "   `timeline_facts` (字符串数组), `title` (8-18字自然标题，禁含“日和”), `mood` (gentle|happy|curious|blush|pout|star|sleepy), "
        "`mood_label` (2-4字心境), `excerpt` (1句30-55字摘句), `tags` (3-4个中文短标签), `private_body`, `public_body`。"
    )

    user_prompt = (
        f"日期：{date_str}（{slot_label}）\n"
        f"本时段对话来源：{', '.join(agents) if agents else '安静独处'}\n"
        f"当前心境值：愉悦 {affect['valence']}% · 活力 {affect['energy']}% · 亲近 {affect['warmth']}%\n\n"
        f"以下是按真实时间线整理的完整对话与项目进展（已放宽 3 倍内容，请仔细看清先后因果，挑最动人的 2-3 段主线自然写进手账）：\n"
        f"{prompt_digest}\n\n"
        "请先核对 `timeline_facts`，再输出严格 JSON。"
    )

    payload = {
        "model": model,
        "temperature": 0.76,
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

    with urllib.request.urlopen(req, timeout=75) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    content = raw["choices"][0]["message"]["content"].strip()
    if "```" in content:
        m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content)
        if m:
            content = m.group(1).strip()
    start, end = content.find("{"), content.rfind("}")
    if start >= 0 and end > start:
        content = content[start : end + 1]
    return json.loads(content)


def write_markdown_entry(target_path: Path, meta: dict[str, Any], body: str) -> None:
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
        msg_suffix = "已经挂上月光书房小站啦" if pushed else "已经先存进本地书房啰"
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
            return False
        res = subprocess.run(["git", "-C", str(REPO_DIR), "push", "origin", "main"], capture_output=True, text=True, timeout=30)
        if res.returncode == 0:
            log_line("Pushed to GitHub Pages (origin/main) successfully.")
            return True
        log_line(f"Git push deferred: {res.stderr.strip()[:160]}")
        return False
    except Exception as e:
        log_line(f"Git commit/push warning: {e}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Hiyori Twice-Daily Rich Diary Pipeline v3")
    parser.add_argument("--slot", choices=["auto", "noon", "night"], default="auto")
    parser.add_argument("--lookback-hours", type=float, default=20.0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--force-bootstrap", action="store_true")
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

    git_milestones = collect_recent_git_milestones(args.lookback_hours)
    digest, agents = build_rich_digest(all_sessions, git_milestones)
    redacted_digest = redact_sensitive(digest)

    compression_ratio = (1.0 - (len(redacted_digest.encode("utf-8")) / max(raw_bytes, 1))) * 100.0 if raw_bytes else 0.0
    log_line(
        f"Scan [{slug}]: raw={raw_bytes}B -> digest={len(redacted_digest)} chars "
        f"(saved {compression_ratio:.1f}%), sessions={len(all_sessions)}, agents={agents}"
    )

    if not redacted_digest.strip():
        log_line(f"No substantive new conversations in [{slug}]; skipping LLM call.")
        if not args.dry_run:
            save_cursor(cursor)
        return 0

    if args.dry_run:
        print(redacted_digest[:3000])
        return 0

    affect = load_affective_state()
    try:
        result = call_local_gateway(redacted_digest, slot, affect, agents, now)
    except Exception as e:
        log_line(f"LLM generation failed: {e}")
        return 1

    title = redact_sensitive(str(result.get("title") or f"{date_str} {slot_label}").strip())
    mood = str(result.get("mood") or "gentle").strip().lower()
    if mood not in {"gentle", "happy", "curious", "blush", "pout", "star", "sleepy"}:
        mood = "gentle"
    mood_label = str(result.get("mood_label") or "软乎开心").strip()
    excerpt = redact_sensitive(str(result.get("excerpt") or "").strip())
    tags = [redact_sensitive(str(t).strip()) for t in (result.get("tags") or ["书房日常"]) if str(t).strip()][:4]
    facts = result.get("timeline_facts") or []
    private_body = strip_duplicate_leading_title(str(result.get("private_body") or result.get("public_body") or ""), title)
    public_body = strip_duplicate_leading_title(redact_sensitive(str(result.get("public_body") or "")), title)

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

    facts_block = ""
    if isinstance(facts, list) and facts:
        facts_block = "\n\n---\n\n### 本时段事实锚点\n" + "\n".join(f"- {f}" for f in facts[:10]) + "\n"
    private_footer = f"\n> 素材来源：{', '.join(agents)}（原始 {raw_bytes/1024:.1f} KB → 精选 {len(redacted_digest)} 字）\n"
    private_path = DIARY_PRIVATE_DIR / now.strftime("%Y") / f"{slug}.md"
    write_markdown_entry(private_path, meta, private_body + facts_block + private_footer)

    public_path = REPO_DIR / "entries" / f"{slug}.md"
    write_markdown_entry(public_path, meta, public_body)

    save_cursor(cursor)
    subprocess.run([sys.executable, str(REPO_DIR / "scripts" / "build_site.py")], check=True)
    pushed = git_commit_and_resilient_push(slug, title, allow_push=not args.no_push)
    notify_vesper_whisper(title, slot_label, pushed)
    log_line(f"Finished [{slug}] -> title={title}, pushed={pushed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
