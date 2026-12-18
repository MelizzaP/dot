#!/usr/bin/env python3
"""Read the previous Claude Code reply aloud with the shared /speak player.

Usage: speak.py [rate] | speak.py stop | speak.py --dry-run [rate]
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
TAG = re.compile(r"</?[A-Za-z][^>\n]*>")
STRONG = re.compile(r"(\*\*|__)(.+?)\1")
EMPHASIS = re.compile(r"(?<!\w)[*_](\S(?:.*?\S)?)[*_](?!\w)")
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|#+|>+)\s+")
RULE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
SPEAK_STATUS = re.compile(r"speak: (?:reading \d+ words|stopped)")
MAX_INLINE_CODE = 40
DEFAULT_RATE = "300"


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


def to_speech(markdown: str) -> str:
    kept: list[str] = []
    in_fence = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or stripped.startswith("|") or RULE.match(line):
            continue
        kept.append(LIST_MARKER.sub("", line))
    text = "\n".join(kept)
    text = TAG.sub("", text)
    text = LINK.sub(r"\1", text)
    text = URL.sub("", text)
    text = INLINE_CODE.sub(speakable_code, text)
    text = PATH.sub(r"\1", text)
    text = STRONG.sub(r"\2", text)
    text = EMPHASIS.sub(r"\1", text)
    text = re.sub(r"(?<=\w)_(?=\w)", " ", text)
    text = text.replace("→", " to ").replace("`", "")
    text = re.sub(r"[ \t]{2,}", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def replace_playback(text: str | None, rate: str = DEFAULT_RATE) -> None:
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
            process = subprocess.Popen(
                ["fish", "-c", "exec ~/.dot/bin/speak-reply $argv", rate],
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
    rate = args[0] if args else DEFAULT_RATE
    if len(args) > 1 or not rate.isascii() or not rate.isdigit() or int(rate) < 1:
        sys.exit("speak: expected a positive rate or stop")

    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session_id:
        sys.exit("speak: CLAUDE_CODE_SESSION_ID is not set; run this from inside Claude Code")
    text = to_speech(previous_reply(find_transcript(session_id)))
    if not text:
        sys.exit("speak: no previous reply with speakable text")
    if dry_run:
        print(text)
        return
    replace_playback(text, rate)
    print(f"speak: reading {len(text.split())} words")


if __name__ == "__main__":
    main(sys.argv[1:])
