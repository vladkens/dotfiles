import type {
  EngineInterface,
  HookStream,
  ProcessSpawnChunk,
  ProcessSpawnResult,
  Register,
} from "claude-code"

// A cheap, loose prefilter: pr-gate.py parses the command and decides.
const PUSH = /\bpush\b/

// pr-gate.py's line on stderr that a Codex or Claude review starts: from there it runs alone.
const STARTED = /^pr-gate: ((?:quick|deep) review .*?)…?$/m

const PATH = {
  type: "string",
  description: "The repository's directory, absolute; the working directory when left out",
}

const OWNER = {
  type: "object",
  properties: {
    target: { type: "string", description: "A PR number or a branch name" },
    path: PATH,
  },
  required: ["target"],
}

// How a review answers: in the background where a person is at the prompt; else (`-p`, the SDK,
// whose process may end with the turn) once it ended.
const WHEN = {
  background:
    " A review runs in the background: the call answers at once, so keep working and answering" +
    " the person. Its result comes to this conversation when it ends (at the end of a turn, or" +
    " as a message) and says what to do next: push, or handle the findings. Changes that passed" +
    " already answer at once.",
  waited: " Takes up to 45 minutes; the answer says what to do next (push or handle the findings).",
}

const tools = (background: boolean) => [
  {
    name: "review",
    description:
      "Review this branch's code changes since its last review with Codex, or Claude when Codex" +
      " can't (neither: they pass unreviewed): a `git push` of the branch is denied until they" +
      " pass. This is the code review of these changes: start no reviewer agent or other review" +
      " of them." +
      (background ? WHEN.background : WHEN.waited) +
      " `accept` rejects the open findings without changing code, one reason per finding" +
      " (`<finding>: <why it is wrong>`). `skip` passes the changes without a review, for a" +
      " change that needs none (a revert, a version bump, generated code); not to get past" +
      " findings.",
    inputSchema: {
      type: "object",
      properties: {
        accept: { type: "array", items: { type: "string" }, description: "One reason per finding" },
        skip: { type: "string", description: "Why these changes need no review" },
        path: PATH,
      },
    },
    isDeferred: false,
  },
  {
    name: "claim",
    description:
      "Make this session the owner of a PR's CI: it hears once, at the end of a turn, when that" +
      " CI fails. A push makes the session the owner already; claim takes over a PR another" +
      " session pushed.",
    inputSchema: OWNER,
  },
  {
    name: "release",
    description:
      "Stop watching a PR's CI: nobody owns it any more, so no session hears when it fails. For" +
      " CI that can't finish or doesn't matter.",
    inputSchema: OWNER,
    isDeferred: false,
  },
  {
    name: "status",
    description:
      "List the branches this session owns with their PR and CI state; with `all`, every owner" +
      " in the repository.",
    inputSchema: {
      type: "object",
      properties: {
        all: { type: "boolean", description: "Every owner in the repository" },
        path: PATH,
      },
    },
  },
]

type Stream = HookStream<ProcessSpawnChunk, ProcessSpawnResult>

// A review that ended in the background: where it ran, the loop that hears it ("" the main one,
// else an agent's id), and what pr-gate.py said.
type Ended = { cwd: string; loop: string; code: number | null; text: string }

const script = ($: EngineInterface, args: string[]) => {
  return ["uv", "run", "--script", `${$.plugin.root}/pr-gate.py`, ...args]
}

// The hook commands fail open: anything but exit 2 lets the call or the stop go on. Their stdout
// is the block on exit 2, a note for the person on exit 0.
const hook = async ($: EngineInterface, name: string, input: object) => {
  const init = { stdin: JSON.stringify(input), timeoutMs: 30_000 }
  const run = await $.process.run(script($, [name]), init)
  if (run.stderr.trim()) $.ui.log(run.stderr.trim(), { to: "debug" })

  const out = run.stdout.trim()

  return run.exitCode === 2 ? { block: out, note: "" } : { block: "", note: out }
}

const where = async ($: EngineInterface, e: Record<string, unknown>) => {
  const cwd = await $.session.cwd()
  const path = typeof e.path === "string" ? e.path.trim() : ""

  return {
    cwd: !path ? cwd : path.startsWith("/") ? path : `${cwd}/${path}`,
    env: { CLAUDE_CODE_SESSION_ID: await $.session.id() },
  }
}

const answer = (code: number | null, text: string) => {
  const out = text.trim() || `pr-gate exited with ${code}`

  return code === 0 ? { result: out } : { deny: out }
}

