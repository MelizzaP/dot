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

const fenceMarker = /^(?:`{3,}|~{3,})/
const inlineCode = /`([^`\n]+)`/g
const cellSeparator = /(?<!\\)\|/g
const path = /(?<![\w/])(?:~|\.{1,2})?\/(?:[\w.@-]+\/)*([\w.@-]+)(?::\d+(?::\d+)?)?/g

function tableCells(line: string): string[] {
  const text = line.trim()
  if (!text.includes("|") || fenceMarker.test(text)) return []
  const escaped = text.replace(inlineCode, (span) => span.replace(cellSeparator, "\\|"))
  const cells = escaped.split(cellSeparator)
  if (cells.length < 2) return []
  if (cells[0] === "") cells.shift()
  if (cells.at(-1) === "") cells.pop()
  return cells.map((cell) => cell.trim().replaceAll("\\|", "|"))
}

function tableHeaders(line: string, separator: string | undefined): string[] {
  if (!line.includes("|") || !separator) return []
  const dividers = tableCells(separator)
  if (!dividers.length || !dividers.every((cell) => /^:?-+:?$/.test(cell))) return []
  const headers = tableCells(line)
  if (headers.length !== dividers.length) return []
  return headers.map((header, i) => inlineSpeech(header).replace(/:$/, "") || `Column ${i + 1}`)
}

function speakRow(headers: string[], cells: string[]): string {
  const parts: string[] = []
  for (const [index, header] of headers.entries()) {
    const value = inlineSpeech(cells[index] ?? "")
      .replace(/(?<=\d)\s*%/g, " percent")
      .replace(/\b(\d+(?:\.\d+)?)\s*ms\b/g, (_, n: string) => n + (n === "1" ? " millisecond" : " milliseconds"))
    if (!value) continue
    const part = index ? `${header}: ${value}` : value
    parts.push(/[.!?]$/.test(part) ? part : part + ".")
  }
  return parts.join(" ")
}

function toSpeech(markdown: string, tables: boolean): string {
  const lines = markdown.split(/\r?\n/)
  const kept: string[] = []
  let fence = ""
  for (let index = 0; index < lines.length; index++) {
    const line = lines[index].trim()
    const marker = line.match(fenceMarker)?.[0]
    if (fence) {
      if (marker === line && marker.startsWith(fence)) fence = ""
      continue
    }
    if (marker) {
      fence = marker
      continue
    }
    const headers = tableHeaders(line, lines[index + 1])
    if (headers.length) {
      index++
      while (index + 1 < lines.length) {
        const row = tableCells(lines[index + 1])
        if (!row.length) break
        if (tables) kept.push(speakRow(headers, row))
        index++
      }
      continue
    }
    if (line.startsWith("|") || /^([-*_])(?:\s*\1){2,}$/.test(line)) continue
    kept.push(inlineSpeech(line.replace(/^(?:[-*+]|\d+[.)]|#+|>+)\s+/, "")))
  }
  return kept
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim()
}

function inlineSpeech(text: string): string {
  return text
    .replace(/<\/?[A-Za-z][^>\n]*>/g, "")
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, "")
    .replace(inlineCode, (_, code: string) => {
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
        description:
          "Read the previous reply: [quality] [tables] [rate] or stop. Defaults to macOS at 350 WPM. Use quality for ElevenLabs.",
        async execute({ sessionID, prompt }) {
          const argument = prompt.text.trim()
          if (argument === "stop") {
            pending = undefined
            await stopPlayback()
            return
          }

          const args = argument ? argument.split(/\s+/) : []
          const quality = args[0] === "quality"
          const rateIndex = quality ? 1 : 0
          const tables = args[rateIndex] === "tables"
          if (tables) args.splice(rateIndex, 1)
          const [rate, extra] = args.slice(rateIndex)
          if (
            extra !== undefined ||
            (rate !== undefined && (!/^0*[1-9]\d*$/.test(rate) || !Number.isSafeInteger(Number(rate))))
          ) {
            throw new Error("Usage: /speak [quality] [tables] [positive rate] | /speak stop")
          }

          const request = { owner }
          pending = request
          try {
            const reply = latestReply(await ctx.session.context({ sessionID }))
            if (pending !== request) return
            const text = toSpeech(reply ?? "", tables)
            if (!text) throw new Error("No previous reply with speakable text")

            await stopPlayback()
            if (pending !== request) return

            // Only ElevenLabs needs ~/.localrc. exec keeps one PID through playback.
            const child = spawn(
              "/opt/homebrew/bin/fish",
              [quality ? "-c" : "-Nc", "exec ~/.dot/bin/speak-reply $argv", ...args],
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
