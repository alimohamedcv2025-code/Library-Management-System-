import os
import secrets
import hmac
from flask import Flask, render_template, request, redirect, url_for, session, abort
from werkzeug.security import check_password_hash
from db import transaction, fetch_all, required_text, positive_id
from catalog_service import CATALOGS, list_catalog, save_catalog, delete_catalog
from db import DatabaseError
from books_service import (
    get_publishers,
    get_vendors,
    get_libraries,
    get_authors,
    list_books,
    add_book,
    update_book,
    delete_book,
)
from members_service import (
    list_members,
    add_member,
    update_member,
    delete_member,
)
from loans_service import (
    get_available_books,
    get_members_list,
    get_employee_ids,
    list_loans,
    create_loan,
    return_loan,
    update_fine,
)
from admin_service import get_system_health, get_dashboard_stats

app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("LIBRARY_SECRET_KEY") or secrets.token_hex(32),
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.getenv("LIBRARY_SECURE_COOKIE")=="1")

@app.context_processor
def security_context():
    return {"csrf_token": session.setdefault("csrf", secrets.token_hex(32)),
            "user_role": session.get("role")}

@app.before_request
def protect():
    if request.method == "POST":
        expected = session.get("csrf", "")
        supplied = request.form.get("csrf_token", "")
        if not expected or not hmac.compare_digest(expected, supplied):
            abort(400, "Invalid CSRF token")
    if request.endpoint in ("login", "static"):
        return
    if not session.get("role"):
        return redirect(url_for("login"))
    if (request.path.startswith(("/admin", "/catalog", "/loans/fine/")) and
            session.get("role") != "admin"):
        abort(403)

@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        for role in ("admin", "staff"):
            name = os.getenv(f"LIBRARY_{role.upper()}_USER")
            password_hash = os.getenv(f"LIBRARY_{role.upper()}_HASH")
            if name and password_hash and hmac.compare_digest(username, name) and check_password_hash(password_hash, password):
                session.clear()
                session["role"] = role
                return redirect(url_for("books_page"))
        message = "Invalid credentials or account not configured."
    return render_template("login.html", message=message)

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/catalog/<kind>", methods=["GET", "POST"])
def catalog_page(kind):
    if kind not in CATALOGS:
        abort(404)
    message = ""
    error = False
    try:
        if request.method == "POST":
            record_id = request.form.get("record_id")
            if request.form.get("action") == "delete":
                delete_catalog(kind, record_id)
            else:
                save_catalog(kind, request.form, record_id)
            return redirect(url_for("catalog_page", kind=kind))
        rows = list_catalog(kind)
    except (DatabaseError, ValueError) as exc:
        rows = []
        message, error = str(exc), True
    return render_template("catalog.html", kind=kind, catalogs=CATALOGS,
                           fields=CATALOGS[kind][1], rows=rows, message=message, error=error)



@app.route("/")
def home():
    return redirect(url_for("books_page"))


@app.route("/books", methods=["GET"])
def books_page():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    message = request.args.get("msg", "")
    is_error = request.args.get("err", "0") == "1"

    try:
        books = list_books(search=search, status=status)
        publishers = get_publishers()
        vendors = get_vendors()
        libraries = get_libraries()
        authors = get_authors()
    except DatabaseError as ex:
        return render_template(
            "books.html",
            books=[],
            publishers=[],
            vendors=[],
            libraries=[],
            authors=[],
            search=search,
            status=status,
            message=str(ex),
            error=True,
        )

    return render_template(
        "books.html",
        books=books,
        publishers=publishers,
        vendors=vendors,
        libraries=libraries,
        authors=authors,
        search=search,
        status=status,
        message=message,
        error=is_error,
    )


