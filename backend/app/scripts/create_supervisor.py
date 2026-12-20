import getpass
import re

from psycopg.errors import UniqueViolation

from ai_engine.database.connection import get_connection
from backend.app.core.security import hash_password


def main():
    print("Create the initial SupportIQ Supervisor account")
    name = input("Name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass.getpass("Password (minimum 8 characters): ")

    if len(name) < 2 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise SystemExit("Please enter a valid name and email.")
    if len(password) < 8:
        raise SystemExit("Password must contain at least 8 characters.")

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM users WHERE role = 'supervisor' LIMIT 1"
                )
                if cursor.fetchone():
                    raise SystemExit(
                        "A Supervisor account already exists. No account was created."
                    )
                cursor.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role)
                    VALUES (%s, %s, %s, 'supervisor')
                    """,
                    (name, email, hash_password(password)),
                )
        print("Supervisor account created successfully.")
    except UniqueViolation:
        raise SystemExit("An account with this email already exists.")


if __name__ == "__main__":
    main()
