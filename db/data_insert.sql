-- Insert sample data for the Book Management System

USE book_community;

-- 1. Insert publishers
INSERT INTO publishers (publisher_id, name)
VALUES
    (1, 'O Reilly Media'),
    (2, 'Pearson Education');

-- 2. Insert authors
INSERT INTO authors (author_id, name)
VALUES
    (1, 'Mark Lutz'),
    (2, 'Eric Matthes'),
    (3, 'Robert C. Martin');

-- 3. Insert books
INSERT INTO books (
    book_id,
    title,
    isbn,
    publisher_id,
    publish_year,
    cover_url
)
VALUES
    (1, 'Learning Python', '9781449355739', 1, 2013, NULL),
    (2, 'Python Crash Course', '9781593279288', 1, 2019, NULL),
    (3, 'Clean Code', '9780132350884', 2, 2008, NULL),
    (4, 'Advanced Python Programming', '9781234567890', 1, 2022, NULL),
    (5, 'Introduction to Databases', '9781234567891', 2, 2021, NULL);

-- 4. Link books with authors
INSERT INTO book_authors (
    book_id,
    author_id,
    author_order
)
VALUES
    (1, 1, 1),
    (2, 2, 1),
    (3, 3, 1),
    (4, 1, 1),
    (4, 2, 2),
    (5, 3, 1);

-- 5. Insert users
INSERT INTO users (
    user_id,
    username,
    email,
    password_hash
)
VALUES
    (1, 'alice', 'alice@example.com', 'demo_hash_alice'),
    (2, 'bob', 'bob@example.com', 'demo_hash_bob'),
    (3, 'charlie', 'charlie@example.com', 'demo_hash_charlie');

-- 6. Insert tags
INSERT INTO tags (tag_id, name)
VALUES
    (1, 'Programming'),
    (2, 'Python'),
    (3, 'Database');

-- 7. Link books with tags
INSERT INTO book_tags (book_id, tag_id)
VALUES
    (1, 1),
    (1, 2),
    (2, 1),
    (2, 2),
    (3, 1),
    (4, 1),
    (4, 2),
    (5, 3);

-- 8. Insert reviews
INSERT INTO reviews (
    book_id,
    user_id,
    rating,
    content
)
VALUES
    (1, 1, 5, 'Excellent Python book.'),
    (1, 2, 4, 'Very useful for beginners.'),
    (2, 1, 5, 'Easy to understand.'),
    (3, 3, 4, 'Great software engineering guide.'),
    (4, 2, 5, 'Helpful advanced examples.');

-- 9. Insert reading records
INSERT INTO reading_records (
    user_id,
    book_id,
    status
)
VALUES
    (1, 1, 'read'),
    (1, 2, 'reading'),
    (2, 1, 'read'),
    (2, 4, 'want'),
    (3, 3, 'read');

-- 10. Update cached book ratings
UPDATE books b
LEFT JOIN (
    SELECT
        book_id,
        ROUND(AVG(rating), 2) AS calculated_rating,
        COUNT(*) AS total_reviews
    FROM reviews
    GROUP BY book_id
) r ON b.book_id = r.book_id
SET
    b.avg_rating = COALESCE(r.calculated_rating, 0),
    b.review_count = COALESCE(r.total_reviews, 0);