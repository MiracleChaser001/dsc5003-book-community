-- Query 1: Search books by title keyword

USE book_community;

SELECT
    book_id,
    title,
    isbn,
    publisher_name,
    authors,
    avg_rating
FROM v_book_detail
WHERE title LIKE '%Python%'
ORDER BY avg_rating DESC, title ASC;

-- Query 2: Find the top-rated books

SELECT
    book_id,
    title,
    authors,
    publisher_name,
    avg_rating,
    review_count
FROM v_book_detail
ORDER BY avg_rating DESC, review_count DESC, title ASC
LIMIT 10;


-- Query 3: Find reading records for a specific user

SELECT
    u.username,
    b.book_id,
    b.title,
    rr.status,
    rr.updated_at
FROM reading_records rr
JOIN users u
    ON rr.user_id = u.user_id
JOIN books b
    ON rr.book_id = b.book_id
WHERE u.username = 'alice'
ORDER BY rr.updated_at DESC, b.title ASC;


-- Query 4: Retrieve all reviews for a specific book

SELECT
    b.book_id,
    b.title,
    u.username,
    r.rating,
    r.content,
    r.created_at
FROM reviews r
JOIN books b
    ON r.book_id = b.book_id
JOIN users u
    ON r.user_id = u.user_id
WHERE b.book_id = 1
ORDER BY r.created_at DESC, r.review_id ASC;


-- Query 5: Find books by tag

SELECT
    b.book_id,
    b.title,
    t.name AS tag_name,
    b.publish_year,
    b.avg_rating
FROM books b
JOIN book_tags bt
    ON b.book_id = bt.book_id
JOIN tags t
    ON bt.tag_id = t.tag_id
WHERE t.name = 'Python'
ORDER BY b.avg_rating DESC, b.title ASC;


-- Verify updated book ratings

SELECT
    book_id,
    title,
    avg_rating,
    review_count
FROM books
ORDER BY book_id;