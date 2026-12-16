---
name: speak
description: Read the previous OpenCode reply aloud with Hope on ElevenLabs when ELEVENLABS_API_KEY is set, or Karen on macOS.
metadata:
  opencode/autoinvoke: false
---

Run the `speak` command once in the current OpenCode session:

```sh
opencode api post "/api/session/$OPENCODE_SESSION_ID/command" --data '{"name":"speak","text":""}'
```

Use `""` for the default rate, `"stop"` to stop playback, or a positive integer as a string for the requested rate. Pass only one of those values as `text`.

On success, reply with `speak: started` or `speak: stopped`. On failure, relay the command error.
