# API Contract

Frozen on **D2**. Owner: R3. Frontend (R5) builds against this document with
mock data from D2, so nobody waits for the backend.

Two rules:

- Changing an endpoint means changing this table **first**, then the code.
- Every response is JSON. Field names are `snake_case`.

---

## Conventions

**Base path** — `/api`

**Auth** — Flask session cookie. Endpoints marked 🔒 return `401` when there is
no session.

**Paging** — `?page=1&page_size=20`. `page` starts at 1, `page_size` max 100.
Paged responses look like:

```json
{ "items": [ ... ], "total": 137, "page": 1, "page_size": 20 }
```

**Errors** — always the same shape:

```json
{ "error": { "code": "BOOK_NOT_FOUND", "message": "book 999 does not exist" } }
```

| HTTP | code | when |
|---|---|---|
| 400 | `VALIDATION_ERROR` | missing field, rating out of 1–5, bad status |
| 401 | `UNAUTHORIZED` | not logged in |
| 403 | `FORBIDDEN` | editing someone else's review |
| 404 | `BOOK_NOT_FOUND` / `REVIEW_NOT_FOUND` | no such row |
| 409 | `DUPLICATE_USERNAME` / `DUPLICATE_EMAIL` / `DUPLICATE_REVIEW` | unique constraint hit |
| 500 | `INTERNAL_ERROR` | unhandled |

---

## Endpoint list (20)

| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 1 | GET | `/api/health` | — | liveness check |
| 2 | POST | `/api/auth/register` | — | sign up |
| 3 | POST | `/api/auth/login` | — | sign in |
| 4 | POST | `/api/auth/logout` | 🔒 | sign out |
| 5 | GET | `/api/auth/me` | 🔒 | current user |
| 6 | GET | `/api/books` | — | list / search / filter / sort |
| 7 | GET | `/api/books/{book_id}` | — | detail (view + tags) |
| 8 | GET | `/api/books/{book_id}/reviews` | — | reviews of one book |
| 9 | POST | `/api/books/{book_id}/reviews` | 🔒 | create or update my review |
| 10 | PUT | `/api/reviews/{review_id}` | 🔒 | edit my review |
| 11 | DELETE | `/api/reviews/{review_id}` | 🔒 | delete my review |
| 12 | GET | `/api/me/reviews` | 🔒 | reviews I wrote |
| 13 | PUT | `/api/books/{book_id}/reading-status` | 🔒 | set shelf status |
| 14 | GET | `/api/books/{book_id}/reading-status` | 🔒 | my status for this book |
| 15 | DELETE | `/api/books/{book_id}/reading-status` | 🔒 | remove from shelf |
| 16 | GET | `/api/me/shelf` | 🔒 | my shelf, filter by status |
| 17 | GET | `/api/tags` | — | all tags |
| 18 | GET | `/api/authors/{author_id}` | — | author + their books |
| 19 | GET | `/api/publishers/{publisher_id}` | — | publisher + their books |
| 20 | GET | `/api/me/stats` | 🔒 | counts for the profile page |

---

## Details

### 3 · POST `/api/auth/login`

```json
// request
{ "username": "alice", "password": "Password123!" }

// 200
{ "user_id": 1, "username": "alice", "email": "alice@example.com" }
```

`401 UNAUTHORIZED` for wrong username or password — same message for both, so
the response does not reveal which one exists.

### 6 · GET `/api/books`

| Query param | Type | Default | Notes |
|---|---|---|---|
| `q` | string | — | title search, `LIKE 'q%'` (prefix, uses the index) |
| `year` | int | — | exact publish year |
| `tag` | string | — | tag name |
| `sort` | string | `rating` | `rating` \| `year` \| `title` |
| `page`, `page_size` | int | 1, 20 | |

```json
// 200
{
  "items": [
    { "book_id": 42, "title": "The Da Vinci Code", "publish_year": 2003,
      "avg_rating": 3.80, "review_count": 128, "cover_url": "https://..." }
  ],
  "total": 5000, "page": 1, "page_size": 20
}
```

### 7 · GET `/api/books/{book_id}`

```json
// 200  (books fields come from v_book_detail)
{
  "book_id": 42, "title": "The Da Vinci Code", "isbn": "0385504209",
  "publish_year": 2003, "publisher_name": "Doubleday",
  "author_names": "Dan Brown", "avg_rating": 3.80, "review_count": 128,
  "cover_url": "https://covers.openlibrary.org/b/isbn/0385504209-M.jpg",
  "tags": ["Mystery", "Thriller"]
}
```

### 9 · POST `/api/books/{book_id}/reviews`

Creates the review **and** refreshes `books.avg_rating` / `review_count` in one
transaction. Posting twice by the same user updates the existing review instead
of failing (upsert on `UNIQUE(user_id, book_id)`).

```json
// request
{ "rating": 4, "content": "Read it in two nights." }

// 201
{ "review_id": 900, "book_id": 42, "rating": 4,
  "content": "Read it in two nights.",
  "book": { "avg_rating": 3.81, "review_count": 129 } }
```

`400 VALIDATION_ERROR` if `rating` is not an integer 1–5.
The `book` object in the response is what the UI uses to update the star
average without a second request.

### 13 · PUT `/api/books/{book_id}/reading-status`

```json
// request
{ "status": "reading" }        // want | reading | read

// 200
{ "book_id": 42, "status": "reading", "updated_at": "2026-11-14T10:22:31" }
```

Upsert — calling it again just changes the status.
`400 VALIDATION_ERROR` for any other value.

### 16 · GET `/api/me/shelf`

`?status=want|reading|read` (optional; omit for everything). Same paged shape
as #6, plus `status` and `updated_at` per item.

---

## What the frontend can do from D2

With mock JSON matching the shapes above, R5 can build all six pages before a
single endpoint exists. The mock file lives at `web/mock/` and is replaced by
`fetch()` calls once R3/R4 land the routes.
