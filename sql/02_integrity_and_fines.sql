-- Run after library_db.sql, or once on an existing database. Back up first.
USE library_db;
GO
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
BEGIN TRAN;
IF EXISTS (SELECT book_id FROM dbo.loan WHERE return_date IS NULL GROUP BY book_id HAVING COUNT(*) > 1)
    THROW 50001, 'Resolve duplicate active loans before migration.', 1;
IF COL_LENGTH('dbo.loan','fine_amount') IS NULL
BEGIN
    ALTER TABLE dbo.loan ADD fine_amount decimal(12,2) NULL;
    EXEC(N'UPDATE dbo.loan SET fine_amount=CASE WHEN return_date>due_date THEN CONVERT(decimal(12,2),DATEDIFF(day,due_date,return_date))*5 ELSE 0 END WHERE return_date IS NOT NULL');
END;
UPDATE b SET book_status=CASE WHEN EXISTS (SELECT 1 FROM dbo.loan l WHERE l.book_id=b.book_id AND l.return_date IS NULL) THEN 'Borrowed' ELSE 'Available' END
FROM dbo.book b;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.loan') AND name='UX_loan_active_book')
    CREATE UNIQUE INDEX UX_loan_active_book ON dbo.loan(book_id) WHERE return_date IS NULL;
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_loan_fine_nonnegative')
    EXEC(N'ALTER TABLE dbo.loan WITH CHECK ADD CONSTRAINT CK_loan_fine_nonnegative CHECK (fine_amount >= 0)');
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_book_price_nonnegative')
    ALTER TABLE dbo.book WITH CHECK ADD CONSTRAINT CK_book_price_nonnegative CHECK (book_price >= 0);
EXEC(N'CREATE OR ALTER VIEW dbo.Loan_Fine AS
SELECT loan_id,
CASE WHEN return_date IS NOT NULL THEN ''Returned'' WHEN due_date<CAST(GETDATE() AS date) THEN ''Overdue'' ELSE ''Active'' END AS loan_status,
CASE WHEN COALESCE(return_date,CAST(GETDATE() AS date))>due_date THEN DATEDIFF(day,due_date,COALESCE(return_date,CAST(GETDATE() AS date))) ELSE 0 END AS late_days,
CAST(CASE WHEN return_date IS NOT NULL THEN COALESCE(fine_amount,0) WHEN due_date<CAST(GETDATE() AS date) THEN DATEDIFF(day,due_date,CAST(GETDATE() AS date))*5.0 ELSE 0 END AS decimal(12,2)) AS fine_amount
FROM dbo.loan;');
COMMIT;
GO
