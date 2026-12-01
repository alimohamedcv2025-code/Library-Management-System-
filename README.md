# Library Management System

Flask + pyodbc + Microsoft SQL Server (2019 or newer). The original 12-table schema and seed records remain intact.

## Setup (Windows / SSMS)

1. Install Python 3.10+, SQL Server and ODBC Driver 18 or 17.
2. For a **fresh** database, execute these files in SSMS in order:
   - `sql/01_create_database.sql`
   - `library_db.sql` (original schema and seed data; run once only)
   - `sql/02_integrity_and_fines.sql`
3. For an existing database, back it up and run only `sql/02_integrity_and_fines.sql`. It preserves loans and rejects duplicate open loans rather than deleting history. Historical returned fines are initialized at 5 per late day; verify this assumption.
4. In PowerShell, from the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:LIBRARY_DB_SERVER = "localhost" # or localhost\SQLEXPRESS
$env:LIBRARY_ADMIN_USER = "admin"
$env:LIBRARY_ADMIN_HASH = (.\.venv\Scripts\python.exe -c "from werkzeug.security import generate_password_hash; from getpass import getpass; print(generate_password_hash(getpass('Admin password: ')))")
$env:LIBRARY_SECRET_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and log in using the username and password you configured. Set optional LIBRARY_STAFF_USER and LIBRARY_STAFF_HASH the same way for a staff account. These environment accounts are separate from the existing database admin/employee records. Never commit passwords or secrets. The default Windows trusted connection can be overridden with LIBRARY_DB_CONNECTION (full ODBC connection string), LIBRARY_DB_NAME, and LIBRARY_DB_TRUST_CERT. Use validated TLS certificates and LIBRARY_SECURE_COOKIE=1 when deploying over HTTPS. Flask development server is for local use only.

## Features
- Books: searchable catalog, price, publisher/vendor/library, author relationships; status is managed by lending.
- Members: search, edit contacts, protect loan history.
- Loans: required employee, date validation, transactional issue/return, unique active loan per book, persisted returned fine, estimated overdue fine. Default period 14 days; default fine rate 5/day. Payment tracking is not implemented.
- Admin: health, counts, returned fines, CRUD for authors, publishers, vendors, libraries, employees and admin records. Staff cannot edit fines or access catalog administration.
- CSRF protection, password hashes, parameterized queries, safe DB error messages.

## Relationships
```mermaid
erDiagram
    ADMIN ||--o{ EMPLOYEE : supervises
    ADMIN ||--o{ LIBRARY : manages
    EMPLOYEE ||--o{ EMPLOYEE_MOBILE : has
    PUBLISHER ||--o{ BOOK : publishes
    VENDOR o|--o{ BOOK : supplies
    LIBRARY ||--o{ BOOK : contains
    BOOK ||--o{ BOOK_AUTHOR : has
    AUTHOR ||--o{ BOOK_AUTHOR : writes
    MEMBER ||--o{ MEMBER_CONTACT : has
    MEMBER ||--o{ LOAN : borrows
    BOOK ||--o{ LOAN : loan_history
    EMPLOYEE ||--o{ LOAN : issues
```

## Tests
Run `python -m unittest discover -s tests -v` for unit and template tests (no SQL Server necessary). For integration verification, use a disposable restored database: issue an available book, reject a second issue, return it late, adjust the fine as admin, reject duplicate return, confirm dashboard counts, verify a failed insert or delete preserves linked rows, and check staff authorization. Do not run destructive tests on production data.

## Structure
`app.py`: Flask routes and authentication; `db.py`: configuration, transactions, validation; `*_service.py`: database operations; `templates/`: UI; `sql/`: installation and migration; `tests/`: regression checks.
