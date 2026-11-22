-- ============================================================
-- Book Management System
-- File: scripts/verify_db.sql
-- Purpose: Post-build checklist. Run after schema.sql,
--          indexes.sql, views.sql and data_insert.sql to prove
--          that the database was built as designed.
-- Database: MySQL 8.0
-- ============================================================

USE book_community;

-- ------------------------------------------------------------
-- 1. All nine tables exist, with InnoDB engine and utf8mb4
-- ------------------------------------------------------------
SELECT
    table_name,
    engine,
    table_collation
FROM information_schema.tables
WHERE table_schema = 'book_community'
ORDER BY table_name;

-- ------------------------------------------------------------
-- 2. Row count of every table (should match data_insert.sql)
--    publishers(2) authors(3) books(5) book_authors(6)
--    users(3) tags(3) book_tags(8) reviews(5) reading_records(5)
-- ------------------------------------------------------------
SELECT 'users' AS table_name, COUNT(*) AS rows_in_table FROM users
UNION ALL SELECT 'publishers', COUNT(*) FROM publishers
UNION ALL SELECT 'authors', COUNT(*) FROM authors
UNION ALL SELECT 'books', COUNT(*) FROM books
UNION ALL SELECT 'book_authors', COUNT(*) FROM book_authors
UNION ALL SELECT 'tags', COUNT(*) FROM tags
UNION ALL SELECT 'book_tags', COUNT(*) FROM book_tags
UNION ALL SELECT 'reviews', COUNT(*) FROM reviews
UNION ALL SELECT 'reading_records', COUNT(*) FROM reading_records;

-- ------------------------------------------------------------
-- 3. Primary keys, foreign keys and CHECK constraints
-- ------------------------------------------------------------
SELECT
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type
FROM information_schema.table_constraints tc
WHERE tc.table_schema = 'book_community'
ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name;

-- ------------------------------------------------------------
-- 4. The five secondary indexes from indexes.sql
-- ------------------------------------------------------------
SELECT
    table_name,
    index_name,
    GROUP_CONCAT(column_name ORDER BY seq_in_index) AS index_columns
FROM information_schema.statistics
WHERE table_schema = 'book_community'
  AND index_name LIKE 'idx_%'
GROUP BY table_name, index_name
ORDER BY table_name, index_name;

-- ------------------------------------------------------------
-- 5. The view resolves and joins correctly
-- ------------------------------------------------------------
SELECT * FROM v_book_detail ORDER BY book_id;

-- ------------------------------------------------------------
-- 6. Cached rating columns were refreshed by data_insert.sql
-- ------------------------------------------------------------
SELECT book_id, title, avg_rating, review_count
FROM books
ORDER BY book_id;
