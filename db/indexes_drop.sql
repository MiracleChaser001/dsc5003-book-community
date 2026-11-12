-- =============================================================
-- indexes_drop.sql : drop every secondary index
-- Used only by the E1 experiment (index before/after comparison).
-- Do NOT run this in the demo database.
-- =============================================================

USE book_community;

DROP INDEX idx_books_title ON books;
DROP INDEX idx_books_year_rating ON books;
DROP INDEX idx_reviews_book ON reviews;
DROP INDEX idx_rr_user_status ON reading_records;
DROP INDEX idx_book_tags_tag ON book_tags;

-- Note: UNIQUE keys (isbn, username, email, one-review-per-user)
-- stay in place -- they are correctness constraints, not
-- performance indexes, and dropping them would change semantics.
