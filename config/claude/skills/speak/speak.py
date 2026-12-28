#!/usr/bin/env python3
"""Read the previous Claude Code reply aloud with the shared /speak player.

Usage: speak.py [--dry-run] [quality] [tables] [rate] | speak.py stop
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

STATE_DIR = Path(tempfile.gettempdir()) / "claude-speak"
PID_FILE = STATE_DIR / "pgid"

PATH = re.compile(r"(?<![\w/])(?:~|\.{1,2})?/(?:[\w.@-]+/)*([\w.@-]+)(?::\d+(?::\d+)?)?")
URL = re.compile(r"https?://\S+")
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
INLINE_CODE = re.compile(r"`([^`\n]+)`")
CELL_SEPARATOR = re.compile(r"(?<!\\)\|")
TAG = re.compile(r"</?[A-Za-z][^>\n]*>")
STRONG = re.compile(r"(\*\*|__)(.+?)\1")
EMPHASIS = re.compile(r"(?<!\w)[*_](\S(?:.*?\S)?)[*_](?!\w)")
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|#+|>+)\s+")
RULE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
FENCE = re.compile(r"`{3,}|~{3,}")
SPEAK_STATUS = re.compile(r"speak: (?:reading \d+ words|stopped)")
MAX_INLINE_CODE = 40


def find_transcript(session_id: str) -> Path:
    config_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    projects = config_dir / "projects"
    matches = sorted(projects.glob(f"*/{session_id}.jsonl"), key=lambda p: p.stat().st_mtime)
    if not matches:
        sys.exit(f"speak: no transcript found for session {session_id}")
    return matches[-1]


def is_prompt(entry: dict) -> bool:
    """A user entry that opens a turn: typed text or a slash command, not a tool result or meta."""
    if entry.get("isMeta"):
        return False
    content = entry.get("message", {}).get("content")
    if isinstance(content, str):
        return True
    return any(block.get("type") == "text" for block in content or [])


def previous_reply(transcript: Path) -> str:
    finished = ""
    segment: list[str] = []
    last_text = ""
    with transcript.open() as lines:
        for raw in lines:
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if entry.get("isSidechain") or entry.get("type") not in ("user", "assistant"):
                continue
            if entry["type"] == "user":
                if is_prompt(entry):
                    reply = ("\n\n".join(segment) or last_text).strip()
                    if reply and not SPEAK_STATUS.fullmatch(reply):
                        finished = reply
                    segment, last_text = [], ""
                continue
            for block in entry.get("message", {}).get("content") or []:
                if block.get("type") == "text" and block.get("text", "").strip():
                    segment.append(block["text"])
                    last_text = block["text"]
                elif block.get("type") == "tool_use":
                    # Text before a tool call is narration; the reply is what follows the last call.
                    segment = []
    # The /speak invocation opened the newest turn, so the reply to read closed an earlier one.
    return finished


def speakable_code(match: re.Match) -> str:
    code = match.group(1)
    if PATH.fullmatch(code):
        return PATH.sub(r"\1", code)
    return "" if len(code) > MAX_INLINE_CODE else code


def inline_speech(text: str) -> str:
    text = TAG.sub("", text)
    text = LINK.sub(r"\1", text)
    text = URL.sub("", text)
    text = INLINE_CODE.sub(speakable_code, text)
    text = PATH.sub(r"\1", text)
    text = STRONG.sub(r"\2", text)
    text = EMPHASIS.sub(r"\1", text)
    text = re.sub(r"(?<=\w)_(?=\w)", " ", text)
    text = text.replace("→", " to ").replace("`", "")
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def table_cells(line: str) -> list[str]:
    line = line.strip()
    if "|" not in line or FENCE.match(line):
        return []
    escaped = INLINE_CODE.sub(lambda span: CELL_SEPARATOR.sub(r"\\|", span[0]), line)
    cells = CELL_SEPARATOR.split(escaped)
    if len(cells) < 2:
        return []
    if not cells[0]:
        cells.pop(0)
    if not cells[-1]:
        cells.pop()
    return [cell.strip().replace(r"\|", "|") for cell in cells]


def table_headers(line: str, separator: str) -> list[str]:
    if "|" not in line:
        return []
    dividers = table_cells(separator)
    if not dividers or not all(re.fullmatch(r":?-+:?", cell) for cell in dividers):
        return []
    headers = table_cells(line)
    if len(headers) != len(dividers):
        return []
    return [inline_speech(h).removesuffix(":") or f"Column {i}" for i, h in enumerate(headers, 1)]


def speak_row(headers: list[str], cells: list[str]) -> str:
    parts = []
    for index, (header, cell) in enumerate(zip(headers, cells)):
        value = inline_speech(cell)
        if not value:
            continue
        value = re.sub(r"(?<=\d)\s*%", " percent", value)
        value = re.sub(
            r"\b(\d+(?:\.\d+)?)\s*ms\b",
            lambda m: m[1] + (" millisecond" if m[1] == "1" else " milliseconds"),
            value,
        )
        part = f"{header}: {value}" if index else value
        parts.append(part if part.endswith((".", "!", "?")) else part + ".")
    return " ".join(parts)


def to_speech(markdown: str, *, tables: bool = False) -> str:
    lines = markdown.splitlines()
    kept: list[str] = []
    fence = ""
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        marker = FENCE.match(line)
        if fence:
            if marker and marker[0] == line and line.startswith(fence):
                fence = ""
            continue
        if marker:
            fence = marker[0]
            continue

        headers = table_headers(line, lines[index]) if index < len(lines) else []
        if headers:
            index += 1
            while index < len(lines) and (row := table_cells(lines[index])):
                if tables:
                    kept.append(speak_row(headers, row))
                index += 1
            continue
        if line.startswith("|") or RULE.match(line):
            continue
        kept.append(inline_speech(LIST_MARKER.sub("", line)))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def replace_playback(text: str | None, *args: str) -> None:
    """Serialize stop and replacement across concurrent Claude Code sessions."""
    STATE_DIR.mkdir(mode=0o700, exist_ok=True)
    with PID_FILE.open("a+") as pgid:
        fcntl.flock(pgid, fcntl.LOCK_EX)
        pgid.seek(0)
        with contextlib.suppress(ValueError, ProcessLookupError, PermissionError):
            previous = int(pgid.read())
            if previous > 1:
                os.killpg(previous, signal.SIGTERM)
        pgid.truncate(0)
        if text is None:
            return

        with tempfile.TemporaryFile() as stdin:
            stdin.write(text.encode())
            stdin.seek(0)
            flags = "-c" if args and args[0] == "quality" else "-Nc"
            process = subprocess.Popen(
                ["fish", flags, "exec ~/.dot/bin/speak-reply $argv", *args],
                stdin=stdin,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        pgid.write(str(process.pid))


def main(args: list[str]) -> None:
    dry_run = "--dry-run" in args
    args = [arg for arg in args if arg != "--dry-run"]
    if args == ["stop"]:
        replace_playback(None)
        print("speak: stopped")
        return
    rate_index = 1 if args[:1] == ["quality"] else 0
    tables = len(args) > rate_index and args[rate_index] == "tables"
    if tables:
        args.pop(rate_index)
    rates = args[rate_index:]
    if rates and (len(rates) > 1 or not re.fullmatch(r"0*[1-9][0-9]*", rates[0])):
        sys.exit("speak: usage: /speak [quality] [tables] [positive rate] | /speak stop")

    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session_id:
        sys.exit("speak: CLAUDE_CODE_SESSION_ID is not set; run this from inside Claude Code")
    text = to_speech(previous_reply(find_transcript(session_id)), tables=tables)
    if not text:
        sys.exit("speak: no previous reply with speakable text")
    if dry_run:
        print(text)
        return
    replace_playback(text, *args)
    print(f"speak: reading {len(text.split())} words")


if __name__ == "__main__":
    main(sys.argv[1:])
