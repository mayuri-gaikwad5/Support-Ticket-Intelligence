from functools import lru_cache

from sentence_transformers import SentenceTransformer

from ai_engine.database.connection import get_connection


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def load_model():
    print("Loading embedding model:", MODEL_NAME)
    return SentenceTransformer(MODEL_NAME)


def retrieve_knowledge_base_issues(
    query,
    top_k=5,
    categories=None
):
    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    if not isinstance(top_k, int) or not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10.")

    model = load_model()

    query_embedding = model.encode(
        [query.strip()],
        convert_to_numpy=True,
        normalize_embeddings=True,
    )[0]

    vector = "[" + ",".join(
        map(str, query_embedding.tolist())
    ) + "]"

    category_filter = ""
    params = [vector, vector]

    if categories:
        category_filter = "WHERE category = ANY(%s)"
        params.append(list(categories))

    params.append(top_k)

    sql_query = f"""
        WITH ranked_variations AS (
            SELECT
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
                1 - (embedding <=> %s::vector) AS similarity_score,
                ROW_NUMBER() OVER (
                    PARTITION BY issue_id
                    ORDER BY embedding <=> %s::vector ASC
                ) AS variation_rank
            FROM knowledge_base
            {category_filter}
        )
        SELECT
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
            similarity_score
        FROM ranked_variations
        WHERE variation_rank = 1
        ORDER BY similarity_score DESC
        LIMIT %s;
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql_query, tuple(params))
            rows = cur.fetchall()

    columns = [
        "issue_id",
        "issue_title",
        "category",
        "application",
        "matched_query",
        "query_type",
        "symptoms",
        "possible_causes",
        "diagnostic_steps",
        "resolution_steps",
        "escalation_conditions",
        "verification_status",
        "similarity_score",
    ]

    results = [
        dict(zip(columns, row))
        for row in rows
    ]

    for rank, result in enumerate(results, start=1):
        result["rank"] = rank
        result["similarity_score"] = float(
            result["similarity_score"]
        )

    return results
