-- Create the database for the Book Management System

CREATE DATABASE IF NOT EXISTS book_community
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE book_community;

-- Create the users table

CREATE TABLE users (
    user_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uk_users_username UNIQUE (username),
    CONSTRAINT uk_users_email UNIQUE (email)
) ENGINE=InnoDB;


-- Create the publishers table

CREATE TABLE publishers (
    publisher_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,

    CONSTRAINT uk_publishers_name UNIQUE (name)
) ENGINE=InnoDB;


-- Create the authors table

CREATE TABLE authors (
    author_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,

    CONSTRAINT uk_authors_name UNIQUE (name)
) ENGINE=InnoDB;


-- Create the books table

CREATE TABLE books (
    book_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    isbn VARCHAR(20) NULL,
    publisher_id INT UNSIGNED NOT NULL,
    publish_year SMALLINT UNSIGNED NULL,
    cover_url VARCHAR(500) NULL,
    avg_rating DECIMAL(3,2) NOT NULL DEFAULT 0.00,
    review_count INT UNSIGNED NOT NULL DEFAULT 0,

    CONSTRAINT uk_books_isbn UNIQUE (isbn),

    CONSTRAINT fk_books_publishers
        FOREIGN KEY (publisher_id)
        REFERENCES publishers(publisher_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT ck_books_publish_year
        CHECK (publish_year BETWEEN 1450 AND 2100),

    CONSTRAINT ck_books_avg_rating
        CHECK (avg_rating BETWEEN 0 AND 5),

    CONSTRAINT ck_books_review_count
        CHECK (review_count >= 0)
) ENGINE=InnoDB;


-- Create the book_authors table

CREATE TABLE book_authors (
    book_id INT UNSIGNED NOT NULL,
    author_id INT UNSIGNED NOT NULL,
    author_order INT UNSIGNED NOT NULL,

    CONSTRAINT pk_book_authors
        PRIMARY KEY (book_id, author_id),

    CONSTRAINT fk_book_authors_books
        FOREIGN KEY (book_id)
        REFERENCES books(book_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_book_authors_authors
        FOREIGN KEY (author_id)
        REFERENCES authors(author_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT ck_ba_author_order
        CHECK (author_order >= 1)
) ENGINE=InnoDB;

-- Create the tags table

CREATE TABLE tags (
    tag_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,

    CONSTRAINT uk_tags_name UNIQUE (name)
) ENGINE=InnoDB;


-- Create the book_tags table

CREATE TABLE book_tags (
    book_id INT UNSIGNED NOT NULL,
    tag_id INT UNSIGNED NOT NULL,

    CONSTRAINT pk_book_tags
        PRIMARY KEY (book_id, tag_id),

    CONSTRAINT fk_book_tags_books
        FOREIGN KEY (book_id)
        REFERENCES books(book_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_book_tags_tags
        FOREIGN KEY (tag_id)
        REFERENCES tags(tag_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB;


-- Create the reviews table

CREATE TABLE reviews (
    review_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    book_id INT UNSIGNED NOT NULL,
    user_id INT UNSIGNED NOT NULL,
    rating TINYINT UNSIGNED NOT NULL,
    content TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uk_reviews_user_book
        UNIQUE (user_id, book_id),

    CONSTRAINT fk_reviews_books
        FOREIGN KEY (book_id)
        REFERENCES books(book_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT fk_reviews_users
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT ck_reviews_rating
        CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;

-- Create the reading_records table

CREATE TABLE reading_records (
    user_id INT UNSIGNED NOT NULL,
    book_id INT UNSIGNED NOT NULL,
    status VARCHAR(10) NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_reading_records
        PRIMARY KEY (user_id, book_id),

    CONSTRAINT fk_reading_records_users
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_reading_records_books
        FOREIGN KEY (book_id)
        REFERENCES books(book_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT ck_rr_status
        CHECK (status IN ('want', 'reading', 'read'))
) ENGINE=InnoDB;
