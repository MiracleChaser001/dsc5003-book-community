# Frontend (Vue 3 + Vite + Element Plus)

Owner: **R5**. Nobody else commits here except for small style fixes.

Pages (six):

| Route | Page |
|---|---|
| `/login` | sign in / sign up |
| `/` | book list — search, year filter, sort, paging |
| `/books/:id` | detail — info, tags, rating, reviews, status buttons |
| `/me/shelf` | my shelf, filtered by status |
| `/me` | profile + my reviews |
| — | write review is a dialog on the detail page, not a route |

Start from `docs/api-contract.md`: build `web/mock/books.json` etc. on D2 and
develop against those shapes, so the pages exist before the backend does.
Swapping mock for real endpoints is then a one-line change per call.

```bash
npm create vite@latest . -- --template vue
npm install element-plus axios vue-router
npm run dev      # http://localhost:5173, proxy /api to :5000
```

Proxy `/api` to `http://localhost:5000` in `vite.config.js` so the session
cookie works without CORS.
