---
name: speak
description: Read Claude's previous reply aloud with Hope on ElevenLabs when ELEVENLABS_API_KEY is set, or Karen on macOS.
argument-hint: "[rate | stop]"
disable-model-invocation: true
allowed-tools: Bash(python3 -I ~/.claude/skills/speak/speak.py:*)
---

Accept an empty argument, a positive integer, or `stop`. Run this command once and reply with only its one-line output:

```bash
python3 -I ~/.claude/skills/speak/speak.py $ARGUMENTS
```

Do not summarize, restate, or comment on the reply being read.
