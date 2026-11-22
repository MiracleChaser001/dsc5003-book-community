-- ============================================================
-- Book Management System
-- File: db/indexes_drop.sql
-- Purpose: Drop the five secondary indexes created by indexes.sql.
--          Used only for the controlled E1 index experiment
--          (compare execution plans with and without indexes).
--          Never run this on the everyday development database;
--          restore with db/indexes.sql afterwards.
-- Database: MySQL 8.0
-- ============================================================

USE book_community;

DROP INDEX idx_books_title ON books;
DROP INDEX idx_books_year_rating ON books;
DROP INDEX idx_reviews_book ON reviews;
DROP INDEX idx_rr_user_status ON reading_records;
DROP INDEX idx_book_tags_tag ON book_tags;

-- ============================================================
-- Verify that only the primary / unique / foreign key indexes remain
-- ============================================================

SHOW INDEX FROM books;
SHOW INDEX FROM reviews;
SHOW INDEX FROM reading_records;
SHOW INDEX FROM book_tags;
