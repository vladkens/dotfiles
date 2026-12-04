import { expect, mock, test } from "claude-code/testing"
import type { Engine } from "claude-code/testing"
import type { On } from "claude-code"

type Run = { argv: readonly string[]; stdin?: string; cwd?: string; env?: Record<string, string> }

const PASSED = "pr-gate: passed (quick review found nothing). Push again."
const PUSHED = "To github.com:vladkens/x.git\n   1111111..2222222  feat -> feat\n"
const QUICK = "pr-gate: quick review of 3 changed lines…\n"
const FOUND = "- a.py:1: wrong\n\npr-gate: findings to handle.\n"
const LINE = "pr-gate: the review in /repo has ended."
const ENDED = `${LINE}\n${(QUICK + FOUND).trim()}`

const ran = (stdout: string, exitCode = 0, stderr = "") => {
  return {
    value: { exitCode, stdout, stderr, isStdoutTruncated: false, isStderrTruncated: false },
  }
}

const session = (on: On) => {
  on("session.id", () => ({ value: "s1" }))
  on("session.cwd", () => ({ value: "/repo" }))
  on("ui.log", () => ({ value: undefined }))
}

// The script's answer by subcommand; every call lands in runs.
const script = (on: On, answers: Record<string, ReturnType<typeof ran>>) => {
  const runs: Run[] = []
  on("process.run", (_, e) => {
    runs.push({ argv: e.argv, stdin: e.init?.stdin, cwd: e.init?.cwd, env: e.init?.env })
    return answers[e.argv[4] ?? ""] ?? ran("")
  })

  return runs
}

// A person at the prompt, from the call on: reviews run in the background. The loops' turns
// start and end as told.
const interactive = (on: On) => {
  on("tool.register", (_, e) => ({ value: { tool: `mcp__pr-gate__${e.name}` } }))
  on("session.start", (_, e) => ({ cwd: e.cwd }))
  on("turn.start", (_, e) => ({ turnId: e.turnId }))
  on("turn.complete", (_, e) => ({ text: e.answer }))
  on("classic.Stop", () => ({}))
  on("classic.SubagentStop", () => ({}))

  return ($: Engine) => $.session.start({ cwd: "/", surface: "terminal", isInteractive: true })
}

const done = ($: Engine, turnId: string, agentId?: string) => {
  return $.turn.complete({
    answer: "",
    durationMs: 1,
    isAborted: false,
    turnId,
    agentId,
    reason: "answer",
  })
}

// Reviews that start Codex, then wait for the test to end them, oldest first; the status line
// is cleared once each ended.
const reviews = (on: On) => {
  const spawns: (readonly string[])[] = []
  const waiting: ((x: { text: string; code: number }) => void)[] = []
  const statuses: (string | undefined)[] = []
  const clock = mock.clock(on)
  on("ui.status", (_, e) => (statuses.push(e.text), { value: undefined }))
  on("process.spawn", async function* (_, e) {
    spawns.push(e.argv)
    yield { stream: "stderr" as const, text: QUICK }
    const { text, code } = await new Promise<{ text: string; code: number }>(r => waiting.push(r))
    yield { stream: "stdout" as const, text }
    return { value: { code, signal: null } }
  })

  // Lets the mod's work run until `ok`.
  async function until(ok: () => boolean) {
    for (let i = 0; i < 100 && !ok(); i++) await clock.settle()
    expect(ok()).toBe(true)
  }

  // Ends the oldest review with that output and resolves once the mod has taken its result.
  async function end(text = FOUND, code = 1) {
    const cleared = () => statuses.filter(x => x === undefined).length
    const before = cleared()
    waiting.shift()?.({ text, code })
    await until(() => cleared() > before)
  }

  return { spawns, statuses, end, until }
}

const prompts = (on: On) => {
  const texts: string[] = []
  on("prompt.submit", (_, e) => (texts.push(e.text), { text: e.text }))

  return texts
}

// Rows only the model reads, by their text; with `deny`, the session refuses them.
const notes = (on: On, deny?: string) => {
  const texts: string[] = []
  on("session.append", (_, e, next) => {
    if (deny) return { deny }
    texts.push(e.message.content.map(x => (x.type === "text" ? x.text : "")).join(""))
    return next(e)
  })

  return texts
}

const bash = (on: On, result: object) => {
  const commands: string[] = []
  on("tool.call", { tool: "Bash" }, (_, e) => {
    if (e.tool === "Bash") commands.push(e.command)
    return result as never
  })

  return commands
}

