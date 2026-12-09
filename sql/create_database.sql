-- Bootstrap MySQL for NoteVault (run as root).
-- Example:
--   mysql -u root -p < sql/create_database.sql
--
-- Match DATABASE_URL in .env, e.g.:
--   mysql+pymysql://notevault:notevault_pass@localhost:3306/notevault
-- Change the password before any non-local use.

CREATE DATABASE IF NOT EXISTS notevault
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'notevault'@'localhost'
IDENTIFIED BY 'notevault_pass';

GRANT ALL PRIVILEGES ON notevault.* TO 'notevault'@'localhost';

FLUSH PRIVILEGES;
