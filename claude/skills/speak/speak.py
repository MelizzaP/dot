#!/usr/bin/env python3
"""Read the previous Claude Code reply aloud through the speak_text fish function.

Usage: speak.py [rate] | speak.py stop | speak.py --dry-run [rate]
"""

from __future__ import annotations

import contextlib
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
TEXT_FILE = STATE_DIR / "reply.txt"
SPEAK_TEXT = Path.home() / ".config" / "fish" / "functions" / "speak_text.fish"

PATH = re.compile(r"(?<![\w/])(?:~|\.{1,2})?/(?:[\w.@-]+/)*([\w.@-]+)(?::\d+(?::\d+)?)?")
URL = re.compile(r"https?://\S+")
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
INLINE_CODE = re.compile(r"`([^`\n]+)`")
TAG = re.compile(r"</?[A-Za-z][^>\n]*>")
STRONG = re.compile(r"(\*\*|__)(.+?)\1")
EMPHASIS = re.compile(r"(?<!\w)[*_](\S(?:.*?\S)?)[*_](?!\w)")
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|#+|>+)\s+")
RULE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
MAX_INLINE_CODE = 40
DEFAULT_RATE = "300"


def find_transcript(session_id: str) -> Path:
    projects = Path.home() / ".claude" / "projects"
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
    finished: list[str] = []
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
                    finished.append("\n\n".join(segment) or last_text)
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
    return next((text for text in reversed(finished) if text.strip()), "")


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


def stop() -> None:
    with contextlib.suppress(FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        os.killpg(int(PID_FILE.read_text()), signal.SIGTERM)
    PID_FILE.unlink(missing_ok=True)


def speak(text: str, rate: str | None) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    TEXT_FILE.write_text(text)
    with TEXT_FILE.open() as stdin:
        process = subprocess.Popen(
            # --no-config skips shell startup (mise, prompts); load only the function we need.
            ["fish", "--no-config", "-c", f"source {SPEAK_TEXT}; speak_text $argv"]
            + ([rate] if rate else []),
            stdin=stdin,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    PID_FILE.write_text(str(process.pid))


def main(args: list[str]) -> None:
    dry_run = "--dry-run" in args
    args = [arg for arg in args if arg != "--dry-run"]
    if args[:1] == ["stop"]:
        stop()
        print("speak: stopped")
        return
    rate = args[0] if args else DEFAULT_RATE
    if rate and not rate.isdigit():
        sys.exit(f"speak: rate must be words per minute, got {rate!r}")

    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session_id:
        sys.exit("speak: CLAUDE_CODE_SESSION_ID is not set; run this from inside Claude Code")
    text = to_speech(previous_reply(find_transcript(session_id)))
    if not text:
        sys.exit("speak: no previous reply with speakable text")
    if dry_run:
        print(text)
        return
    stop()
    speak(text, rate)
    print(f"speak: reading {len(text.split())} words")


if __name__ == "__main__":
    main(sys.argv[1:])
