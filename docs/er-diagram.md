# Entity-Relationship Diagram

## Book Community Management System

The following Entity-Relationship Diagram (ERD) illustrates the
database structure of the Book Community Management System.

The database consists of nine tables, including entity tables,
junction tables, reviews, and reading records.

```mermaid
erDiagram

    users {
        INT user_id PK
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
        INT book_id PK
        VARCHAR title
        VARCHAR isbn UK
        INT publisher_id FK
        SMALLINT publish_year
        VARCHAR cover_url
        DECIMAL avg_rating
        INT review_count
    }

    book_authors {
        INT book_id PK,FK
        INT author_id PK,FK
        INT author_order
    }

    tags {
        INT tag_id PK
        VARCHAR name UK
    }

    book_tags {
        INT book_id PK,FK
        INT tag_id PK,FK
    }

    reviews {
        INT review_id PK
        INT book_id FK
        INT user_id FK
        TINYINT rating
        TEXT content
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    reading_records {
        INT user_id PK,FK
        INT book_id PK,FK
        VARCHAR status
        TIMESTAMP updated_at
    }

    publishers ||--o{ books : publishes

    books ||--o{ book_authors : has
    authors ||--o{ book_authors : writes

    books ||--o{ book_tags : has
    tags ||--o{ book_tags : categorizes

    users ||--o{ reviews : writes
    books ||--o{ reviews : receives

    users ||--o{ reading_records : maintains
    books ||--o{ reading_records : appears_in
```

## Relationship Description

1. **Publishers and Books:** One publisher can publish multiple
   books, while each book belongs to one publisher.

2. **Books and Authors:** Books and authors have a many-to-many
   relationship, implemented through the book_authors table.

3. **Books and Tags:** Books and tags have a many-to-many
   relationship, implemented through the book_tags table.

4. **Users and Reviews:** One user can write multiple reviews,
   while each review belongs to one user.

5. **Books and Reviews:** One book can receive multiple reviews,
   while each review refers to one book.

6. **Users and Reading Records:** One user can maintain multiple
   reading records.

7. **Books and Reading Records:** One book can appear in multiple
   users' reading records.

## Database Constraints

- Primary keys uniquely identify records.
- Foreign keys maintain referential integrity.
- Unique constraints prevent duplicate usernames, emails,
  ISBN values, publisher names, author names, and tag names.
- Review ratings must be between 1 and 5.
- Reading status must be one of: want, reading, or read.
- Publication years must be between 1450 and 2100.
- Composite primary keys prevent duplicate relationships.
```
