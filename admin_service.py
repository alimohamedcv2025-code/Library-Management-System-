from db import fetch_all, DatabaseError


def get_system_health():
    try:
        _, rows = fetch_all("SELECT DB_NAME(), @@VERSION;")
        db_name = rows[0][0] if rows else "Unknown"
        version = rows[0][1].splitlines()[0] if rows and rows[0][1] else "SQL Server"
        return {
            "connected": True,
            "db_name": db_name,
            "version": version,
            "default_loan_days": 14,
            "default_fine_per_day": 5.0,
        }
    except DatabaseError as ex:
        return {
            "connected": False,
            "db_name": "library_db",
            "version": "Connection unavailable",
            "default_loan_days": 14,
            "default_fine_per_day": 5.0,
        }


def get_dashboard_stats():
    stats = {
        "total_books": 0,
        "available_books": 0,
        "borrowed_books": 0,
        "total_members": 0,
        "total_loans": 0,
        "active_loans": 0,
        "total_fines": 0.0,
    }

    _, book_rows = fetch_all("SELECT COUNT(*) FROM dbo.book;")
    if book_rows:
        stats["total_books"] = book_rows[0][0]

    _, avail_rows = fetch_all("SELECT COUNT(*) FROM dbo.book WHERE book_status = 'Available';")
    if avail_rows:
        stats["available_books"] = avail_rows[0][0]

    _, borr_rows = fetch_all("SELECT COUNT(*) FROM dbo.book WHERE book_status = 'Borrowed';")
    if borr_rows:
        stats["borrowed_books"] = borr_rows[0][0]

    _, mem_rows = fetch_all("SELECT COUNT(*) FROM dbo.member;")
    if mem_rows:
        stats["total_members"] = mem_rows[0][0]

    _, loan_rows = fetch_all("SELECT COUNT(*) FROM dbo.loan;")
    if loan_rows:
        stats["total_loans"] = loan_rows[0][0]

    _, active_rows = fetch_all("SELECT COUNT(*) FROM dbo.loan WHERE return_date IS NULL;")
    if active_rows:
        stats["active_loans"] = active_rows[0][0]

    _, fine_rows = fetch_all("SELECT COALESCE(SUM(fine_amount), 0) FROM dbo.loan WHERE return_date IS NOT NULL;")
    if fine_rows:
        stats["total_fines"] = float(fine_rows[0][0])

    return stats