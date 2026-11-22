
-- ============================================================
-- Book Management System
-- File: db/indexes.sql
-- Purpose: Create indexes to improve query performance
-- Database: MySQL 8.0
-- ============================================================

USE book_community;

-- Index 1: Improve book title searches
CREATE INDEX idx_books_title
ON books (title);

-- Index 2: Improve filtering by publication year and rating
CREATE INDEX idx_books_year_rating
ON books (publish_year, avg_rating);

-- Index 3: Improve retrieval of reviews for a specific book
CREATE INDEX idx_reviews_book
ON reviews (book_id, created_at);

-- Index 4: Improve filtering reading records by user and status
CREATE INDEX idx_rr_user_status
ON reading_records (user_id, status);

-- Index 5: Improve book searches through tags
CREATE INDEX idx_book_tags_tag
ON book_tags (tag_id, book_id);

-- ============================================================
-- Verify the created indexes
-- ============================================================

SHOW INDEX FROM books;
SHOW INDEX FROM reviews;
SHOW INDEX FROM reading_records;
SHOW INDEX FROM book_tags;