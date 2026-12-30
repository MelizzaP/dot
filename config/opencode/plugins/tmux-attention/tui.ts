import { Plugin } from "@opencode/plugin/tui"
import { execFileSync, spawn } from "node:child_process"
import { createEffect, createRoot } from "solid-js"

type Result = "failed" | "done"

export default Plugin.define({
  id: "local.tmux-attention",
  setup(context) {
    const pane = process.env.TMUX_PANE
    const socket = process.env.TMUX?.match(/^(.+),\d+,\d+$/)?.[1]
    if (!pane || !/^%\d+$/.test(pane) || !socket) return

    const [history, remember] = context.storage.memory<{ seen: Record<string, true> }>("alerts", {
      initial: { seen: {} },
    })
    const helper = `${process.env.HOME}/.dot/bin/tmux-attention-alert`
    let displayed: string | undefined
    let terminalFocused = false
    let result: Result | undefined
    let badge: "input" | Result | undefined
    let generation = 0
    const pending = new Set<string>()
    const answered = new Set<string>()

    function tmux(...args: string[]): string {
      try {
        return execFileSync("tmux", ["-S", socket, ...args], {
          encoding: "utf8",
          stdio: ["ignore", "pipe", "ignore"],
          timeout: 1000,
        }).trimEnd()
      } catch {
        return ""
      }
    }

    function setPaneOption(option: string, value?: string) {
      if (value === undefined) tmux("set-option", "-puq", "-t", pane, option)
      else tmux("set-option", "-p", "-t", pane, option, value)
    }

    function firstSeen(key: string): boolean {
      if (history.seen[key]) return false
      remember((draft) => { draft.seen[key] = true })
      return true
    }

    function belongsToDisplay(sessionID: string): boolean {
      let current: string | undefined = sessionID
      while (current) {
        if (current === displayed) return true
        current = context.data.session.get(current)?.parentID
      }
      return false
    }

    function isReporter(): boolean {
      if (!displayed) return false
      const listed = tmux("list-panes", "-a", "-F", "#{pane_id} #{@opencode_session}")
      const ours = Number(pane.slice(1))
      return !listed.split("\n").some((line) => {
        const [candidate, session] = line.split(" ")
        return session === displayed && Number(candidate.slice(1)) < ours
      })
    }

    function refreshBadge() {
      const attention = pending.size ? "input" : result
      const next = attention && isReporter() ? attention : undefined
      if (next === badge) return
      setPaneOption("@opencode_attention", next)
      badge = next
    }

    function announce(reason: string) {
      if (process.platform !== "darwin" || terminalFocused || !isReporter()) return
      const child = spawn(helper, [pane, reason], { stdio: "ignore" })
      child.on("error", () => {})
      child.unref()
    }

    function inputAsked(sessionID: string, key: string, reason: string) {
      if (!belongsToDisplay(sessionID) || !firstSeen(key)) return
      pending.add(key)
      refreshBadge()
      announce(reason)
    }

    function inputReplied(sessionID: string, key: string) {
      if (!pending.has(key) && !belongsToDisplay(sessionID)) return
      answered.add(key)
      firstSeen(key)
      if (pending.delete(key)) refreshBadge()
    }

    async function refreshPending(sessionID: string, revision: number) {
      const { session } = context.data
      const family = new Set([sessionID, ...session.family(sessionID).filter(belongsToDisplay)])
      await Promise.allSettled([...family].flatMap((id) => [
        session.permission.sync(id),
        session.form.sync(id, session.get(id)?.location ?? context.location),
      ]))
      if (revision !== generation) return

      for (const id of family) {
        for (const request of session.permission.list(id) ?? []) {
          const key = `permission:${request.id}`
          firstSeen(key)
          if (!answered.has(key)) pending.add(key)
        }
        const location = session.get(id)?.location ?? context.location
        for (const form of session.form.list(id, location) ?? []) {
          const key = `form:${form.id}`
          firstSeen(key)
          if (!answered.has(key)) pending.add(key)
        }
      }
      refreshBadge()
    }

    function refreshDisplay() {
      const route = context.ui.router.current()
      const next = route.type === "session" ? route.sessionID : undefined
      if (next === displayed) return
      const revision = ++generation
      displayed = next
      pending.clear()
      answered.clear()
      result = undefined
      setPaneOption("@opencode_session", displayed)
      refreshBadge()
      if (displayed) void refreshPending(displayed, revision)
    }

    setPaneOption("@opencode_session")
    setPaneOption("@opencode_attention")
    const disposeRoute = createRoot((dispose) => {
      createEffect(refreshDisplay)
      return dispose
    })
    const stop = context.data.listen(({ details: event }) => {
      refreshDisplay()
      switch (event.type) {
        case "permission.asked":
          inputAsked(event.data.sessionID, `permission:${event.data.id}`, "Permission needed")
          break
        case "permission.replied":
          inputReplied(event.data.sessionID, `permission:${event.data.requestID}`)
          break
        case "form.created":
          inputAsked(event.data.form.sessionID, `form:${event.data.form.id}`, "Question waiting")
          break
        case "form.replied":
        case "form.cancelled":
          inputReplied(event.data.sessionID, `form:${event.data.id}`)
          break
        case "session.execution.started":
        case "session.execution.interrupted":
          if (event.data.sessionID !== displayed || !firstSeen(event.id)) break
          result = undefined
          refreshBadge()
          break
        case "session.execution.succeeded":
        case "session.execution.failed":
          if (event.data.sessionID !== displayed || !firstSeen(event.id)) break
          if (terminalFocused) break
          result = event.type === "session.execution.failed" ? "failed" : "done"
          refreshBadge()
          if (result === "failed") announce("Turn failed")
          break
      }
    })

    function focus() {
      terminalFocused = true
      result = undefined
      refreshBadge()
    }

    function blur() {
      terminalFocused = false
    }

    context.renderer.on("focus", focus)
    context.renderer.on("blur", blur)
    return () => {
      ++generation
      disposeRoute()
      stop()
      context.renderer.off("focus", focus)
      context.renderer.off("blur", blur)
      setPaneOption("@opencode_session")
      setPaneOption("@opencode_attention")
    }
  },
})
