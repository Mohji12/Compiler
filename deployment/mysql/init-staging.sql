-- Staging bootstrap notes:
-- The official MySQL image creates MYSQL_DATABASE / MYSQL_USER from env.
-- FastAPI must connect as DB_USER (never root) with charset=utf8mb4.
-- This script only sets session-safe defaults; grants are applied by the image.

SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;
