from functools import lru_cache

from pgvector import Vector
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from ai_engine.database.connection import get_connection
from ai_engine.knowledge_base.text_chunker import split_text_into_chunks


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
QUERY_CHUNK_SIZE = 180
QUERY_CHUNK_OVERLAP = 30


@lru_cache(maxsize=1)
def load_model():
    print("Loading embedding model:", MODEL_NAME)
    return SentenceTransformer(MODEL_NAME)


def _retrieve_for_embedding(vector, top_k, categories):
    """Retrieve curated and approved historical records for one query vector."""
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

    with get_connection() as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(sql_query, tuple(params))
            rows = cur.fetchall()

    results = [dict(zip(columns, row)) for row in rows]

    # Search approved historical knowledge at child-chunk level, then attach
    # every sibling chunk so the parent document can be reconstructed.
    with get_connection() as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH ranked_chunks AS (
                    SELECT
                        k.id AS approved_resolution_id,
                        'RES-' || k.resolution_id::text AS issue_id,
                        t.ticket_title AS issue_title,
                        COALESCE(t.confirmed_primary_category,
                                 t.gemini_primary_category,
                                 t.bart_primary_category, 'Other') AS category,
                        'SupportIQ Resolved Ticket' AS application,
                        k.searchable_text AS matched_query,
                        'verified_resolution' AS query_type,
                        t.ticket_description AS symptoms,
                        r.root_cause AS possible_causes,
                        r.verification_notes AS diagnostic_steps,
                        r.resolution_steps,
                        '' AS escalation_conditions,
                        'verified' AS verification_status,
                        t.ticket_status,
                        1 - (chunk.embedding <=> %s::vector) AS similarity_score,
                        k.source_ticket_id,
                        k.resolution_id AS source_resolution_id,
                        chunk.id AS matched_chunk_id,
                        chunk.chunk_index AS matched_chunk_index,
                        chunk.chunk_text AS matched_chunk_text,
                        ROW_NUMBER() OVER (
                            PARTITION BY k.id
                            ORDER BY chunk.embedding <=> %s::vector ASC,
                                     chunk.chunk_index ASC
                        ) AS chunk_rank
                    FROM approved_ticket_resolution_chunks chunk
                    JOIN approved_ticket_resolutions k
                      ON k.id = chunk.approved_resolution_id
                    JOIN ticket_resolutions r ON r.id = k.resolution_id
                    JOIN submitted_tickets t ON t.ticket_id = k.source_ticket_id
                    WHERE r.resolution_status = 'verified'
                      AND r.is_current = TRUE
                      AND (%s::text[] IS NULL OR COALESCE(
                          t.confirmed_primary_category,
                          t.gemini_primary_category,
                          t.bart_primary_category, 'Other'
                      ) = ANY(%s::text[]))
                )
                SELECT
                    approved_resolution_id, issue_id, issue_title, category,
                    application, matched_query, query_type, symptoms,
                    possible_causes, diagnostic_steps, resolution_steps,
                    escalation_conditions, verification_status, ticket_status,
                    similarity_score, source_ticket_id, source_resolution_id,
                    matched_chunk_id, matched_chunk_index, matched_chunk_text,
                    chunk_rank
                FROM ranked_chunks
                WHERE chunk_rank = 1
                ORDER BY similarity_score DESC
                LIMIT %s
                """,
                (vector, vector, list(categories) if categories else None,
                 list(categories) if categories else None, top_k),
            )
            approved_rows = cur.fetchall()

            parent_ids = [row[0] for row in approved_rows]
            chunks_by_parent = {}
            if parent_ids:
                cur.execute(
                    """
                    SELECT approved_resolution_id, id, chunk_index, chunk_text
                    FROM approved_ticket_resolution_chunks
                    WHERE approved_resolution_id = ANY(%s)
                    ORDER BY approved_resolution_id, chunk_index
                    """,
                    (parent_ids,),
                )
                for parent_id, chunk_id, chunk_index, chunk_text in cur.fetchall():
                    chunks_by_parent.setdefault(parent_id, []).append({
                        "chunk_id": chunk_id,
                        "chunk_index": chunk_index,
                        "chunk_text": chunk_text,
                    })

    approved_columns = ["approved_resolution_id"] + columns + [
        "matched_chunk_id", "matched_chunk_index",
        "matched_chunk_text", "chunk_rank",
    ]

    for row in approved_rows:
        item = dict(zip(approved_columns, row))
        item["chunks"] = chunks_by_parent.get(item["approved_resolution_id"], [])
        item.pop("chunk_rank", None)
        results.append(item)
    return results


def retrieve_knowledge_base_issues(query, top_k=5, categories=None):
    """Retrieve by every query chunk and keep each issue's strongest match.

    Short queries retain the original single-embedding path. Long queries are
    split into 180-token windows with 30-token overlap. Each window is embedded
    and searched independently; duplicate issues are collapsed using their
    highest dense similarity before the final top-k ranking.
    """
    if not query or not str(query).strip():
        raise ValueError("Query cannot be empty.")

    if (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or not 1 <= top_k <= 10
    ):
        raise ValueError("top_k must be between 1 and 10.")

    model = load_model()
    chunks = split_text_into_chunks(
        query.strip(),
        getattr(model, "tokenizer", None),
        chunk_size=QUERY_CHUNK_SIZE,
        overlap=QUERY_CHUNK_OVERLAP,
    )

    embeddings = model.encode(
        chunks,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    # Search a wider pool per chunk so relevant matches from later chunks
    # have a chance to enter the merged candidate set.
    candidate_k = top_k
    best_by_issue = {}

    for embedding in embeddings:
        vector = Vector(embedding.tolist())
        chunk_results = _retrieve_for_embedding(
            vector,
            candidate_k,
            categories,
        )

        for item in chunk_results:
            issue_id = str(item["issue_id"])
            score = float(item["similarity_score"])
            current = best_by_issue.get(issue_id)

            if current is None or score > float(current["similarity_score"]):
                best_by_issue[issue_id] = {
                    **item,
                    "similarity_score": score,
                }

    results = sorted(
        best_by_issue.values(),
        key=lambda item: float(item["similarity_score"]),
        reverse=True,
    )[:top_k]

    for rank, result in enumerate(results, start=1):
        result["rank"] = rank

    return results
