import os
from datetime import datetime, timedelta

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, send_file
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from flask_wtf.csrf import CSRFProtect

from io import BytesIO
from openpyxl import Workbook

from models import db, User, Book, BorrowRecord


# CREATE FLASK APPLICATION
app = Flask(__name__)
csrf = CSRFProtect(app)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY")

database_url = os.environ.get("DATABASE_URL")

if database_url:
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    )

app.config["SQLALCHEMY_DATABASE_URI"] = (
    database_url or "sqlite:///library.db"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = True

csrf = CSRFProtect(app)

db.init_app(app)

# HOME PAGE
# HOME PAGE
@app.route("/")
def home():

    latest_books = Book.query.order_by(
        Book.id.desc()
    ).limit(4).all()

    return render_template(
        "index.html",
        latest_books=latest_books
    )

# CREATE DATABASE TABLES AND UPDATE COLUMNS
with app.app_context():
    os.makedirs(app.instance_path, exist_ok=True)
    db.create_all()

    # Add category column if it does not already exist
    columns = [
        column["name"]
        for column in db.inspect(db.engine).get_columns("book")
    ]

    if "category" not in columns:
        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE book ADD COLUMN category VARCHAR(50) "
                "NOT NULL DEFAULT 'General Knowledge'"
            )


# STUDENT REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must have at least 8 characters.")
            return redirect(url_for("register"))

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Email already registered.")
            return redirect(url_for("register"))

        new_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role="student"
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please login.")
        return redirect(url_for("login"))

    return render_template("register.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if (
            user
            and user.is_active
            and check_password_hash(user.password, password)
        ):

            session.clear()
            session["user_id"] = user.id
            session["role"] = user.role

            if user.role == "admin":
                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("student_dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")
 
   # ADMIN LOGIN PAGE
@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if (
            user
            and user.role == "admin"
            and user.is_active
            and check_password_hash(user.password, password)
        ):

            session.clear()
            session["user_id"] = user.id
            session["role"] = user.role

            return redirect(url_for("admin_dashboard"))

        flash("Invalid admin email or password.")

    return render_template("admin_login.html")


# ADMIN DASHBOARD
@app.route("/admin")
def admin_dashboard():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    total_books = Book.query.count()

    # LIBRARY ACTIVITY STATISTICS
    total_borrowed = BorrowRecord.query.count()

    currently_borrowed = BorrowRecord.query.filter_by(
        return_date=None
    ).count()

    total_returned = BorrowRecord.query.filter(
        BorrowRecord.return_date.isnot(None)
    ).count()

    total_overdue = BorrowRecord.query.filter(
        BorrowRecord.return_date.is_(None),
        BorrowRecord.due_date < datetime.utcnow()
    ).count()

    total_students = User.query.filter_by(
        role="student",
        is_active=True
    ).count()

    # RECENTLY REGISTERED STUDENTS
    recent_students = User.query.filter_by(
        role="student"
    ).order_by(
        User.id.desc()
    ).limit(5).all()

    recent_records = BorrowRecord.query.order_by(
        BorrowRecord.borrow_date.desc()
    ).limit(5).all()

    # RECENT LIBRARY ACTIVITY
    recent_activity = BorrowRecord.query.order_by(
        db.func.coalesce(
            BorrowRecord.return_date,
            BorrowRecord.borrow_date
        ).desc()
    ).limit(10).all()

    # OVERDUE BOOK RECORDS
    today = datetime.utcnow()

    overdue_records = BorrowRecord.query.filter(
        BorrowRecord.return_date.is_(None),
        BorrowRecord.due_date < today
    ).order_by(
        BorrowRecord.due_date.asc()
    ).all()

    # PENDING FINE ALERTS
    pending_fines = BorrowRecord.query.filter(
        BorrowRecord.return_date.isnot(None),
        BorrowRecord.fine > 0
    ).order_by(
        BorrowRecord.return_date.desc()
    ).all()

    total_pending_fine = sum(
        record.fine or 0 for record in pending_fines
    )

    return render_template(
        "admin_dashboard.html",
        total_books=total_books,
        total_students=total_students,
        recent_records=recent_records,
        overdue_records=overdue_records,
        today=today,
        recent_students=recent_students,
        pending_fines=pending_fines,
        total_pending_fine=total_pending_fine,
        total_borrowed=total_borrowed,
        currently_borrowed=currently_borrowed,
        total_returned=total_returned,
        total_overdue=total_overdue,
        recent_activity=recent_activity
    )

    # ADD NEW BOOK (ADMIN ONLY)
