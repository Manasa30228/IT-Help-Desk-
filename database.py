
import sqlite3
from werkzeug.security import generate_password_hash

DATABASE = "tickets.db"


def create_table():
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    # Create tickets table only if it does not already exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee TEXT NOT NULL,
            issue TEXT NOT NULL,
            description TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT DEFAULT 'Open'
        )
    """)

    # Check existing ticket columns
    cursor.execute("PRAGMA table_info(tickets)")
    ticket_columns = [column[1] for column in cursor.fetchall()]

    if "user_id" not in ticket_columns:
        cursor.execute("ALTER TABLE tickets ADD COLUMN user_id INTEGER")

    # Create users table only if it does not already exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'employee'
        )
    """)

    # Check existing users columns
    cursor.execute("PRAGMA table_info(users)")
    user_columns = [column[1] for column in cursor.fetchall()]

    required = ["id", "full_name", "username", "password_hash", "role"]

    if all(column in user_columns for column in required):
        cursor.execute(
            "SELECT id FROM users WHERE username = ?",
            ("admin",)
        )

        if cursor.fetchone() is None:
            cursor.execute("""
                INSERT INTO users
                (full_name, username, password_hash, role)
                VALUES (?, ?, ?, ?)
            """, (
                "Administrator",
                "admin",
                generate_password_hash("admin123"),
                "admin"
            ))

    connection.commit()
    connection.close()
