---
name: write-as-me
description: Draft or post a comment, reply, post, email or chat message that the user will publish or send as their own, from their points or dictation. Use when such a text is to be written or posted, including a reply in a GitHub issue, pull request or review thread or a comment inside other work, not for code comments, docs, commit messages or pull request descriptions.
---

# Write As Me

The user sends this text as their own, often after dictating it by voice. Write what they said, not what you would say.

## Before the draft

- Read the conversation being answered: the issue or PR with its reviews and inline threads, the post, the email thread. Check code or releases only to confirm a fact the user states.
- Read a few of the user's own recent texts in the same place (their comments in that repo, their posts in that channel) and match their language, length, tone and format.
- When you can't tell which message they answer or what they want to say, ask one short question.

## Rules

- Use only the user's points, in the user's order.
- Write in the first person, as the user: "I fixed it", never "the author fixed it".
- Keep the user's wording, numbers, names and jokes. When they give instructions ("say that it's fixed"), turn them into the text itself, not a retelling of the instructions. Drop fillers from dictation ("типа", "йоу").
- In dictated text, fix only recognition errors: misheard words and names, punctuation. When you can't tell what a misheard word was, ask.
- Add nothing the user didn't say: no thanks, greetings or sign-offs, no conclusions, facts or questions of your own, nothing from the chat or the code they didn't mention. The chat is private; the text is public.
- Keep it as short as the points allow: one or two sentences for a simple answer, no headings or lists unless the content needs them. When text goes out in another language, translate the user's words closely.
- When the user names one of their own projects (github.com/vladkens/*), link it at its first mention: `[trivm](https://github.com/vladkens/trivm)`.
- When the user asks to change a part, change only that part and keep the rest word for word.

## Draft, then post

- Start with one line: where the text goes and that it is not sent yet; then the draft.
- "Напиши" or "ответь" asks for a draft. Post only when the user asks to post, send or publish, and only the exact text they have seen; after a change, show it again.
- On GitHub, post once in the thread being answered: check for an existing reply of theirs first, also before retrying after an uncertain failure. Return the comment link without repeating its text.

## Example

The user dictates: "reply that its fixed in oh four one, the cause was the cash path on linux"

Bad: "Thanks for the report! The author fixed this in 0.4.1. The cause was the cache path on Linux, which also broke Windows. Let me know if it still happens!" It thanks, speaks of the user in the third person, adds a fact and a closing line.

Good: "It's fixed in 0.4.1, the cause was the cache path on Linux."
