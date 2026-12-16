---
name: speak
description: Read Claude's previous reply aloud with the speak_text fish function (Karen voice), skipping code blocks, tables, and markdown. Use /speak, /speak <rate>, or /speak stop.
argument-hint: "[rate | stop]"
disable-model-invocation: true
allowed-tools: Bash(python3 -I ~/.claude/skills/speak/speak.py:*)
---

Run exactly this command once, then reply with only its one-line output:

```bash
python3 -I ~/.claude/skills/speak/speak.py $ARGUMENTS
```

Do not summarize, restate, or comment on the reply being read.
