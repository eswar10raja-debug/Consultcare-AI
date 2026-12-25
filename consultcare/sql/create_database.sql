-- Run this in MySQL Workbench (File > New Query Tab > paste > click the lightning bolt).
-- It creates an empty database and a dedicated user for ConsultCare.
-- Replace <YOUR_MYSQL_PASSWORD> below and use the same password in .env (DB_PASSWORD).

CREATE DATABASE IF NOT EXISTS consultcare
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'consultcare_user'@'localhost' IDENTIFIED BY '<YOUR_MYSQL_PASSWORD>';
GRANT ALL PRIVILEGES ON consultcare.* TO 'consultcare_user'@'localhost';
FLUSH PRIVILEGES;
