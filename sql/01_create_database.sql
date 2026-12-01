-- Run in SSMS before library_db.sql for a fresh installation.
USE master;
GO
IF DB_ID(N'library_db') IS NULL CREATE DATABASE library_db;
GO
