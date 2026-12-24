from functools import lru_cache

from pgvector import Vector
from pgvector.psycopg import register_vector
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
    vector = Vector(query_embedding.tolist())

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
                NULL::text AS ticket_status,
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
            ticket_status,
            similarity_score,
            NULL::text AS source_ticket_id,
            NULL::bigint AS source_resolution_id
        FROM ranked_variations
        WHERE variation_rank = 1
        ORDER BY similarity_score DESC
        LIMIT %s;
    """

    with get_connection() as conn:
        register_vector(conn)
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
        "ticket_status",
        "similarity_score",
        "source_ticket_id",
        "source_resolution_id",
    ]

    results = [
        dict(zip(columns, row))
        for row in rows
    ]

    # Include only Supervisor-approved resolved-ticket knowledge. These records
    # remain separate from the curated knowledge_base table.
    with get_connection() as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    'RES-' || k.id::text AS issue_id,
                    t.ticket_title AS issue_title,
                    COALESCE(t.confirmed_primary_category,
                             t.gemini_primary_category,
                             t.bart_primary_category, 'Other') AS category,
                    'SupportIQ Resolved Ticket' AS application,
                    k.searchable_text AS query_text,
                    'verified_resolution' AS query_type,
                    t.ticket_description AS symptoms,
                    r.root_cause AS possible_causes,
                    r.verification_notes AS diagnostic_steps,
                    r.resolution_steps,
                    '' AS escalation_conditions,
                    'verified' AS verification_status,
                    t.ticket_status,
                    1 - (k.embedding <=> %s::vector) AS similarity_score,
                    k.source_ticket_id,
                    k.resolution_id AS source_resolution_id
                FROM approved_ticket_resolutions k
                JOIN ticket_resolutions r ON r.id = k.resolution_id
                JOIN submitted_tickets t ON t.ticket_id = k.source_ticket_id
                WHERE r.resolution_status = 'verified'
                  AND r.is_current = TRUE
                  AND k.embedding IS NOT NULL
                  AND (%s::text[] IS NULL OR COALESCE(
                      t.confirmed_primary_category,
                      t.gemini_primary_category,
                      t.bart_primary_category,
                      'Other'
                  ) = ANY(%s::text[]))
                ORDER BY k.embedding <=> %s::vector
                LIMIT %s
                """,
                (vector, list(categories) if categories else None,
                 list(categories) if categories else None, vector, top_k),
            )
            approved_rows = cur.fetchall()

    approved_results = [
        dict(zip(columns, row))
        for row in approved_rows
    ]
    results.extend(approved_results)
    results.sort(key=lambda item: float(item["similarity_score"]), reverse=True)
    results = results[:top_k]

    for rank, result in enumerate(results, start=1):
        result["rank"] = rank
        result["similarity_score"] = float(result["similarity_score"])

    return results
