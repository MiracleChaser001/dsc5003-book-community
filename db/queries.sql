-- =============================================================
-- queries.sql : the five demo queries
-- Used in the report (sample queries) and in the video
-- (showing the SQL behind each screen).
-- Owner: R2.
--
-- These are TEMPLATES, not a runnable script: parameters are
-- written as :name and get bound by the backend. Copy them into
-- app/books.py etc. rather than piping this file into mysql.
-- =============================================================

USE book_community;

-- -------------------------------------------------------------
-- Q1  Home page: filter by year, sort by rating, page through
--     Index: idx_books_year_rating (publish_year, avg_rating)
--     Why the index covers both: equality on the first column,
--     ordering on the second -- MySQL can use it for both the
--     filter and the ORDER BY, avoiding a filesort.
-- -------------------------------------------------------------
SELECT book_id, title, publish_year, avg_rating, review_count
FROM books
WHERE publish_year = :year
ORDER BY avg_rating DESC, book_id DESC
LIMIT :page_size OFFSET :offset;


-- -------------------------------------------------------------
-- Q2  Title search
--     Index: idx_books_title, but ONLY for a prefix pattern.
--
--     'database%'   -> range scan on the index  (uses it)
--     '%database%'  -> full table scan          (cannot use it)
--
--     This difference is the honest answer to "does the index
--     help?" in the report, and the reason full-text search
--     is listed as an optional extension.
-- -------------------------------------------------------------
SELECT book_id, title, publish_year, avg_rating
FROM books
WHERE title LIKE CONCAT(:keyword, '%')
ORDER BY avg_rating DESC
LIMIT :page_size OFFSET :offset;


-- -------------------------------------------------------------
-- Q3  Book detail: read the view (book + publisher + authors)
--     Index: primary key lookup on books
-- -------------------------------------------------------------
SELECT *
FROM v_book_detail
WHERE book_id = :book_id;


-- -------------------------------------------------------------
-- Q3b Tags of one book (second query, see note in views.sql)
--     Index: PRIMARY KEY (book_id, tag_id)
-- -------------------------------------------------------------
SELECT t.tag_id, t.name
FROM book_tags bt
JOIN tags t ON t.tag_id = bt.tag_id
WHERE bt.book_id = :book_id
ORDER BY t.name;


-- -------------------------------------------------------------
-- Q4  Review list on the detail page, newest first
--     Index: idx_reviews_book (book_id, created_at)
-- -------------------------------------------------------------
SELECT r.review_id, r.rating, r.content, r.created_at,
       u.username
FROM reviews r
JOIN users u ON u.user_id = r.user_id
WHERE r.book_id = :book_id
ORDER BY r.created_at DESC
LIMIT :page_size OFFSET :offset;


-- -------------------------------------------------------------
-- Q5  My shelf, filtered by status
--     Index: idx_rr_user_status (user_id, status)
-- -------------------------------------------------------------
SELECT b.book_id, b.title, b.avg_rating, rr.status, rr.updated_at
FROM reading_records rr
JOIN books b ON b.book_id = rr.book_id
WHERE rr.user_id = :user_id
  AND rr.status = :status
ORDER BY rr.updated_at DESC
LIMIT :page_size OFFSET :offset;


-- -------------------------------------------------------------
-- Reference: the write path behind POST /books/{id}/reviews
-- Both statements run inside ONE transaction; the second can
-- never commit without the first. This is what E2 protects.
-- -------------------------------------------------------------
-- START TRANSACTION;
--
-- INSERT INTO reviews (book_id, user_id, rating, content)
-- VALUES (:book_id, :user_id, :rating, :content)
-- ON DUPLICATE KEY UPDATE
--     rating = :rating,
--     content = :content,
--     updated_at = CURRENT_TIMESTAMP;
--
-- UPDATE books b
-- SET b.avg_rating = (SELECT ROUND(AVG(r.rating), 2)
--                       FROM reviews r WHERE r.book_id = b.book_id),
--     b.review_count = (SELECT COUNT(*)
--                        FROM reviews r WHERE r.book_id = b.book_id)
-- WHERE b.book_id = :book_id;
--
-- COMMIT;
--
-- Note: the UPDATE recomputes from the reviews table rather than
-- incrementing a counter, which makes it correct under concurrent
-- writes (see E2 in the plan).
