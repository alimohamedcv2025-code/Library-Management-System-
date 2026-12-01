from datetime import date, timedelta
from decimal import Decimal
from db import fetch_all, transaction, positive_id, money


def get_available_books():
    sql = """
        SELECT book_id, title
        FROM dbo.book
        WHERE book_status = 'Available' AND NOT EXISTS (SELECT 1 FROM dbo.loan l WHERE l.book_id=book.book_id AND l.return_date IS NULL)
        ORDER BY title;
    """
    _, rows = fetch_all(sql)
    return rows


def get_members_list():
    sql = """
        SELECT mem_id, CONCAT(f_name, ' ', l_name) AS full_name
        FROM dbo.member
        ORDER BY f_name, l_name;
    """
    _, rows = fetch_all(sql)
    return rows


def get_employee_ids():
    sql = """
        SELECT emp_id
        FROM dbo.employee
        ORDER BY emp_id;
    """
    _, rows = fetch_all(sql)
    return [r[0] for r in rows]


def list_loans(status_filter=""):
    sql = """
        SELECT
            l.loan_id,
            l.book_id,
            b.title AS book_title,
            l.mem_id,
            CONCAT(m.f_name, ' ', m.l_name) AS member_name,
            l.emp_id,
            l.issue_date,
            l.due_date,
            l.return_date,
            COALESCE(
                lf.loan_status,
                CASE
                    WHEN l.return_date IS NOT NULL THEN 'Returned'
                    WHEN CAST(GETDATE() AS DATE) > l.due_date THEN 'Overdue'
                    ELSE 'Active'
                END
            ) AS loan_status,
            COALESCE(
                lf.late_days,
                CASE
                    WHEN l.return_date IS NOT NULL AND l.return_date > l.due_date
                        THEN DATEDIFF(DAY, l.due_date, l.return_date)
                    WHEN l.return_date IS NULL AND CAST(GETDATE() AS DATE) > l.due_date
                        THEN DATEDIFF(DAY, l.due_date, CAST(GETDATE() AS DATE))
                    ELSE 0
                END
            ) AS late_days,
            COALESCE(lf.fine_amount, 0.00) AS fine_amount
        FROM dbo.loan AS l
        INNER JOIN dbo.book AS b ON l.book_id = b.book_id
        INNER JOIN dbo.member AS m ON l.mem_id = m.mem_id
        LEFT JOIN dbo.Loan_Fine AS lf ON l.loan_id = lf.loan_id
        WHERE (
            ? = ''
            OR COALESCE(
                lf.loan_status,
                CASE
                    WHEN l.return_date IS NOT NULL THEN 'Returned'
                    WHEN CAST(GETDATE() AS DATE) > l.due_date THEN 'Overdue'
                    ELSE 'Active'
                END
            ) = ?
        )
        ORDER BY l.loan_id DESC;
    """
    _, rows = fetch_all(sql, (status_filter, status_filter))
    return rows



def parse_date(value, default):
    return date.fromisoformat(value) if value else default

def calculate_fine(due, returned, rate):
    days=max(0,(returned-due).days)
    return days, money(days*rate,"Fine",Decimal("9999999999.99"))

def create_loan(book_id,mem_id,emp_id=None,issue_date=None,due_date=None):
    bid,mid,eid=positive_id(book_id,"book"),positive_id(mem_id,"member"),positive_id(emp_id,"employee")
    issue=parse_date(issue_date,date.today())
    due=parse_date(due_date,issue+timedelta(days=14))
    if issue>date.today() or due<issue:
        raise ValueError("Issue date must not be in the future and due date must follow issue date.")
    with transaction() as cur:
        cur.execute("SELECT book_status FROM dbo.book WITH (UPDLOCK,HOLDLOCK) WHERE book_id=?",bid)
        row=cur.fetchone()
        if not row or row[0]!="Available":
            raise ValueError("Book is not available.")
        cur.execute("SELECT TOP 1 loan_id FROM dbo.loan WHERE book_id=? AND return_date IS NULL",bid)
        if cur.fetchone():
            raise ValueError("Book already has an active loan.")
        cur.execute("INSERT INTO dbo.loan(mem_id,book_id,emp_id,issue_date,due_date) OUTPUT INSERTED.loan_id VALUES (?,?,?,?,?)",mid,bid,eid,issue,due)
        lid=cur.fetchone()[0]
        cur.execute("UPDATE dbo.book SET book_status='Borrowed' WHERE book_id=?",bid)
        return lid

def return_loan(loan_id,return_date=None,fine_per_day=5.0):
    returned=parse_date(return_date,date.today())
    rate=money(fine_per_day or "5","Fine rate")
    with transaction() as cur:
        cur.execute("SELECT book_id FROM dbo.loan WHERE loan_id=?",loan_id)
        row=cur.fetchone()
        if not row:
            raise ValueError("Loan not found.")
        bid=row[0]
        cur.execute("SELECT book_id FROM dbo.book WITH (UPDLOCK,HOLDLOCK) WHERE book_id=?",bid)
        cur.fetchone()
        cur.execute("SELECT issue_date,due_date,return_date FROM dbo.loan WITH (UPDLOCK,HOLDLOCK) WHERE loan_id=?",loan_id)
        issue,due,previous=cur.fetchone()
        if previous is not None:
            raise ValueError("Loan already returned.")
        if not issue<=returned<=date.today():
            raise ValueError("Return date must be between issue date and today.")
        days,amount=calculate_fine(due,returned,rate)
        cur.execute("UPDATE dbo.loan SET return_date=?,fine_amount=? WHERE loan_id=?",returned,amount,loan_id)
        cur.execute("UPDATE dbo.book SET book_status='Available' WHERE book_id=?",bid)
        return days,amount

def update_fine(loan_id,fine_amount,loan_status=None):
    amount=money(fine_amount,"Fine",Decimal("9999999999.99"))
    with transaction() as cur:
        cur.execute("UPDATE dbo.loan SET fine_amount=? WHERE loan_id=? AND return_date IS NOT NULL",amount,loan_id)
        if cur.rowcount!=1:
            raise ValueError("Only returned loans can have their fine adjusted.")
        return True
