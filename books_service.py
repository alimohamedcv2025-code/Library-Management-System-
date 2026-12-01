from db import fetch_all, transaction, required_text, positive_id, money


def get_publishers():
    _, rows = fetch_all(
        "SELECT publisher_code, publisher_name FROM dbo.publisher ORDER BY publisher_name;"
    )
    return rows


def get_vendors():
    _, rows = fetch_all(
        "SELECT vendor_code, contact_no FROM dbo.vendor ORDER BY vendor_code;"
    )
    return rows


def get_libraries():
    _, rows = fetch_all(
        "SELECT library_id, library_name FROM dbo.library ORDER BY library_name;"
    )
    return rows


def get_authors():
    _, rows = fetch_all(
        "SELECT author_code, author_name, author_subject FROM dbo.author ORDER BY author_name;"
    )
    return rows


def list_books(search="", status=""):
    sql = """
        SELECT
            b.book_id,
            b.title,
            b.book_price,
            b.book_status,
            b.publisher_code,
            p.publisher_name,
            b.vendor_code,
            b.library_id,
            l.library_name,
            COALESCE(
                STRING_AGG(a.author_name, ', ') WITHIN GROUP (ORDER BY a.author_name),
                ''
            ) AS authors,
            (SELECT STRING_AGG(CONVERT(varchar(12), x.author_code), ',') FROM dbo.book_author x WHERE x.book_id=b.book_id) AS author_ids
        FROM dbo.book AS b
        LEFT JOIN dbo.publisher AS p ON b.publisher_code = p.publisher_code
        LEFT JOIN dbo.library AS l ON b.library_id = l.library_id
        LEFT JOIN dbo.book_author AS ba ON b.book_id = ba.book_id
        LEFT JOIN dbo.author AS a ON ba.author_code = a.author_code
        WHERE (? = '' OR b.title LIKE '%' + ? + '%' OR EXISTS (SELECT 1 FROM dbo.book_author x JOIN dbo.author ax ON ax.author_code=x.author_code WHERE x.book_id=b.book_id AND ax.author_name LIKE '%' + ? + '%'))
          AND (? = '' OR b.book_status = ?)
        GROUP BY
            b.book_id,
            b.title,
            b.book_price,
            b.book_status,
            b.publisher_code,
            p.publisher_name,
            b.vendor_code,
            b.library_id,
            l.library_name
        ORDER BY b.book_id DESC;
    """
    _, rows = fetch_all(sql, (search, search, search, status, status))
    return rows



def _values(title, book_price, publisher_code, vendor_code, library_id):
    return (required_text(title, "Title", 150), money(book_price, "Price", optional=True),
            positive_id(publisher_code, "publisher"), positive_id(vendor_code, "vendor", optional=True),
            positive_id(library_id, "library"))

def _authors(cur, book_id, author_code):
    if author_code is None:
        return
    ids = {positive_id(x.strip(), "author") for x in str(author_code).split(",") if x.strip()}
    cur.execute("DELETE FROM dbo.book_author WHERE book_id=?", book_id)
    for aid in sorted(ids):
        cur.execute("INSERT INTO dbo.book_author (book_id,author_code) VALUES (?,?)", book_id, aid)

def add_book(title, book_price, book_status, publisher_code, vendor_code, library_id, author_code=None):
    values = _values(title, book_price, publisher_code, vendor_code, library_id)
    with transaction() as cur:
        cur.execute("INSERT INTO dbo.book(title,book_price,book_status,publisher_code,vendor_code,library_id) OUTPUT INSERTED.book_id VALUES (?,?,'Available',?,?,?)", values)
        bid = cur.fetchone()[0]
        _authors(cur, bid, author_code)
        return bid

def update_book(book_id, title, book_price, book_status, publisher_code, vendor_code, library_id, author_code=None):
    values = _values(title, book_price, publisher_code, vendor_code, library_id)
    with transaction() as cur:
        cur.execute("UPDATE dbo.book SET title=?,book_price=?,publisher_code=?,vendor_code=?,library_id=? WHERE book_id=?", (*values, book_id))
        if cur.rowcount != 1:
            raise ValueError("Book not found.")
        _authors(cur, book_id, author_code)
        return 1

def delete_book(book_id):
    with transaction() as cur:
        cur.execute("SELECT book_id FROM dbo.book WITH (UPDLOCK,HOLDLOCK) WHERE book_id=?", book_id)
        if not cur.fetchone():
            raise ValueError("Book not found.")
        cur.execute("SELECT TOP 1 loan_id FROM dbo.loan WHERE book_id=?", book_id)
        if cur.fetchone():
            raise ValueError("Cannot delete a book with loan history.")
        cur.execute("DELETE FROM dbo.book_author WHERE book_id=?", book_id)
        cur.execute("DELETE FROM dbo.book WHERE book_id=?", book_id)
        return cur.rowcount