test("denies an unreviewed push without running it", async ($, on) => {
  session(on)
  const runs = script(on, { pre: ran("pr-gate: this push needs a review first.\n", 2) })
  const commands = bash(on, { result: { stdout: "", stderr: PUSHED, interrupted: false } })

  const res = await $.tool.call({ tool: "Bash", command: "git push -u origin feat" })

  expect(res.deny ?? res.text).toContain("needs a review first")
  expect(commands).toEqual([])
  expect(runs.map(x => x.argv.at(-1))).toEqual(["pre"])
  expect(runs[0]?.argv.slice(0, 3)).toEqual(["uv", "run", "--script"])
  expect(JSON.parse(runs[0]?.stdin ?? "")).toEqual({
    command: "git push -u origin feat",
    cwd: "/repo",
  })
})

test("lets a reviewed push run, then records who pushed it", async ($, on) => {
  session(on)
  const runs = script(on, {})
  const commands = bash(on, { result: { stdout: "", stderr: PUSHED, interrupted: false } })

  const res = await $.tool.call({ tool: "Bash", command: "git -C sub push" })

  expect(res.deny).toBeUndefined()
  expect(commands).toEqual(["git -C sub push"])
  expect(runs.map(x => x.argv.at(-1))).toEqual(["pre", "post"])
  expect(JSON.parse(runs[1]?.stdin ?? "")).toEqual({
    command: "git -C sub push",
    cwd: "/repo",
    session_id: "s1",
    stdout: "",
    stderr: PUSHED,
  })
})

test("records nothing after a push that failed", async ($, on) => {
  session(on)
  const runs = script(on, {})
  bash(on, { isError: true, result: "Exit code 1\nerror: failed to push", text: "Exit code 1" })

  const res = await $.tool.call({ tool: "Bash", command: "git push" })

  expect(res.isError).toBe(true)
  expect(runs.map(x => x.argv.at(-1))).toEqual(["pre"])
})

test("lets the push run when the gate itself fails", async ($, on) => {
  session(on)
  on("process.run", () => {
    throw new Error("uv is missing")
  })
  const commands = bash(on, { result: { stdout: "", stderr: PUSHED, interrupted: false } })

  const res = await $.tool.call({ tool: "Bash", command: "git push" })

  expect(res.deny).toBeUndefined()
  expect(commands).toEqual(["git push"])
})

test("hands any command naming push to the script, and only those", async ($, on) => {
  session(on)
  const runs = script(on, { pre: ran("pr-gate: this push needs a review first.\n", 2) })
  const commands = bash(on, { result: { stdout: "", stderr: "", interrupted: false } })

  for (const command of ["FOO=1 git push", "bash -c 'git push'", "ls"]) {
    await $.tool.call({ tool: "Bash", command })
  }

  expect(runs.map(x => JSON.parse(x.stdin ?? "").command)).toEqual([
    "FOO=1 git push",
    "bash -c 'git push'",
  ])
  expect(runs.map(x => x.argv.at(-1))).toEqual(["pre", "pre"])
  expect(commands).toEqual(["ls"])
})

test("keeps the turn going once when CI failed", async ($, on) => {
  session(on)
  const runs = script(on, { stop: ran("pr-gate: CI failed (x#1 (test)).\n", 2) })
  on("classic.Stop", () => ({}))

  const res = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })

  expect(res.block).toBe("pr-gate: CI failed (x#1 (test)).")
  expect(JSON.parse(runs[0]?.stdin ?? "")).toEqual({ session_id: "s1" })
})

test("lets the turn end while CI runs, with a note in the transcript", async ($, on) => {
  on("session.id", () => ({ value: "s1" }))
  on("session.cwd", () => ({ value: "/repo" }))
  const note = "pr-gate: CI is still running (x#1 (test)); a later stop checks it again."
  script(on, { stop: ran(`${note}\n`) })
  const logs: { text: string; to?: string }[] = []
  on("ui.log", (_, e) => (logs.push({ text: e.text, to: e.to }), { value: undefined }))
  on("classic.Stop", () => ({}))

  const res = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })

  expect(res.block).toBeUndefined()
  expect(logs.filter(x => x.to !== "debug").map(x => x.text)).toEqual([note])
})

test("lets the turn end when nothing is waited for", async ($, on) => {
  session(on)
  script(on, { stop: ran("") })
  on("classic.Stop", () => ({}))

  const res = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })

  expect(res.block).toBeUndefined()
})

test("registers the tools and allows them", async ($, on) => {
  const names: string[] = []
  const described: string[] = []
  on("tool.register", (_, e) => {
    names.push(e.name)
    described.push(e.description)
    return { value: { tool: `mcp__pr-gate__${e.name}` } }
  })
  on("session.start", (_, e) => ({ cwd: e.cwd }))

  await $.session.start({ cwd: "/", surface: null, isInteractive: false })

  expect(names).toEqual(["review", "claim", "release", "status"])
  expect(described[0]).toContain("start no reviewer agent")
  expect(described[0]).toContain("Takes up to 45 minutes")
  const check = await $.tool.check({ tool: "mcp__pr-gate__review", input: {} })
  expect(check.decision).toBe("allow")
})

