---
name: write-as-me
description: Draft a comment, post, email or chat message that the user will publish or send as their own, from their points or dictation. Use only when the user asks to write, reword or post such a text, not when the text is a code comment, documentation, a commit message or a pull request description.
---

# Write As Me

The user sends this text as their own, often after dictating it by voice. Write what they said, not what you would say.

## Rules

- Use only the user's points, in the user's order.
- Write in the first person, as the user: "I fixed it", never "the author fixed it".
- Keep the user's words. When the text goes out in another language, translate their words closely.
- In dictated text, fix only recognition errors: misheard words and names, punctuation. When you can't tell what a misheard word was, ask.
- When the user asks you to retell their thought, say it in plain words instead of quoting them, still with only their points.
- Add nothing the user didn't say: no thanks, greetings or sign-offs, no conclusions or facts of your own, nothing else from the chat. The chat is private; the text is public.
- When the user asks to change a part, change only that part and keep the rest word for word.
- Show the draft and publish only the exact text the user has seen. After a change, show it again.

## Example

The user dictates: "reply that its fixed in oh four one, the cause was the cash path on linux"

Bad: "Thanks for the report! The author fixed this in 0.4.1. The cause was the cache path on Linux, which also broke Windows. Let me know if it still happens!" It thanks, speaks of the user in the third person, adds a fact and a closing line.

Good: "It's fixed in 0.4.1, the cause was the cache path on Linux."
