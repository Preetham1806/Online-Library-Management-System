📚 Online Library Management System

A web-based Online Library Management System developed using Python Flask, HTML, CSS, and PostgreSQL. It helps students browse books, borrow and return books, and manage their borrowing history. Administrators can manage books, students, borrowing records, and fines.

🚀 Live Demo

Live Website: "Open Online Library Management System" (https://online-library-system.onrender.com)

🛠️ Technologies Used

- Python
- Flask
- Flask-SQLAlchemy
- HTML5
- CSS3
- SQLite (local development)
- PostgreSQL (production database)
- Neon PostgreSQL
- Gunicorn
- Render (deployment)

✨ Features

👨‍🎓 Student Features

- Student registration and login
- Browse available books
- Search books by title, author, or ISBN
- Browse books by category
- Borrow books
- Return borrowed books
- View borrowed books
- View borrowing history
- View fine history
- Change password
- Manage student profile

👨‍💼 Admin Features

- Secure admin login
- Admin dashboard
- Add new books
- View all books
- Edit book details
- Delete books
- Manage borrowed books
- Manage student accounts
- Activate and deactivate students
- Manage library fines
- View library reports
- Monitor borrowing records

📂 Project Structure

Online-Library-System/
│
├── app.py
├── models.py
├── requirements.txt
├── migrate_db.py
├── check_db.py
│
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── admin_login.html
│   └── ...
│
├── static/
│   └── ...
│
├── instance/
│   └── library.db
│
└── README.md

⚙️ Installation and Setup

1. Clone the repository

git clone https://github.com/Preetham1806/Online-Library-Management-System.git

2. Open the project folder

cd Online-Library-Management-System

3. Create a virtual environment

python -m venv venv

4. Activate the virtual environment

Windows PowerShell:

.\venv\Scripts\Activate

5. Install required packages

pip install -r requirements.txt

6. Configure environment variables

Set a secure Flask secret key before running the application.

For PostgreSQL, configure "DATABASE_URL" with your database connection string.

Keep credentials private. Never upload secret keys or database passwords to GitHub.

7. Run the application

python app.py

Open your browser:

http://127.0.0.1:5000

🗄️ Database

The project supports:

- SQLite for local development.
- PostgreSQL for online deployment.
- Neon PostgreSQL as the production database provider.

SQLAlchemy is used for database operations.

🌐 Deployment

The application is deployed using Render with Neon PostgreSQL.

- Source code: GitHub
- Web hosting: Render
- Production database: Neon PostgreSQL
- Application server: Gunicorn

🔐 Security Features

- Password hashing
- Session-based authentication
- Role-based access control
- CSRF protection
- Secure session cookie settings
- Environment-based secret key
- Student account activation and deactivation

👨‍💻 Developer

Name: Preetham H

Qualification: Diploma in Computer Science and Engineering

Project: Online Library Management System

GitHub: "Preetham1806" (https://github.com/Preetham1806)

🎯 Project Objective

The main objective of this project is to develop a digital library management platform that simplifies book management, student registration, borrowing, returning, and fine management through a user-friendly web application.

---

⭐ If you find this project useful, consider giving the repository a star!