const command = async ($: EngineInterface, e: Record<string, unknown>, args: string[]) => {
  try {
    const run = await $.process.run(script($, args), { ...(await where($, e)), timeoutMs: 120_000 })

    return answer(run.exitCode, [run.stdout, run.stderr].filter(x => x.trim()).join("\n"))
  } catch (err) {
    return { deny: `pr-gate couldn't run: ${err}` }
  }
}

const owner = async ($: EngineInterface, e: Record<string, unknown>, name: string) => {
  const target = typeof e.target === "string" ? e.target.trim() : String(e.target ?? "")
  if (!target) return { deny: `pr-gate: ${name} needs a target, a PR number or a branch` }

  return command($, e, [name, target])
}

const progress = ($: EngineInterface, piece: ProcessSpawnChunk) => {
  const line = piece.text.trim().split("\n").at(-1)
  if (piece.stream === "stderr" && line) $.ui.status(line.replace(/^pr-gate: /, ""))
}

const started = (review: string, agent: string | undefined) => {
  const to = agent
    ? "to you at the end of your turn if it ended by then, else to the main conversation: if" +
      " you finish first, say in your report that the push waits for this review"
    : "to this conversation when it ends: at the end of your turn, or as a message of its own"

  return (
    `pr-gate: the ${review} runs in the background. Keep working and answering the person` +
    " meanwhile; don't wait for it, and start no other review of these changes. Its result" +
    ` comes ${to}. A \`git push\` of the branch stays denied until it passes.`
  )
}

const ended = (x: Ended) => `pr-gate: the review in ${x.cwd} has ended.`

const said = (x: Ended) => `${ended(x)}\n${x.text.trim()}`

// The results as a row only the model reads: true once the session took it.
const note = async ($: EngineInterface, text: string) => {
  try {
    const content = [{ type: "text" as const, text }]
    return (await $.session.append({ message: { type: "user", content } })).deny === undefined
  } catch (err) {
    $.ui.log(`pr-gate: the review's result can't go out of sight: ${err}`, { to: "debug" })
    return false
  }
}

// A turn of its own once the session is idle. The person sees a line a review, the model reads
// the results beside it; the prompt carries them when the session refused that row. Never
// awaited: that is after the caller's turn.
const submit = async ($: EngineInterface, xs: Ended[]) => {
  if (!xs.length) return

  const all = xs.map(said).join("\n\n")
  const text = (await note($, all)) ? xs.map(ended).join("\n") : all
  const lost = (why: unknown) =>
    $.ui.log(`pr-gate: a review's result didn't arrive (${why}):\n${all}`)
  $.prompt.submit({ text }).then(
    rs => rs.drop !== undefined && lost(rs.drop),
    err => lost(err),
  )
}

// Background reviews in this session: whether they are on, the loops with a turn running ("" the
// main one, else an agent's id), the ended reviews' results not heard yet, and how many still run.
type Reviews = { background: boolean; turns: Set<string>; ended: Ended[]; running: number }

const take = (rv: Reviews, pick: (x: Ended) => boolean) => {
  const rs = rv.ended.filter(pick)
  rv.ended = rv.ended.filter(x => !pick(x))

  return rs
}

// What a loop's stop goes on with: its blocks and the results it hasn't heard; none to end.
const heard = (rv: Reviews, loop: string, blocks: (string | undefined)[]) => {
  const all = [...blocks, ...take(rv, x => x.loop === loop).map(said)].filter(Boolean)

  return all.length ? all.join("\n\n") : undefined
}

// The loop that started a review hears its result at its stop while its turn runs; else the main
// loop does at its stop, or, while it is idle, as a prompt of its own.
const hand = ($: EngineInterface, rv: Reviews, x: Ended) => {
  if (x.loop && rv.turns.has(x.loop)) rv.ended.push(x)
  else if (rv.turns.has("")) rv.ended.push({ ...x, loop: "" })
  else void submit($, [x])
}

// The rest of a review whose tool call answered when it started.
const follow = async ($: EngineInterface, rv: Reviews, child: Stream, x: Ended) => {
  try {
    for (let piece = await child.next(); !piece.done; piece = await child.next()) {
      x.text += piece.value.text
      progress($, piece.value)
    }
    x.code = (await child.result).code
  } catch (err) {
    x.text += `\npr-gate: the review broke off: ${err}`
  }

  rv.running -= 1
  if (!rv.running) $.ui.status(undefined)
  hand($, rv, x)
}

