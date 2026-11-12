-- =============================================================
-- indexes.sql : the five indexes that support the demo queries
-- Run after schema.sql.  Owner: R2.
--
-- Each index below maps to a query in db/queries.sql.
-- For the E1 experiment, drop them all (indexes_drop.sql),
-- re-run the queries, then rebuild with this file.
-- =============================================================

USE book_community;

-- Q1 / Q2 : home page filter by year + sort by rating,
--           and title search
CREATE INDEX idx_books_title ON books (title);
CREATE INDEX idx_books_year_rating ON books (publish_year, avg_rating);

-- Q4 : review list on the book detail page (newest first)
CREATE INDEX idx_reviews_book ON reviews (book_id, created_at);

-- Q5 : "my shelf" filtered by status
CREATE INDEX idx_rr_user_status ON reading_records (user_id, status);

-- tag browsing (optional feature, cheap to add now)
CREATE INDEX idx_book_tags_tag ON book_tags (tag_id, book_id);
