from pathlib import Path

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "knowledge_base.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "embeddings"
)

OUTPUT_FILE = OUTPUT_DIR / "knowledge_base_embeddings.npz"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

REQUIRED_COLUMNS = [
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


def load_knowledge_base():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Knowledge base not found: {INPUT_FILE}"
        )

    df = pd.read_csv(
        INPUT_FILE,
        dtype=str,
        keep_default_na=False,
    )

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    if df[REQUIRED_COLUMNS].eq("").any().any():
        raise ValueError(
            "Knowledge base contains empty values."
        )

    if df["query_text"].duplicated().any():
        raise ValueError(
            "Duplicate query variations found."
        )

    print("Knowledge base loaded successfully.")
    print("Total query variations:", len(df))
    print("Unique canonical issues:", df["issue_id"].nunique())

    return df


def generate_embeddings(df):
    print("\nLoading embedding model:", MODEL_NAME)

    model = SentenceTransformer(MODEL_NAME)

    print("\nGenerating knowledge-base embeddings...")

    embeddings = model.encode(
        df["query_text"].tolist(),
        batch_size=32,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    return embeddings


def save_embeddings(df, embeddings):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if embeddings.shape != (len(df), 384):
        raise ValueError(
            f"Unexpected embedding shape: {embeddings.shape}"
        )

    if not np.isfinite(embeddings).all():
        raise ValueError("Invalid embedding values found.")

    if not np.allclose(
        np.linalg.norm(embeddings, axis=1),
        1.0,
        atol=1e-5,
    ):
        raise ValueError("Embeddings are not normalized.")

    data = {
        column: df[column].to_numpy(dtype=str)
        for column in REQUIRED_COLUMNS
    }

    np.savez_compressed(
        OUTPUT_FILE,
        embeddings=embeddings,
        **data,
    )

    print("\n========== KNOWLEDGE BASE EMBEDDING SUMMARY ==========")
    print("Query variations:", len(df))
    print("Canonical issues:", df["issue_id"].nunique())
    print("Embedding shape:", embeddings.shape)
    print("Embedding dimensions:", embeddings.shape[1])
    print("All values finite:", np.isfinite(embeddings).all())
    print("All embeddings normalized: True")
    print("Saved to:", OUTPUT_FILE)


def main():
    df = load_knowledge_base()
    embeddings = generate_embeddings(df)
    save_embeddings(df, embeddings)


if __name__ == "__main__":
    main()