export const register: Register = on => {
  const rv: Reviews = { background: false, turns: new Set(), ended: [], running: 0 }

  on("session.start", async ($, e, next) => {
    rv.background = e.isInteractive
    for (const tool of tools(rv.background)) await $.tool.register(tool)

    return next(e)
  })

  on("turn.start", ($, e, next) => {
    rv.turns.add(e.agentId ?? "")

    return next(e)
  })

  // Results a loop didn't hear at its stop (one ended after it) go on: an agent's to the main
  // loop, the main loop's as a prompt.
  on("turn.complete", ($, e, next) => {
    const loop = e.agentId ?? ""
    rv.turns.delete(loop)
    const left = take(rv, x => x.loop === loop)
    if (loop) for (const x of left) hand($, rv, { ...x, loop: "" })
    else void submit($, left)

    return next(e)
  })

  on("tool.check", { tool: /^mcp__pr-gate__/ }, () => ({ decision: "allow" }))

  on("tool.call", { tool: "Bash", command: PUSH }, async ($, e, next) => {
    if (e.tool !== "Bash") return next(e)

    let input: { command: string; cwd: string; session_id: string } | undefined
    try {
      input = { command: e.command, cwd: await $.session.cwd(), session_id: await $.session.id() }
      const deny = (await hook($, "pre", { command: input.command, cwd: input.cwd })).block
      if (deny) return { deny }
    } catch (err) {
      $.ui.log(`pr-gate: pre hook failed, not blocking: ${err}`, { to: "debug" })
    }

    const ran = await next(e)
    if (!input || ran.deny !== undefined || ran.isError) return ran

    try {
      await hook($, "post", { ...input, stdout: ran.result.stdout, stderr: ran.result.stderr })
    } catch (err) {
      $.ui.log(`pr-gate: post hook failed, not recording: ${err}`, { to: "debug" })
    }

    return ran
  })

  // CI still running never blocks the stop: the person sees a note, and a later stop looks again.
  on("classic.Stop", async ($, e, next) => {
    const below = await next(e)
    let ci = ""
    try {
      const { block, note } = await hook($, "stop", { session_id: e.session_id })
      if (note) $.ui.log(note)
      ci = block
    } catch (err) {
      $.ui.log(`pr-gate: stop hook failed, not blocking: ${err}`, { to: "debug" })
    }

    const block = heard(rv, "", [below.block, ci])

    return block ? { ...below, block } : below
  })

  on("classic.SubagentStop", async ($, e, next) => {
    const below = await next(e)
    const block = heard(rv, e.agent_id, [below.block])

    return block ? { ...below, block } : below
  })

  // A review runs longer than the ten minutes `$.process.run` allows: spawn it. In the background,
  // the call answers once Codex or Claude starts on it, and the review runs on.
  on("tool.call", { tool: "mcp__pr-gate__review" }, async ($, e) => {
    const accept = Array.isArray(e.accept) ? e.accept.map(String) : []
    const skip = typeof e.skip === "string" ? [`--skip=${e.skip}`] : []
    const at = await where($, e)
    const earlier = take(rv, x => x.cwd === at.cwd)
    if (earlier.length) {
      const again = "pr-gate: this call ran no review; call it again for changes made since."
      const code = earlier.every(x => x.code === 0) ? 0 : 1

      return answer(code, [...earlier.map(said), again].join("\n\n"))
    }

    let text = ""
    try {
      const child = $.process.spawn({
        argv: script($, ["review", ...accept.map(x => `--accept=${x}`), ...skip]),
        ...at,
      })
      for (let piece = await child.next(); !piece.done; piece = await child.next()) {
        text += piece.value.text
        progress($, piece.value)
        const review = rv.background && piece.value.stream === "stderr" && STARTED.exec(text)
        if (review) {
          rv.running += 1
          void follow($, rv, child, { cwd: at.cwd, loop: e.agentId ?? "", code: null, text })

          return { result: started(review[1] ?? "review", e.agentId) }
        }
      }

      return answer((await child.result).code, text)
    } catch (err) {
      return { deny: `pr-gate couldn't run: ${err}\n${text}`.trim() }
    } finally {
      if (!rv.running) $.ui.status(undefined)
    }
  })

  on("tool.call", { tool: "mcp__pr-gate__claim" }, async ($, e) => owner($, e, "claim"))

  on("tool.call", { tool: "mcp__pr-gate__release" }, async ($, e) => owner($, e, "release"))

  on("tool.call", { tool: "mcp__pr-gate__status" }, async ($, e) =>
    command($, e, e.all === true ? ["status", "--all"] : ["status"]),
  )
}
