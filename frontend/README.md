# Frontend

The pages of Reps Search (Next.js, TypeScript, Tailwind):

- `/` — landing page.
- `/onboarding` — choose a company and a person (this stands in for sign-in).
- `/search` — the chat page: menu and question history on the left, the answers in the middle, and the sources of an answer on the right (shown only when the answer has sources).
- `/settings` — the user's profile (read-only), light / dark / system, and the voice for reading answers aloud.

Kept in the browser only: the theme and the voice settings (`localStorage`), the chosen user and their
chat sessions (`sessionStorage`, so they end with the browser tab).

A session is the questions and answers between two clicks on "New session". The menu lists the saved
sessions by their first question; a click shows a session again as it was and asks nothing. A saved answer
is a copy from the time it was given, so it is not checked against the user's access again when it is shown.
That is why sessions stay in the tab, per user, and "Log out" removes them. Each question is still sent on
its own; the search does not read the earlier ones.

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

"Log out" (on the Settings page) is a stand-in, because the demo has no sign-in: it forgets the chosen user and their saved
sessions in this tab and opens the landing page.
