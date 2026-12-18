from pathlib import Path

import numpy as np
import pandas as pd

from ai_engine.database.connection import get_connection


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CSV_FILE = (
    PROJECT_ROOT / "data" / "knowledge_base" / "knowledge_base.csv"
)

EMBEDDING_FILE = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "embeddings"
    / "knowledge_base_embeddings.npz"
)

TABLE_NAME = "knowledge_base"

COLUMNS = [
    "issue_id",
    "issue_title",
    "category",
    "application",
    "query_text",
    "query_type",
    "symptoms",
    "possible_causes",
    "diagnostic_steps",
    "resolution_steps",
    "escalation_conditions",
    "verification_status",
]


def load_and_validate_data():
    if not CSV_FILE.exists():
        raise FileNotFoundError(CSV_FILE)

    if not EMBEDDING_FILE.exists():
        raise FileNotFoundError(EMBEDDING_FILE)

    df = pd.read_csv(CSV_FILE, dtype=str, keep_default_na=False)

    data = np.load(EMBEDDING_FILE, allow_pickle=False)
    embeddings = data["embeddings"]

    if len(df) == 0:
        raise ValueError("Knowledge base is empty.")

    if not set(COLUMNS).issubset(df.columns):
        raise ValueError("Required CSV columns are missing.")

    if df[COLUMNS].eq("").any().any():
        raise ValueError("Knowledge base contains empty values.")

    if df["query_text"].duplicated().any():
        raise ValueError("Duplicate query variations found.")

    if embeddings.shape != (len(df), 384):
        raise ValueError(
            f"Unexpected embedding shape: {embeddings.shape}"
        )

    for column in COLUMNS:
        if column not in data.files:
            raise ValueError(
                f"Embedding file is missing column: {column}"
            )

        if not np.array_equal(
            df[column].to_numpy(dtype=str),
            data[column],
        ):
            raise ValueError(
                f"CSV and embedding data mismatch in: {column}"
            )

    if not np.isfinite(embeddings).all():
        raise ValueError("Invalid embedding values found.")

    if not np.allclose(
        np.linalg.norm(embeddings, axis=1),
        1.0,
        atol=1e-5,
    ):
        raise ValueError("Embeddings are not normalized.")

    print("Knowledge base and embeddings validated.")
    print("Query variations:", len(df))
    print("Canonical issues:", df["issue_id"].nunique())
    print("Embedding shape:", embeddings.shape)

    return df, embeddings


def migrate_data(df, embeddings):
    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_base (
                    id BIGSERIAL PRIMARY KEY,
                    issue_id TEXT NOT NULL,
                    issue_title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    application TEXT NOT NULL,
                    query_text TEXT NOT NULL UNIQUE,
                    query_type TEXT NOT NULL,
                    symptoms TEXT NOT NULL,
                    possible_causes TEXT NOT NULL,
                    diagnostic_steps TEXT NOT NULL,
                    resolution_steps TEXT NOT NULL,
                    escalation_conditions TEXT NOT NULL,
                    verification_status TEXT NOT NULL,
                    embedding VECTOR(384) NOT NULL
                );
            """)

            cur.execute(
                "SELECT COUNT(*) FROM knowledge_base"
            )
            existing_count = cur.fetchone()[0]

            if existing_count != 0:
                raise ValueError(
                    f"Knowledge base table already contains "
                    f"{existing_count} records. Migration stopped "
                    "to prevent duplicates."
                )

            records = []

            for index, row in df.iterrows():
                vector = "[" + ",".join(
                    map(str, embeddings[index].tolist())
                ) + "]"

                records.append(
                    tuple(row[column] for column in COLUMNS)
                    + (vector,)
                )

            cur.executemany(
                """
                INSERT INTO knowledge_base (
                    issue_id,
                    issue_title,
                    category,
                    application,
                    query_text,
                    query_type,
                    symptoms,
                    possible_causes,
                    diagnostic_steps,
                    resolution_steps,
                    escalation_conditions,
                    verification_status,
                    embedding
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s::vector
                );
                """,
                records,
            )

    print("\nMigration completed successfully.")
    print("Records migrated:", len(records))


def main():
    df, embeddings = load_and_validate_data()
    migrate_data(df, embeddings)


if __name__ == "__main__":
    main()
