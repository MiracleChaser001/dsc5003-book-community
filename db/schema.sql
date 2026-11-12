-- =============================================================
-- DSC5003 Group Project - Book Community Platform
-- schema.sql : 9 tables, constraints, foreign keys
-- MySQL 8.0.16+ required (CHECK constraints are enforced from 8.0.16)
--
-- Run order:
--   1. mysql < db/schema.sql
--   2. mysql < db/indexes.sql     (R2)
--   3. mysql < db/views.sql       (R2)
--
-- Owner: R1 (database design). Nobody else edits this file.
-- =============================================================

DROP DATABASE IF EXISTS book_community;
CREATE DATABASE book_community
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_0900_ai_ci;
USE book_community;

-- -------------------------------------------------------------
-- 1. users
--    Book community members. password_hash stores werkzeug output,
--    never the plain password.
-- -------------------------------------------------------------
CREATE TABLE users (
    user_id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username      VARCHAR(50)  NOT NULL,
    email         VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    UNIQUE KEY uk_users_username (username),
    UNIQUE KEY uk_users_email (email)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 2. publishers
--    Pulled out of books so a publisher name is stored once.
-- -------------------------------------------------------------
CREATE TABLE publishers (
    publisher_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name         VARCHAR(255) NOT NULL,
    PRIMARY KEY (publisher_id),
    UNIQUE KEY uk_publishers_name (name)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 3. authors
-- -------------------------------------------------------------
CREATE TABLE authors (
    author_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name      VARCHAR(255) NOT NULL,
    PRIMARY KEY (author_id),
    UNIQUE KEY uk_authors_name (name)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 4. books
--    avg_rating / review_count are DELIBERATE redundancy:
--    the home page sorts by rating, and AVG() over reviews on
--    every request is too slow once the table grows.
--    They are maintained inside the same transaction as the
--    review write (see docs/api-contract.md, POST reviews).
-- -------------------------------------------------------------
CREATE TABLE books (
    book_id      BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    title        VARCHAR(512) NOT NULL,
    isbn         VARCHAR(20)  NULL,
    publisher_id INT UNSIGNED NULL,
    publish_year SMALLINT UNSIGNED NULL,
    cover_url    VARCHAR(512) NULL,
    avg_rating   DECIMAL(3, 2) NOT NULL DEFAULT 0.00,
    review_count INT UNSIGNED  NOT NULL DEFAULT 0,
    created_at   TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (book_id),
    UNIQUE KEY uk_books_isbn (isbn),
    CONSTRAINT fk_books_publisher
        FOREIGN KEY (publisher_id) REFERENCES publishers (publisher_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT ck_books_publish_year
        CHECK (publish_year IS NULL OR publish_year BETWEEN 1000 AND 2026),
    CONSTRAINT ck_books_avg_rating
        CHECK (avg_rating BETWEEN 0 AND 5)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 5. book_authors  (many-to-many, with ordering for co-authors)
-- -------------------------------------------------------------
CREATE TABLE book_authors (
    book_id      BIGINT UNSIGNED NOT NULL,
    author_id    INT UNSIGNED    NOT NULL,
    author_order TINYINT UNSIGNED NOT NULL DEFAULT 1,
    PRIMARY KEY (book_id, author_id),
    CONSTRAINT fk_ba_book
        FOREIGN KEY (book_id) REFERENCES books (book_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_ba_author
        FOREIGN KEY (author_id) REFERENCES authors (author_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT ck_ba_author_order CHECK (author_order >= 1)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 6. tags
-- -------------------------------------------------------------
CREATE TABLE tags (
    tag_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name   VARCHAR(50)  NOT NULL,
    PRIMARY KEY (tag_id),
    UNIQUE KEY uk_tags_name (name)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 7. book_tags  (many-to-many)
-- -------------------------------------------------------------
CREATE TABLE book_tags (
    book_id BIGINT UNSIGNED NOT NULL,
    tag_id  INT UNSIGNED    NOT NULL,
    PRIMARY KEY (book_id, tag_id),
    CONSTRAINT fk_bt_book
        FOREIGN KEY (book_id) REFERENCES books (book_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_bt_tag
        FOREIGN KEY (tag_id) REFERENCES tags (tag_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 8. reviews
--    One review per user per book (uk_reviews_user_book).
--    content is NULLable: an imported rating may have no text.
-- -------------------------------------------------------------
CREATE TABLE reviews (
    review_id  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    book_id    BIGINT UNSIGNED NOT NULL,
    user_id    BIGINT UNSIGNED NOT NULL,
    rating     TINYINT UNSIGNED NOT NULL,
    content    TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                          ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (review_id),
    UNIQUE KEY uk_reviews_user_book (user_id, book_id),
    CONSTRAINT fk_reviews_book
        FOREIGN KEY (book_id) REFERENCES books (book_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_reviews_user
        FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT ck_reviews_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE = InnoDB;

-- -------------------------------------------------------------
-- 9. reading_records
--    A user-book pair carries BOTH a review and a shelf status,
--    so the two relationships live in separate tables.
-- -------------------------------------------------------------
CREATE TABLE reading_records (
    user_id    BIGINT UNSIGNED NOT NULL,
    book_id    BIGINT UNSIGNED NOT NULL,
    status     VARCHAR(10) NOT NULL DEFAULT 'want',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                       ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, book_id),
    CONSTRAINT fk_rr_user
        FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_rr_book
        FOREIGN KEY (book_id) REFERENCES books (book_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT ck_rr_status CHECK (status IN ('want', 'reading', 'read'))
) ENGINE = InnoDB;