@app.route("/books/add", methods=["POST"])
def books_add():
    try:
        add_book(
            title=request.form.get("title", "").strip(),
            book_price=request.form.get("book_price", "").strip(),
            book_status=request.form.get("book_status", "Available").strip(),
            publisher_code=request.form.get("publisher_code", "").strip(),
            vendor_code=request.form.get("vendor_code", "").strip(),
            library_id=request.form.get("library_id", "").strip(),
            author_code=request.form.get("author_code", "").strip(),
        )
        return redirect(url_for("books_page", msg="Book added successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("books_page", msg=str(ex), err="1"))


@app.route("/books/update/<int:book_id>", methods=["POST"])
def books_update(book_id):
    try:
        update_book(
            book_id=book_id,
            title=request.form.get("title", "").strip(),
            book_price=request.form.get("book_price", "").strip(),
            book_status=request.form.get("book_status", "Available").strip(),
            publisher_code=request.form.get("publisher_code", "").strip(),
            vendor_code=request.form.get("vendor_code", "").strip(),
            library_id=request.form.get("library_id", "").strip(),
            author_code=request.form.get("author_code"),
        )
        return redirect(url_for("books_page", msg="Book updated successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("books_page", msg=str(ex), err="1"))


@app.route("/books/delete/<int:book_id>", methods=["POST"])
def books_delete(book_id):
    try:
        delete_book(book_id)
        return redirect(url_for("books_page", msg="Book deleted successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("books_page", msg=str(ex), err="1"))


@app.route("/members", methods=["GET"])
def members_page():
    search = request.args.get("search", "").strip()
    message = request.args.get("msg", "")
    is_error = request.args.get("err", "0") == "1"

    try:
        members = list_members(search=search)
    except DatabaseError as ex:
        return render_template(
            "members.html",
            members=[],
            search=search,
            message=str(ex),
            error=True,
        )

    return render_template(
        "members.html",
        members=members,
        search=search,
        message=message,
        error=is_error,
    )


@app.route("/members/add", methods=["POST"])
def members_add():
    try:
        add_member(
            f_name=request.form.get("f_name", "").strip(),
            l_name=request.form.get("l_name", "").strip(),
            mem_type=request.form.get("mem_type", "").strip(),
            state=request.form.get("state", "").strip(),
            city=request.form.get("city", "").strip(),
            pin_code=request.form.get("pin_code", "").strip(),
            contact_no=request.form.get("contact_no", "").strip(),
        )
        return redirect(url_for("members_page", msg="Member added successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("members_page", msg=str(ex), err="1"))


@app.route("/members/update/<int:mem_id>", methods=["POST"])
def members_update(mem_id):
    try:
        update_member(
            mem_id=mem_id,
            f_name=request.form.get("f_name", "").strip(),
            l_name=request.form.get("l_name", "").strip(),
            mem_type=request.form.get("mem_type", "").strip(),
            state=request.form.get("state", "").strip(),
            city=request.form.get("city", "").strip(),
            pin_code=request.form.get("pin_code", "").strip(),
            contact_no=request.form.get("contact_no"),
        )
        return redirect(url_for("members_page", msg="Member updated successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("members_page", msg=str(ex), err="1"))


@app.route("/members/delete/<int:mem_id>", methods=["POST"])
def members_delete(mem_id):
    try:
        delete_member(mem_id)
        return redirect(url_for("members_page", msg="Member deleted successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("members_page", msg=str(ex), err="1"))


@app.route("/loans", methods=["GET"])
def loans_page():
    status_filter = request.args.get("status", "").strip()
    message = request.args.get("msg", "")
    is_error = request.args.get("err", "0") == "1"

    try:
        loans = list_loans(status_filter=status_filter)
        available_books = get_available_books()
        members = get_members_list()
        emp_ids = get_employee_ids()
    except DatabaseError as ex:
        return render_template(
            "loans.html",
            loans=[],
            available_books=[],
            members=[],
            emp_ids=[],
            status_filter=status_filter,
            message=str(ex),
            error=True,
        )

    return render_template(
        "loans.html",
        loans=loans,
        available_books=available_books,
        members=members,
        emp_ids=emp_ids,
        status_filter=status_filter,
        message=message,
        error=is_error,
    )


@app.route("/loans/add", methods=["POST"])
def loans_add():
    try:
        create_loan(
            book_id=request.form.get("book_id", "").strip(),
            mem_id=request.form.get("mem_id", "").strip(),
            emp_id=request.form.get("emp_id", "").strip(),
            issue_date=request.form.get("issue_date", "").strip(),
            due_date=request.form.get("due_date", "").strip(),
        )
        return redirect(url_for("loans_page", msg="Book loan issued successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("loans_page", msg=str(ex), err="1"))


@app.route("/loans/return/<int:loan_id>", methods=["POST"])
def loans_return(loan_id):
    try:
        late_days, fine_amount = return_loan(
            loan_id=loan_id,
            return_date=request.form.get("return_date", "").strip(),
            fine_per_day=request.form.get("fine_per_day", "5.0").strip(),
        )
        msg = f"Book returned. Late days: {late_days}, Fine: {fine_amount}"
        return redirect(url_for("loans_page", msg=msg))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("loans_page", msg=str(ex), err="1"))


@app.route("/loans/fine/<int:loan_id>", methods=["POST"])
def loans_fine(loan_id):
    try:
        update_fine(
            loan_id=loan_id,
            fine_amount=request.form.get("fine_amount", "0").strip(),
            loan_status=request.form.get("loan_status", "Returned").strip(),
        )
        return redirect(url_for("loans_page", msg="Fine updated successfully."))
    except (DatabaseError, ValueError) as ex:
        return redirect(url_for("loans_page", msg=str(ex), err="1"))


@app.route("/admin", methods=["GET"])
def admin_page():
    health = get_system_health()
    try:
        stats = get_dashboard_stats()
        return render_template("admin.html", health=health, stats=stats)
    except DatabaseError:
        empty_stats = {
            "total_books": 0,
            "available_books": 0,
            "borrowed_books": 0,
            "total_members": 0,
            "total_loans": 0,
            "active_loans": 0,
            "total_fines": 0.0,
        }
        return render_template("admin.html", health=health, stats=empty_stats, stats_error=True), 503


if __name__ == "__main__":
    app.run(host='127.0.0.1', debug=False)