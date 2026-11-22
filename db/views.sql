-- Create a view for detailed book information

USE book_community;

CREATE OR REPLACE VIEW v_book_detail AS
SELECT
    b.book_id,
    b.title,
    b.isbn,
    p.name AS publisher_name,
    b.publish_year,
    b.cover_url,
    b.avg_rating,
    b.review_count,
    GROUP_CONCAT(
        a.name
        ORDER BY ba.author_order
        SEPARATOR ', '
    ) AS authors
FROM books b
JOIN publishers p
    ON b.publisher_id = p.publisher_id
LEFT JOIN book_authors ba
    ON b.book_id = ba.book_id
LEFT JOIN authors a
    ON ba.author_id = a.author_id
GROUP BY
    b.book_id,
    b.title,
    b.isbn,
    p.name,
    b.publish_year,
    b.cover_url,
    b.avg_rating,
    b.review_count;