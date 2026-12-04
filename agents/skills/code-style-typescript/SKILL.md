---
name: code-style-typescript
description: Apply the user's established coding style to TypeScript code. Use when the user asks to implement, refactor, or review TypeScript or JavaScript code in their personal style, not for generic TypeScript guidance.
---

## Format and Names

- Follow the project's Prettier settings; the usual default is 2 spaces, 100 columns, no semicolons, double quotes, trailing commas, and sorted imports.
- Write every function as an arrow constant, not a `function` declaration: `const parsePair = (pair: string) => …`, `export const getOpName = (ctx: Context, op: OpConfig) => { … }`.
- Name module constants in PascalCase (`DefaultOptions`, `HttpMethods`, `PathKeep`), with `as const` on fixed lists. Use short locals such as `x`, `i`, `val`, `tmp`, `ctx`, `op`, `obj`.

## Types and Logic

- Describe records with `type X = { … }`; use `interface` or `class` only for a public API that is extended or holds state, such as an HTTP client.
- Chain `map`, `filter` and `join` for transformations, and reassign a local as it is normalized (`url = url.trim()`).
- Return early on one line for empty or finished cases: `if (!tmp.length) return ""`.
- Write the least code that does the task: no helpers, options, fallbacks or abstractions nobody asked for.

## Tests and Comments

- Test with `node:test` and `node:assert` (`strictEqual as equal`), run by `tsx --test`; name each test by the behavior it checks.
- Comments are one short lowercase line, often an example: `// eg: SSHKey -> sshKey`, `// /api/v1.0/users -> /users`.
