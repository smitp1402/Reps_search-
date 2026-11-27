# Frontend

The start page and the search page of Reps Search (Next.js, TypeScript, Tailwind).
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
