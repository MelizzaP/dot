---
name: speak
description: Read the previous OpenCode reply aloud. Use quality for ElevenLabs and tables to include labeled rows.
metadata:
  opencode/autoinvoke: false
---

Run the `speak` command once in the current OpenCode session:

```sh
opencode api post "/api/session/$OPENCODE_SESSION_ID/command" --data '{"name":"speak","text":""}'
```

Pass the arguments after `/speak` as one string in `text`. Use only these forms:

- `""` uses the macOS system voice at 350 words per minute. A positive integer such as `"400"` overrides the rate.
- `"quality"` uses ElevenLabs at natural speed for this reply only. Append a positive integer to adjust the speed, as in `"quality 360"` for 1.2x.
- Both voices skip tables by default. Use `"tables"` or `"quality tables"` to include them in place. Each row starts with its first cell, then pairs the remaining values with their column labels.
- Put the rate last, as in `"tables 400"` or `"quality tables 360"`.
- `"stop"` stops either voice.

If ElevenLabs is unavailable, the player uses the system voice automatically.

On success, reply with `speak: started` or `speak: stopped`. On failure, relay the command error.
