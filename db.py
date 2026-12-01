import os
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
import pyodbc

class DatabaseError(Exception):
    pass

def get_connection():
    configured = os.getenv("LIBRARY_DB_CONNECTION")
    candidates = [configured] if configured else [
        f"Driver={{{driver}}};Server={os.getenv('LIBRARY_DB_SERVER', '(local)')};"
        f"Database={os.getenv('LIBRARY_DB_NAME', 'library_db')};Trusted_Connection=yes;"
        f"TrustServerCertificate={os.getenv('LIBRARY_DB_TRUST_CERT', 'yes')};"
        for driver in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server")
    ]
    last = None
    for connection in candidates:
        try:
            return pyodbc.connect(connection, timeout=5, autocommit=False)
        except pyodbc.Error as exc:
            last = exc
    raise DatabaseError("Database connection failed. Check SQL Server and connection settings.") from last

@contextmanager
def transaction():
    conn = get_connection()
    try:
        yield conn.cursor()
        conn.commit()
    except pyodbc.Error as exc:
        conn.rollback()
        raise DatabaseError("Database operation failed. Check references and constraints.") from exc
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def fetch_all(sql, params=()):
    with transaction() as cur:
        cur.execute(sql, params)
        columns = [col[0] for col in cur.description] if cur.description else []
        return columns, cur.fetchall()

def execute_query(sql, params=()):
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.rowcount

def required_text(value, label, maximum, optional=False):
    value = (value or "").strip()
    if not value and not optional:
        raise ValueError(f"{label} is required.")
    if len(value) > maximum:
        raise ValueError(f"{label} must be at most {maximum} characters.")
    return value or None

def positive_id(value, label, optional=False):
    if optional and value in (None, ""):
        return None
    try:
        number = int(value)
    except (ValueError, TypeError):
        raise ValueError(f"Select a valid {label}.") from None
    if not 0 < number <= 2147483647:
        raise ValueError(f"Select a valid {label}.")
    return number

def money(value, label, maximum=Decimal("999999.99"), optional=False):
    if optional and value in (None, ""):
        return None
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number > maximum:
            raise ValueError
        rounded = number.quantize(Decimal("0.01"))
        if rounded != number:
            raise ValueError
        return rounded
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a nonnegative amount with up to two decimals.") from None
