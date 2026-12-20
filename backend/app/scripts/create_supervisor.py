
import getpass
import re
import sys

from psycopg.errors import UniqueViolation

from ai_engine.database.connection import get_connection
from backend.app.core.security import hash_password


def main():
    print("\n=== SupportIQ: Initial Supervisor Setup ===\n")

    name = input("Supervisor name: ").strip()
    email = input("Supervisor email: ").strip().lower()

    if len(name) < 2 or len(name) > 150:
        print("Error: Name must contain 2–150 characters.")
        return

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        print("Error: Enter a valid email address.")
        return

    password = getpass.getpass("Supervisor password: ")
    confirm_password = getpass.getpass("Confirm password: ")

    if password != confirm_password:
        print("Error: Passwords do not match.")
        return

    if len(password) < 8 or len(password) > 128:
        print("Error: Password must contain 8–128 characters.")
        return

    password_hash = hash_password(password)

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                # Prevent two bootstrap processes from creating
                # the initial Supervisor simultaneously.
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(827361, 1)"
                )

                cursor.execute(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM public.users
                        WHERE role = 'supervisor'
                    )
                    """
                )

                if cursor.fetchone()[0]:
                    print(
                        "Setup stopped: A Supervisor account "
                        "already exists."
                    )
                    return

                cursor.execute(
                    """
                    INSERT INTO public.users
                        (name, email, password_hash, role)
                    VALUES (%s, %s, %s, 'supervisor')
                    RETURNING id, name, email, role
                    """,
                    (name, email, password_hash),
                )

                user = cursor.fetchone()

        print("\nSupervisor account created successfully.")
        print(f"ID: {user[0]}")
        print(f"Name: {user[1]}")
        print(f"Email: {user[2]}")
        print(f"Role: {user[3]}")

    except UniqueViolation:
        print("Error: An account with this email already exists.")
    except Exception as error:
        print(f"Supervisor setup failed: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