@app.route("/add-book", methods=["GET", "POST"])
def add_book():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        publisher = request.form.get("publisher", "").strip()
        isbn = request.form.get("isbn", "").strip()
        category = request.form.get("category", "").strip()

        allowed_categories = [
            "Technology",
            "Science",
            "Education",
            "General Knowledge"
        ]

        if not title or not author or not publisher or not isbn or not category:
            flash("Please fill in all fields.")
            return redirect(url_for("add_book"))

        if category not in allowed_categories:
            flash("Please select a valid category.")
            return redirect(url_for("add_book"))

        existing_book = Book.query.filter_by(isbn=isbn).first()

        if existing_book:
            flash("This ISBN already exists.")
            return redirect(url_for("add_book"))

        new_book = Book(
            title=title,
            author=author,
            publisher=publisher,
            isbn=isbn,
            category=category,
            status="Available"
        )

        db.session.add(new_book)
        db.session.commit()

        flash("Book added successfully!")
        return redirect(url_for("add_book"))

    return render_template("add_book.html")

    # VIEW ALL BOOKS (ADMIN ONLY)
@app.route("/books")
def view_books():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    books = Book.query.order_by(Book.id.desc()).all()

    return render_template("view_books.html", books=books)

 # STUDENT BROWSE AND SEARCH BOOKS
@app.route("/student-books")
def student_books():

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    search = request.args.get("q", "").strip()

    if search:
        books = Book.query.filter(
            db.or_(
                Book.title.ilike(f"%{search}%"),
                Book.author.ilike(f"%{search}%"),
                Book.isbn.ilike(f"%{search}%")
            )
        ).order_by(Book.id.desc()).all()
    else:
        books = Book.query.order_by(Book.id.desc()).all()

    return render_template(
        "student_books.html",
        books=books,
        search=search
    )

    # BROWSE BOOKS BY CATEGORY
@app.route("/category/<category_name>")
def category_books(category_name):

    allowed_categories = [
        "Technology",
        "Science",
        "Education",
        "General Knowledge"
    ]

    if category_name not in allowed_categories:
        flash("Invalid book category.")
        return redirect(url_for("home"))

    books = Book.query.filter_by(
        category=category_name
    ).order_by(Book.id.desc()).all()

    return render_template(
        "category_books.html",
        books=books,
        category=category_name
    )

    # BORROW BOOK (STUDENT ONLY)
@app.route("/borrow-book/<int:book_id>", methods=["POST"])
def borrow_book(book_id):

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    student = db.session.get(User, session.get("user_id"))

    if not student or not student.is_active:
        session.clear()
        flash("Student account not found or inactive. Please login again.")
        return redirect(url_for("login"))

    user_id = student.id
    book = db.session.get(Book, book_id)

    if not book:
        flash("Book not found.")
        return redirect(url_for("student_books"))

    if book.status != "Available":
        flash("Sorry, this book is not available.")
        return redirect(url_for("student_books"))

    active_record = BorrowRecord.query.filter_by(
        book_id=book.id,
        return_date=None
    ).first()

    if active_record:
        flash("This book is already borrowed.")
        return redirect(url_for("student_books"))

    new_record = BorrowRecord(
        user_id=user_id,
        book_id=book.id,
        due_date=datetime.utcnow() + timedelta(days=14)
    )

    book.status = "Borrowed"

    db.session.add(new_record)
    db.session.commit()

    flash("Book borrowed successfully! Return it within 14 days.")

    return redirect(url_for("student_books"))

    # MY BORROWED BOOKS (STUDENT ONLY)
@app.route("/my-borrowed-books")
def my_borrowed_books():

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    records = BorrowRecord.query.filter_by(
        user_id=session.get("user_id"),
        return_date=None
    ).order_by(BorrowRecord.borrow_date.desc()).all()

    return render_template(
        "my_borrowed_books.html",
        records=records
    )

    # EDIT BOOK (ADMIN ONLY)