test("serves status, claim and release from the session's repository", async ($, on) => {
  session(on)
  const runs = script(on, {
    status: ran("x  feat  #1  3m ago  green\n"),
    claim: ran("pr-gate: this session owns feat (#12) now.\n"),
    release: ran("", 1, "pr-gate: nobody owns feat.\n"),
  })

  const status = await $.tool.call({ tool: "mcp__pr-gate__status", all: true })
  const claim = await $.tool.call({ tool: "mcp__pr-gate__claim", target: "12", path: "/other" })
  const release = await $.tool.call({ tool: "mcp__pr-gate__release", target: "feat" })
  const empty = await $.tool.call({ tool: "mcp__pr-gate__claim" })

  expect(status.result).toBe("x  feat  #1  3m ago  green")
  expect(claim.result).toBe("pr-gate: this session owns feat (#12) now.")
  expect(release.deny).toBe("pr-gate: nobody owns feat.")
  expect(empty.deny ?? empty.text).toContain("needs a target")
  expect(runs.map(x => x.argv.slice(4))).toEqual([
    ["status", "--all"],
    ["claim", "12"],
    ["release", "feat"],
  ])
  expect(runs.map(x => x.cwd)).toEqual(["/repo", "/other", "/repo"])
  expect(runs[0]?.env).toEqual({ CLAUDE_CODE_SESSION_ID: "s1" })
})

test("waits for a review where nobody is at the prompt, its progress on the status line", async ($, on) => {
  session(on)
  const spawns: { argv: readonly string[]; cwd?: string }[] = []
  const statuses: (string | undefined)[] = []
  on("ui.status", (_, e) => (statuses.push(e.text), { value: undefined }))
  on("process.spawn", async function* (_, e) {
    spawns.push({ argv: e.argv, cwd: e.cwd })
    yield { stream: "stderr" as const, text: "pr-gate: quick review of 3 changed lines…\n" }
    yield { stream: "stdout" as const, text: "- a.py:1: wrong\n\npr-gate: findings to handle.\n" }
    return { value: { code: 1, signal: null } }
  })

  const res = await $.tool.call({
    tool: "mcp__pr-gate__review",
    accept: ["- a.py:1: wrong: it is right"],
  })

  expect(spawns[0]?.argv.slice(4)).toEqual(["review", "--accept=- a.py:1: wrong: it is right"])
  expect(spawns[0]?.cwd).toBe("/repo")
  expect(res.deny).toContain("findings to handle")
  expect(statuses).toEqual(["quick review of 3 changed lines…", undefined])
})

test("hands a skip and its reason to the script", async ($, on) => {
  session(on)
  const spawns: (readonly string[])[] = []
  on("ui.status", () => ({ value: undefined }))
  on("process.spawn", async function* (_, e) {
    spawns.push(e.argv)
    yield { stream: "stdout" as const, text: "pr-gate: passed (review skipped: a revert).\n" }
    return { value: { code: 0, signal: null } }
  })

  const res = await $.tool.call({ tool: "mcp__pr-gate__review", skip: "a revert" })

  expect(spawns[0]?.slice(4)).toEqual(["review", "--skip=a revert"])
  expect(res.result).toContain("review skipped")
})

test("answers a passed review as the tool's result", async ($, on) => {
  session(on)
  on("ui.status", () => ({ value: undefined }))
  on("process.spawn", async function* () {
    yield { stream: "stdout" as const, text: `${PASSED}\n` }
    return { value: { code: 0, signal: null } }
  })

  const res = await $.tool.call({ tool: "mcp__pr-gate__review" })

  expect(res.result).toBe(PASSED)
})

test("tells agents the review runs in the background where a person is at the prompt", async ($, on) => {
  const described: string[] = []
  on("tool.register", (_, e) => (described.push(e.description), { value: { tool: e.name } }))
  on("session.start", (_, e) => ({ cwd: e.cwd }))

  await $.session.start({ cwd: "/", surface: "terminal", isInteractive: true })

  expect(described[0]).toContain("start no reviewer agent")
  expect(described[0]).toContain("runs in the background: the call answers at once")
  expect(described[0]).not.toContain("45 minutes")
})

