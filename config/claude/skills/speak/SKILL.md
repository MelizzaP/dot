---
name: speak
description: Read Claude's previous reply aloud. Use quality for ElevenLabs and tables to include labeled rows.
argument-hint: "[quality] [tables] [rate] | stop"
disable-model-invocation: true
allowed-tools: Bash(python3 -I "${CLAUDE_SKILL_DIR}/speak.py":*)
---

Accept `/speak [quality] [tables] [rate]` or `/speak stop`. Rates must be positive integers.

- `/speak [rate]` uses the macOS system voice at 350 words per minute by default.
- `/speak quality [rate]` uses ElevenLabs for this reply only. The default is natural speed. `/speak quality 360` requests 1.2x speed.
- Both voices skip tables by default. Use `/speak tables` or `/speak quality tables` to include them in place. Each row starts with its first cell, then pairs the remaining values with their column labels.
- Put the rate last, as in `/speak tables 400` or `/speak quality tables 360`.
- `/speak stop` stops either voice.

If ElevenLabs is unavailable, the player uses the system voice automatically.

Run this command once with the supplied arguments and reply with only its one-line output:

```bash
python3 -I "${CLAUDE_SKILL_DIR}/speak.py" $ARGUMENTS
```

Do not summarize, restate, or comment on the reply being read.
