from psycopg.rows import dict_row

from ai_engine.database.connection import get_connection


def get_categories() -> dict[str, str]:
    """
    Return the current classification categories as {name: description}.

    Categories are deliberately read from PostgreSQL on each call so newly
    created categories become available without restarting the API process.
    Missing or empty category configuration is treated as an operational
    error; the application must not silently fall back to a static list.
    """
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT name, description
                FROM classification_categories
                ORDER BY id
                """
            )
            rows = cursor.fetchall()

    categories = {
        row["name"]: row["description"]
        for row in rows
    }

    if not categories:
        raise RuntimeError(
            "No classification categories are configured. "
            "Apply database migration 008_dynamic_classification_categories.sql."
        )

    return categories