test("answers once Codex starts, then hands an idle session a line, the result out of sight", async ($, on) => {
  session(on)
  const start = interactive(on)
  const review = reviews(on)
  const sent = prompts(on)
  const hidden = notes(on)
  await start($)

  const res = await $.tool.call({ tool: "mcp__pr-gate__review" })

  expect(res.result).toContain("the quick review of 3 changed lines runs in the background")
  expect(res.result).toContain("start no other review")
  expect(review.statuses).toEqual(["quick review of 3 changed lines…"])
  expect(sent).toEqual([])

  await review.end()
  await review.until(() => sent.length > 0)

  expect(sent).toEqual([LINE])
  expect(hidden).toEqual([ENDED])
  expect(review.statuses).toEqual(["quick review of 3 changed lines…", undefined])
})

test("puts the whole result in the prompt when the session refuses the row out of sight", async ($, on) => {
  session(on)
  const start = interactive(on)
  const review = reviews(on)
  const sent = prompts(on)
  notes(on, "no notes here")
  await start($)

  await $.tool.call({ tool: "mcp__pr-gate__review" })
  await review.end()
  await review.until(() => sent.length > 0)

  expect(sent).toEqual([ENDED])
})

test("answers changes that passed already at once, with nothing in the background", async ($, on) => {
  session(on)
  const start = interactive(on)
  const sent = prompts(on)
  on("ui.status", () => ({ value: undefined }))
  on("process.spawn", async function* () {
    yield { stream: "stdout" as const, text: "pr-gate: these changes have passed already.\n" }
    return { value: { code: 0, signal: null } }
  })
  await start($)

  const res = await $.tool.call({ tool: "mcp__pr-gate__review" })
  await done($, "t1")

  expect(res.result).toBe("pr-gate: these changes have passed already.")
  expect(sent).toEqual([])
})

test("goes on at the stop of the turn a review ended in, once", async ($, on) => {
  session(on)
  script(on, { stop: ran("") })
  const start = interactive(on)
  const review = reviews(on)
  const sent = prompts(on)
  await start($)

  await $.turn.start({ text: "fix it", turnId: "t1" })
  await $.tool.call({ tool: "mcp__pr-gate__review" })
  await review.end()
  const stop = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })
  const again = await $.classic.Stop({ session_id: "s1", stop_hook_active: true })
  await done($, "t1")

  expect(stop.block).toBe(ENDED)
  expect(again.block).toBeUndefined()
  expect(sent).toEqual([])
})

test("hands a review that ended after the stop over as a prompt once the turn ended", async ($, on) => {
  session(on)
  script(on, { stop: ran("") })
  const start = interactive(on)
  const review = reviews(on)
  const sent = prompts(on)
  const hidden = notes(on)
  await start($)

  await $.turn.start({ text: "fix it", turnId: "t1" })
  await $.tool.call({ tool: "mcp__pr-gate__review" })
  const stop = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })
  await review.end()

  expect(stop.block).toBeUndefined()
  expect(sent).toEqual([])

  await done($, "t1")
  await review.until(() => sent.length > 0)

  expect(sent).toEqual([LINE])
  expect(hidden).toEqual([ENDED])
})

test("answers a result nobody heard at the tool's next call, and not again", async ($, on) => {
  session(on)
  script(on, { stop: ran("") })
  const start = interactive(on)
  const review = reviews(on)
  await start($)

  await $.turn.start({ text: "fix it", turnId: "t1" })
  await $.tool.call({ tool: "mcp__pr-gate__review" })
  await review.end()
  const next = await $.tool.call({ tool: "mcp__pr-gate__review", path: "/repo" })
  const stop = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })

  expect(next.deny).toContain(ENDED)
  expect(next.deny).toContain("this call ran no review")
  expect(review.spawns.length).toBe(1)
  expect(stop.block).toBeUndefined()
})

test("hands an agent its review at its stop, or the main loop once the agent ended", async ($, on) => {
  session(on)
  script(on, { stop: ran("") })
  const start = interactive(on)
  const review = reviews(on)
  await start($)
  const agentStop = {
    stop_hook_active: false,
    agent_id: "a1",
    agent_transcript_path: "",
    agent_type: "x",
  }

  await $.turn.start({ text: "fix it", turnId: "t1" })
  await $.turn.start({ text: "push it", turnId: "t2", agentId: "a1" })
  const res = await $.tool.call({ tool: "mcp__pr-gate__review", agentId: "a1" })
  await review.end()
  const mainStop = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })
  const mine = await $.classic.SubagentStop(agentStop)

  expect(res.result).toContain("say in your report that the push waits for this review")
  expect(mainStop.block).toBeUndefined()
  expect(mine.block).toBe(ENDED)

  await $.tool.call({ tool: "mcp__pr-gate__review", agentId: "a1" })
  await done($, "t2", "a1")
  await review.end()
  const late = await $.classic.SubagentStop(agentStop)
  const main = await $.classic.Stop({ session_id: "s1", stop_hook_active: false })

  expect(late.block).toBeUndefined()
  expect(main.block).toBe(ENDED)
})
