import { spawn, type ChildProcess } from "node:child_process"
import { once } from "node:events"
import { Plugin } from "@opencode/plugin"

type Messages = Awaited<ReturnType<Plugin.Context["session"]["context"]>>

let pending: { owner: symbol } | undefined
let playback: { owner: symbol; child: ChildProcess; closed: Promise<void> } | undefined

async function stopPlayback() {
  const current = playback
  if (!current) return
  if (!current.child.killed) current.child.kill()
  await current.closed
}

function latestReply(messages: Messages): string | undefined {
  for (const message of messages.toReversed()) {
    if (message.type !== "assistant" || !message.time.completed || message.error) continue
    if (message.finish && message.finish !== "stop" && message.finish !== "length") continue
    const lastTool = message.content.findLastIndex((part) => part.type === "tool")
    const text = message.content
      .slice(lastTool + 1)
      .filter((part) => part.type === "text")
      .map((part) => part.text)
      .join("\n")
      .trim()
    if (text && text !== "speak: started" && text !== "speak: stopped") return text
  }
}

function isTableDelimiter(line: string | undefined): boolean {
  return (
    line?.includes("|") === true &&
    line
      .trim()
      .replace(/^\||\|$/g, "")
      .split("|")
      .every((cell) => /^:?-+:?$/.test(cell.trim()))
  )
}

const path = /(?<![\w/])(?:~|\.{1,2})?\/(?:[\w.@-]+\/)*([\w.@-]+)(?::\d+(?::\d+)?)?/g

function toSpeech(markdown: string): string {
  const lines = markdown.split(/\r?\n/)
  const kept: string[] = []
  let fence = ""
  for (let index = 0; index < lines.length; index++) {
    const line = lines[index].trim()
    const marker = line.match(/^(`{3,}|~{3,})/)?.[0]
    if (fence) {
      if (marker === line && marker.startsWith(fence)) fence = ""
      continue
    }
    if (marker) {
      fence = marker
      continue
    }
    if (line.includes("|") && isTableDelimiter(lines[index + 1])) {
      index++
      while (lines[index + 1]?.includes("|")) index++
      continue
    }
    if (line.startsWith("|") || /^([-*_])(?:\s*\1){2,}$/.test(line)) continue
    kept.push(line.replace(/^(?:[-*+]|\d+[.)]|#+|>+)\s+/, ""))
  }
  return kept
    .join("\n")
    .replace(/<\/?[A-Za-z][^>\n]*>/g, "")
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, "")
    .replace(/`([^`\n]+)`/g, (_, code: string) => {
      const filename = code.replace(path, "$1")
      return filename.length <= 40 ? filename : ""
    })
    .replace(path, "$1")
    .replace(/(\*\*|__)(.+?)\1/g, "$2")
    .replace(/(?<!\w)[*_](\S(?:.*?\S)?)[*_](?!\w)/g, "$1")
    .replace(/(?<=\w)_(?=\w)/g, " ")
    .replaceAll("→", " to ")
    .replaceAll("`", "")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim()
}

export default Plugin.define({
  id: "local.speak",
  async setup(ctx) {
    if (process.platform !== "darwin") return
    const owner = Symbol()
    await ctx.command.transform((editor) => {
      editor.add({
        name: "speak",
        description: "Read the previous reply with ElevenLabs or macOS [rate | stop]",
        async execute({ sessionID, prompt }) {
          const argument = prompt.text.trim()
          if (argument === "stop") {
            pending = undefined
            await stopPlayback()
            return
          }

          const rate = argument || "300"
          if (!/^\d+$/.test(rate) || !Number.isSafeInteger(Number(rate)) || Number(rate) < 1) {
            throw new Error("Usage: /speak [positive rate | stop]")
          }

          const request = { owner }
          pending = request
          try {
            const reply = latestReply(await ctx.session.context({ sessionID }))
            if (pending !== request) return
            const text = toSpeech(reply ?? "")
            if (!text) throw new Error("No previous reply with speakable text")

            await stopPlayback()
            if (pending !== request) return

            // Load ~/.localrc on each invocation. exec keeps one PID through playback.
            const child = spawn(
              "/opt/homebrew/bin/fish",
              ["-c", "exec ~/.dot/bin/speak-reply $argv", rate],
              { stdio: ["pipe", "ignore", "inherit"] },
            )
            const started = once(child, "spawn")
            const closed = new Promise<void>((resolve) => {
              child.once("close", () => {
                if (playback?.child === child) playback = undefined
                resolve()
              })
            })
            playback = { owner, child, closed }
            child.stdin.on("error", () => child.kill())
            child.stdin.end(text)
            await started
          } finally {
            if (pending === request) pending = undefined
          }
        },
      })
    })

    return async () => {
      if (pending?.owner === owner) pending = undefined
      if (playback?.owner === owner) await stopPlayback()
    }
  },
})
