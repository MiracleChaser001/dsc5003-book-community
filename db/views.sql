-- =============================================================
-- views.sql : v_book_detail
-- The detail page reads this view instead of a hand-written JOIN.
-- Owner: R2.
-- =============================================================

USE book_community;

CREATE OR REPLACE VIEW v_book_detail AS
SELECT
    b.book_id,
    b.title,
    b.isbn,
    b.publish_year,
    b.cover_url,
    b.avg_rating,
    b.review_count,
    p.publisher_id,
    p.name AS publisher_name,
    (SELECT GROUP_CONCAT(a.name ORDER BY ba.author_order SEPARATOR ', ')
       FROM book_authors ba
       JOIN authors a ON a.author_id = ba.author_id
      WHERE ba.book_id = b.book_id) AS author_names
FROM books b
LEFT JOIN publishers p ON p.publisher_id = b.publisher_id;

-- Tags are NOT in the view: a book may have several tags, which
-- would multiply the rows. The detail endpoint fetches tags with
-- a second query (see Q3b in queries.sql).