@app.route("/edit-book/<int:book_id>", methods=["GET", "POST"])
def edit_book(book_id):

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    book = db.session.get(Book, book_id)

    if not book:
        flash("Book not found.")
        return redirect(url_for("view_books"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        publisher = request.form.get("publisher", "").strip()
        isbn = request.form.get("isbn", "").strip()

        if not title or not author or not publisher or not isbn:
            flash("Please fill in all fields.")
            return redirect(url_for("edit_book", book_id=book.id))

        duplicate = Book.query.filter(
            Book.isbn == isbn,
            Book.id != book.id
        ).first()

        if duplicate:
            flash("This ISBN already belongs to another book.")
            return redirect(url_for("edit_book", book_id=book.id))

        book.title = title
        book.author = author
        book.publisher = publisher
        book.isbn = isbn

        db.session.commit()

        flash("Book updated successfully!")
        return redirect(url_for("view_books"))

    return render_template("edit_book.html", book=book)


# DELETE BOOK (ADMIN ONLY)
@app.route("/delete-book/<int:book_id>", methods=["POST"])
def delete_book(book_id):

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    book = db.session.get(Book, book_id)

    if not book:
        flash("Book not found.")
        return redirect(url_for("view_books"))

    # Do not delete books that have borrowing history
    if BorrowRecord.query.filter_by(book_id=book.id).first():
        flash("This book has borrowing records and cannot be deleted.")
        return redirect(url_for("view_books"))

    db.session.delete(book)
    db.session.commit()

    flash("Book deleted successfully!")
    return redirect(url_for("view_books"))


# STUDENT DASHBOARD
@app.route("/student")
def student_dashboard():

    if session.get("role") != "student":
        flash("Student login required.")
        return redirect(url_for("login"))

    student_id = session["user_id"]

    student = db.session.get(User, student_id)

    if not student or not student.is_active:
        session.clear()
        flash("Please login again.")
        return redirect(url_for("login"))

    borrowed_books = BorrowRecord.query.filter_by(
        user_id=student_id,
        return_date=None
    ).all()

    # BOOK AVAILABILITY COUNTS
    total_books = Book.query.count()

    available_books = Book.query.filter_by(
        status="Available"
    ).count()

    borrowed_books_count = Book.query.filter_by(
        status="Borrowed"
    ).count()

    # TODAY'S DATE
    today = datetime.utcnow().date()

    return render_template(
        "student_dashboard.html",
        student=student,
        borrowed_books=borrowed_books,
        total_books=total_books,
        available_books=available_books,
        borrowed_books_count=borrowed_books_count,
        today=today
    )

# LOGOUT
@app.route("/logout", methods=["POST"])
def logout():

    session.clear()
    flash("You have logged out successfully.")

    return redirect(url_for("login"))

    # CHANGE PASSWORD
@app.route("/change-password", methods=["GET", "POST"])
def change_password():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    user = db.session.get(User, session["user_id"])

    if not user:
        session.clear()
        return redirect(url_for("login"))

    if request.method == "POST":

        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not check_password_hash(user.password, current_password):
            flash("Current password is incorrect.")

        elif len(new_password) < 8:
            flash("New password must have at least 8 characters.")

        elif new_password != confirm_password:
            flash("New passwords do not match.")

        elif check_password_hash(user.password, new_password):
            flash("Choose a different password.")

        else:
            user.password = generate_password_hash(new_password)
            db.session.commit()

            flash("Password changed successfully!")
            return redirect(url_for("change_password"))

    return render_template("change_password.html")


# ADMIN CREATES ADMIN ACCOUNT
@app.cli.command("create-admin")
def create_admin():

    name = input("Enter admin name: ").strip()
    email = input("Enter admin email: ").strip().lower()
    password = input("Enter admin password: ")

    if not name or not email or len(password) < 8:
        print("Enter valid details. Password must have 8 characters.")
        return

    if User.query.filter_by(email=email).first():
        print("This email already exists.")
        return

    admin = User(
        name=name,
        email=email,
        password=generate_password_hash(password),
        role="admin"
    )

    db.session.add(admin)
    db.session.commit()

    print("Admin account created successfully!")

# PROMOTE EXISTING USER TO ADMIN
@app.cli.command("make-admin")
def make_admin():
    email = input("Enter registered email: ").strip().lower()

    user = User.query.filter_by(email=email).first()

    if user:
        user.role = "admin"
        db.session.commit()
        print("User successfully changed to Admin!")
    else:
        print("User not found. Please check the email.")

# RETURN BOOK WITH FINE CALCULATION
@app.route("/return-book/<int:record_id>", methods=["POST"])
def return_book(record_id):

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    student = db.session.get(User, session.get("user_id"))

    if not student or not student.is_active:
        session.clear()
        flash("Student account not found or inactive. Please login again.")
        return redirect(url_for("login"))

    record = BorrowRecord.query.filter_by(
        id=record_id,
        user_id=student.id,
        return_date=None
    ).first()

    if not record:
        flash("Borrowed book record not found.")
        return redirect(url_for("my_borrowed_books"))

    return_date = datetime.utcnow()

    overdue_days = max(
        0,
        (return_date.date() - record.due_date.date()).days
    )

    fine_amount = overdue_days * 5

    record.return_date = return_date
    record.fine = fine_amount
    record.book.status = "Available"

    db.session.commit()

    if fine_amount > 0:
        flash(f"Book returned! Your fine is ₹{fine_amount}.")
    else:
        flash("Book returned successfully! No fine.")

    return redirect(url_for("my_borrowed_books"))
    
    # ADMIN MANAGE BORROWED BOOKS
@app.route("/admin-borrowed-books")
def admin_borrowed_books():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    records = BorrowRecord.query.order_by(
        BorrowRecord.borrow_date.desc()
    ).all()

    return render_template(
        "admin_borrowed_books.html",
        records=records
    )

    # STUDENT FINE HISTORY
@app.route("/fine-history")
def fine_history():

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    records = BorrowRecord.query.filter(
        BorrowRecord.user_id == session.get("user_id"),
        BorrowRecord.return_date.isnot(None),
        BorrowRecord.fine > 0
    ).order_by(BorrowRecord.return_date.desc()).all()

    total_fine = sum(record.fine or 0 for record in records)

    return render_template(
        "fine_history.html",
        records=records,
        total_fine=total_fine
    )

    # ADMIN FINE MANAGEMENT
@app.route("/admin-fines")
def admin_fines():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    records = BorrowRecord.query.filter(
        BorrowRecord.return_date.isnot(None),
        BorrowRecord.fine > 0
    ).order_by(BorrowRecord.return_date.desc()).all()

    total_fine = sum(record.fine or 0 for record in records)

    return render_template(
        "admin_fines.html",
        records=records,
        total_fine=total_fine
    )

    # ADMIN LIBRARY REPORTS
@app.route("/admin-reports")
def admin_reports():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    total_books = Book.query.count()

    total_students = User.query.filter_by(
        role="student"
    ).count()

    borrowed_books = BorrowRecord.query.filter_by(
        return_date=None
    ).count()

    returned_books = BorrowRecord.query.filter(
        BorrowRecord.return_date.isnot(None)
    ).count()

    total_fine = db.session.query(
        db.func.coalesce(db.func.sum(BorrowRecord.fine), 0)
    ).scalar()

    return render_template(
        "admin_reports.html",
        total_books=total_books,
        total_students=total_students,
        borrowed_books=borrowed_books,
        returned_books=returned_books,
        total_fine=total_fine
    )

   # ADMIN STUDENT MANAGEMENT
@app.route("/admin-students")
def admin_students():

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    search = request.args.get("q", "").strip()

    if search:
        students = User.query.filter(
            User.role == "student",
            db.or_(
                User.name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%")
            )
        ).order_by(User.id.desc()).all()
    else:
        students = User.query.filter_by(
            role="student"
        ).order_by(User.id.desc()).all()

    return render_template(
        "admin_students.html",
        students=students,
        search=search
    )

    # ADMIN VIEW STUDENT DETAILS
@app.route("/admin-student-details/<int:student_id>")
def admin_student_details(student_id):

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    student = User.query.filter_by(
        id=student_id,
        role="student"
    ).first_or_404()

    records = BorrowRecord.query.filter_by(
        user_id=student.id
    ).order_by(
        BorrowRecord.borrow_date.desc()
    ).all()

    total_borrowed = len(records)

    return render_template(
        "admin_student_details.html",
        student=student,
        records=records,
        total_borrowed=total_borrowed
    )

    # ACTIVATE / DEACTIVATE STUDENT
@app.route("/toggle-student/<int:student_id>", methods=["POST"])
def toggle_student(student_id):

    if session.get("role") != "admin":
        flash("Admin login required.")
        return redirect(url_for("login"))

    student = User.query.filter_by(
        id=student_id,
        role="student"
    ).first_or_404()

    student.is_active = not student.is_active

    db.session.commit()

    if student.is_active:
        flash("Student account activated successfully!")
    else:
        flash("Student account deactivated successfully!")

    return redirect(url_for("admin_students"))

 # STUDENT PROFILE MANAGEMENT
@app.route("/student-profile", methods=["GET", "POST"])
def student_profile():

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    student = db.session.get(User, session.get("user_id"))

    if not student or not student.is_active:
        session.clear()
        flash("Student account not found. Please login again.")
        return redirect(url_for("login"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not name or not email:
            flash("Please fill in all fields.")
            return redirect(url_for("student_profile"))

        existing_user = User.query.filter(
            User.email == email,
            User.id != student.id
        ).first()

        if existing_user:
            flash("This email address is already registered.")
            return redirect(url_for("student_profile"))

        student.name = name
        student.email = email

        db.session.commit()

        flash("Profile updated successfully!")
        return redirect(url_for("student_profile"))

    return render_template(
        "student_profile.html",
        student=student
    )

   # STUDENT BOOK BORROWING HISTORY
@app.route("/borrowing-history")
def borrowing_history():

    if session.get("role") != "student":
        flash("Please login as a student.")
        return redirect(url_for("login"))

    student = db.session.get(User, session.get("user_id"))

    if not student or not student.is_active:
        session.clear()
        flash("Student account not found or inactive. Please login again.")
        return redirect(url_for("login"))

    records = BorrowRecord.query.filter_by(
        user_id=student.id
    ).order_by(
        BorrowRecord.borrow_date.desc()
    ).all()

    return render_template(
        "borrowing_history.html",
        records=records
    )


# RUN APPLICATION
if __name__ == "__main__":
    app.run(debug=True)