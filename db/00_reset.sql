-- ============================================================
-- Book Community Management System
-- File: db/00_reset.sql
-- Purpose: Drop the whole database so the build can be replayed
--          from scratch (schema -> indexes -> views -> data).
-- WARNING: Destructive. Local development / demo database only.
--          Do NOT run against a database that holds real data.
-- ============================================================

DROP DATABASE IF EXISTS book_community;
