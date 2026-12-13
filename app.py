
import os
import sqlite3
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

from database import create_table

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-secret-key-change-before-deployment")

DATABASE = "tickets.db"

create_table()


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Access denied.")
            return redirect(url_for("dashboard"))
        return function(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not full_name or not username or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.")
            return redirect(url_for("register"))

        connection = get_db()
        try:
            connection.execute(
                """
                INSERT INTO users
                (full_name, username, password_hash, role)
                VALUES (?, ?, ?, 'employee')
                """,
                (full_name, username, generate_password_hash(password))
            )
            connection.commit()
            flash("Registration successful. Please log in.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username already exists.")
        finally:
            connection.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_db()
        user = connection.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        connection.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    connection = get_db()

    if session["role"] == "admin":
        tickets = connection.execute(
            "SELECT * FROM tickets"
        ).fetchall()
    else:
        tickets = connection.execute(
            "SELECT * FROM tickets WHERE user_id = ?",
            (session["user_id"],)
        ).fetchall()

    total = len(tickets)
    open_count = sum(t["status"] == "Open" for t in tickets)
    pending_count = sum(t["status"] == "Pending" for t in tickets)
    resolved_count = sum(t["status"] == "Resolved" for t in tickets)

    connection.close()

    return render_template(
        "dashboard.html",
        total=total,
        open_count=open_count,
        pending_count=pending_count,
        resolved_count=resolved_count
    )


@app.route("/ticket", methods=["GET", "POST"])
@login_required
def ticket():
    if request.method == "POST":
        issue = request.form.get("issue") or request.form.get("title", "")
        description = request.form.get("description", "")
        priority = request.form.get("priority", "Medium")

        if not issue.strip() or not description.strip():
            flash("Please complete all ticket fields.")
            return redirect(url_for("ticket"))

        connection = get_db()
        connection.execute(
            """
            INSERT INTO tickets
            (employee, issue, description, priority, status, user_id)
            VALUES (?, ?, ?, ?, 'Open', ?)
            """,
            (
                session.get("full_name", session["username"]),
                issue.strip(),
                description.strip(),
                priority,
                session["user_id"]
            )
        )
        connection.commit()
        connection.close()

        flash("Ticket submitted successfully.")
        return redirect(url_for("my_tickets"))

    return render_template("ticket.html")


@app.route("/my_tickets")
@login_required
def my_tickets():
    connection = get_db()

    if session["role"] == "admin":
        tickets = connection.execute(
            "SELECT * FROM tickets ORDER BY id DESC"
        ).fetchall()
    else:
        tickets = connection.execute(
            """
            SELECT * FROM tickets
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (session["user_id"],)
        ).fetchall()

    connection.close()
    return render_template("my_tickets.html", tickets=tickets)


@app.route("/view_tickets")
@admin_required
def view_tickets():
    connection = get_db()
    tickets = connection.execute(
        "SELECT * FROM tickets ORDER BY id DESC"
    ).fetchall()
    connection.close()

    return render_template("view_tickets.html", tickets=tickets)


@app.route("/search")
@admin_required
def search():
    keyword = request.args.get("q", "").strip()

    connection = get_db()
    tickets = connection.execute(
        """
        SELECT * FROM tickets
        WHERE employee LIKE ? OR issue LIKE ?
        ORDER BY id DESC
        """,
        (f"%{keyword}%", f"%{keyword}%")
    ).fetchall()
    connection.close()

    return render_template("view_tickets.html", tickets=tickets)


@app.route("/update_status/<int:ticket_id>", methods=["POST"])
@admin_required
def update_status(ticket_id):
    status = request.form.get("status")

    if status not in ["Open", "Pending", "Resolved"]:
        flash("Invalid status.")
        return redirect(url_for("view_tickets"))

    connection = get_db()
    connection.execute(
        "UPDATE tickets SET status = ? WHERE id = ?",
        (status, ticket_id)
    )
    connection.commit()
    connection.close()

    flash("Ticket status updated.")
    return redirect(url_for("view_tickets"))


if __name__ == "__main__":
    app.run(debug=True)
