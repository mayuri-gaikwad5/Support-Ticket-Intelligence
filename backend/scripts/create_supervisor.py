"""Create the first SupportIQ supervisor account.

Set SUPERVISOR_NAME, SUPERVISOR_EMAIL and SUPERVISOR_PASSWORD in the
environment, then run: python -m backend.scripts.create_supervisor
"""
import os

from psycopg.rows import dict_row

from ai_engine.database.connection import get_connection
from backend.app.core.security import hash_password


def main() -> None:
    name = os.getenv("SUPERVISOR_NAME", "").strip()
    email = os.getenv("SUPERVISOR_EMAIL", "").strip().lower()
    password = os.getenv("SUPERVISOR_PASSWORD", "")

    if not name or not email or len(password) < 8:
        raise SystemExit(
            "Set SUPERVISOR_NAME, SUPERVISOR_EMAIL and "
            "SUPERVISOR_PASSWORD (minimum 8 characters)."
        )

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                "SELECT id FROM users WHERE role = 'supervisor' LIMIT 1"
            )
            if cursor.fetchone():
                raise SystemExit(
                    "A supervisor account already exists. No account was created."
                )

            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (%s, %s, %s, 'supervisor')
                RETURNING id, name, email, role
                """,
                (name, email, hash_password(password)),
            )
            user = cursor.fetchone()

    print(f"Supervisor account created: {user['email']} (ID: {user['id']})")


if __name__ == "__main__":
    main()
