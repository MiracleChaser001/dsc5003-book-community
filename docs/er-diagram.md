# ER Diagram

Mermaid source — GitHub renders it directly. For the report, paste into
<https://mermaid.live> and export as PDF/SVG, or draw the same structure in
draw.io / dbdiagram.io.

```mermaid
erDiagram
    publishers ||--o{ books : "publishes"
    books ||--o{ book_authors : "has"
    authors ||--o{ book_authors : "writes"
    books ||--o{ book_tags : "tagged"
    tags ||--o{ book_tags : "labels"
    books ||--o{ reviews : "receives"
    users ||--o{ reviews : "writes"
    books ||--o{ reading_records : "tracked_in"
    users ||--o{ reading_records : "marks"

    users {
        BIGINT user_id PK
        VARCHAR username UK
        VARCHAR email UK
        VARCHAR password_hash
        TIMESTAMP created_at
    }

    publishers {
        INT publisher_id PK
        VARCHAR name UK
    }

    authors {
        INT author_id PK
        VARCHAR name UK
    }

    books {
        BIGINT book_id PK
        VARCHAR title
        VARCHAR isbn UK
        INT publisher_id FK
        SMALLINT publish_year
        VARCHAR cover_url
        DECIMAL avg_rating
        INT review_count
    }

    book_authors {
        BIGINT book_id PK "FK"
        INT author_id PK "FK"
        TINYINT author_order
    }

    tags {
        INT tag_id PK
        VARCHAR name UK
    }

    book_tags {
        BIGINT book_id PK "FK"
        INT tag_id PK "FK"
    }

    reviews {
        BIGINT review_id PK
        BIGINT book_id FK
        BIGINT user_id FK
        TINYINT rating
        TEXT content
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    reading_records {
        BIGINT user_id PK "FK"
        BIGINT book_id PK "FK"
        VARCHAR status
        TIMESTAMP updated_at
    }
```

## Reading the diagram

Three shapes are worth pointing out in the report:

1. **Two relationship tables with no attributes of their own** —
   `book_authors` and `book_tags` exist only to resolve many-to-many
   relationships (1NF).
2. **One pair, two relationships** — a user and a book are connected by
   *both* `reviews` (rating + text) and `reading_records` (shelf status).
   They are independent: you can mark a book "read" without rating it, and
   rate a book without putting it on a shelf. Merging them into one table
   would force a status on every rating and a rating on every status.
3. **`publishers` is a separate table** — otherwise the publisher name
   would repeat in every book row (transitive dependency, violates 3NF).

## Cardinality summary

| Relationship | Cardinality | Implemented by |
|---|---|---|
| publisher → books | 1 : N | `books.publisher_id` |
| book ↔ author | M : N | `book_authors` |
| book ↔ tag | M : N | `book_tags` |
| user ↔ book (review) | M : N, at most one per pair | `reviews` + `UNIQUE(user_id, book_id)` |
| user ↔ book (shelf) | M : N, at most one per pair | `reading_records`, PK `(user_id, book_id)` |
