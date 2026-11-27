# Frontend

The pages of Reps Search (Next.js, TypeScript, Tailwind):

- `/` — landing page.
- `/onboarding` — choose a company and a person (this stands in for sign-in).
- `/search` — the chat page: menu and question history on the left, the answers in the middle, and the sources of an answer on the right (shown only when the answer has sources).
- `/settings` — the user's profile (read-only), light / dark / system, and the voice for reading answers aloud.

Kept in the browser only: the theme and the voice settings (`localStorage`), the chosen user and the
questions asked in this tab (`sessionStorage`). The history keeps question text only, never an answer:
clicking an old question asks it again, so access is checked again.

The chat page keeps the questions and answers of the current session on screen. They live in memory only:
a reload, "New session" or another user clears them. Each question is still sent on its own; the search
does not read the earlier ones.

Reading aloud uses the browser's built-in voice (Web Speech API). Nothing is sent to a server for it.
See the README in the project root for how to run the whole application.

For work on the pages only, with the API already running:

```bash
npm install
npm run dev        # http://localhost:3000
npm run typecheck
npm run lint
npm test
```

`NEXT_PUBLIC_API_URL` (in `.env.local`) is the address of the API as the browser sees it.

"Log out" (on the Settings page) is a stand-in, because the demo has no sign-in: it forgets the chosen user, the question list and
the answers of this tab and opens the landing page.
