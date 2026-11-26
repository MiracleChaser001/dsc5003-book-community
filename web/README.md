# Frontend (Vue 3 + Vite + Element Plus)

```bash
npm install
npm run dev      # http://localhost:5173, proxies /api to http://localhost:5000
npm run build    # production bundle in dist/
```

Pages:

| Route | Page |
|---|---|
| `/login` | sign in / register (two tabs) |
| `/` | book list — title search, year filter, sort, paging, 12 per page |
| `/books/:id` | detail — info, tags, rating, reading status, reviews |
| `/shelf` | my shelf, one tab per reading status |
| `/me` | profile, reading statistics, recent books, my reviews |

Writing, editing and deleting a review happen inline on the detail page; there is
no separate route and no dialog. Only the owner of a review sees the controls.

## Two rules that bite

**Keep `changeOrigin: false` in `vite.config.js`.** The backend compares the
`Host` it received with the `Origin` header to reject cross-site writes. Rewriting
`Host` makes every POST/PUT/DELETE fail with `403 ORIGIN_NOT_ALLOWED`.

**Never call `:5000` from the browser.** The session cookie is `SameSite=Lax`, so
a cross-origin XHR drops it. Everything goes through the proxy on `:5173`.

## Covers

`components/BookCover.vue` paints a placeholder generated from the title first
and fades the remote image in over it once it loads. Treat the remote image as
decoration: if the network is slow, blocked or offline the page must still look
complete.
