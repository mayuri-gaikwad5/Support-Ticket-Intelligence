"""BM25 lexical retrieval for curated and Supervisor-approved support knowledge.

This module is intentionally independent of the production MiniLM retriever.
It builds an in-memory BM25 index from the current database contents per call;
it does not modify embeddings or database records.
"""

import re
from collections import defaultdict

from rank_bm25 import BM25Okapi

from ai_engine.database.connection import get_connection


TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def tokenize(text):
    """Normalize text into simple lowercase alphanumeric BM25 tokens."""
    if text is None:
        return []
    return TOKEN_PATTERN.findall(str(text).lower())


def build_document_text(record):
    """Build a searchable document from the fields available on a record."""
    fields = (
        "issue_title",
        "application",
        "query_text",
        "symptoms",
        "possible_causes",
        "diagnostic_steps",
        "resolution_steps",
        "escalation_conditions",
    )
    return " ".join(
        str(record.get(field) or "")
        for field in fields
    )


def rank_documents(query, records, top_k=5):
    """Rank records with BM25Okapi and return one best variation per issue."""
    if not query or not str(query).strip():
        raise ValueError("Query cannot be empty.")

    if not isinstance(top_k, int) or not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10.")

    prepared = []
    tokenized_corpus = []

    for record in records:
        document = tokenize(build_document_text(record))
        if not document:
            continue
        prepared.append(record)
        tokenized_corpus.append(document)

    if not prepared:
        return []

    tokenized_query = tokenize(query)
    if not tokenized_query:
        return []

    bm25 = BM25Okapi(tokenized_corpus)
    scores = bm25.get_scores(tokenized_query)

    # Several curated query variations can represent the same canonical issue.
    # Keep the highest-scoring variation for each issue before final ranking.
    best_by_issue = {}
    for record, score in zip(prepared, scores):
        item = dict(record)
        item["bm25_score"] = float(score)
        issue_id = str(item.get("issue_id"))
        previous = best_by_issue.get(issue_id)
        if previous is None or item["bm25_score"] > previous["bm25_score"]:
            best_by_issue[issue_id] = item

    ranked = sorted(
        best_by_issue.values(),
        key=lambda item: item["bm25_score"],
        reverse=True,
    )[:top_k]

    for rank, item in enumerate(ranked, start=1):
        item["rank"] = rank

    return ranked


def _fetch_curated_records(categories=None):
    category_filter = ""
    params = ()
    if categories:
        category_filter = "WHERE category = ANY(%s)"
        params = (list(categories),)

    query = f"""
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
            NULL::text AS source_ticket_id,
            NULL::bigint AS source_resolution_id
        FROM knowledge_base
        {category_filter}
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

    columns = (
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
        "ticket_status",
        "source_ticket_id",
        "source_resolution_id",
    )
    return [dict(zip(columns, row)) for row in rows]


def _fetch_approved_resolution_records(categories=None):
    query = """
        SELECT
            'RES-' || k.resolution_id::text AS issue_id,
            t.ticket_title AS issue_title,
            COALESCE(
                t.confirmed_primary_category,
                t.gemini_primary_category,
                t.bart_primary_category,
                'Other'
            ) AS category,
            'SupportIQ Resolved Ticket' AS application,
            chunk.chunk_text AS query_text,
            'verified_resolution' AS query_type,
            t.ticket_description AS symptoms,
            r.root_cause AS possible_causes,
            r.verification_notes AS diagnostic_steps,
            r.resolution_steps,
            '' AS escalation_conditions,
            'verified' AS verification_status,
            t.ticket_status,
            k.source_ticket_id,
            k.resolution_id AS source_resolution_id,
            chunk.id AS matched_chunk_id,
            chunk.chunk_index AS matched_chunk_index,
            (
                SELECT json_agg(
                    json_build_object(
                        'chunk_id', sibling.id,
                        'chunk_index', sibling.chunk_index,
                        'chunk_text', sibling.chunk_text
                    )
                    ORDER BY sibling.chunk_index
                )
                FROM approved_ticket_resolution_chunks sibling
                WHERE sibling.approved_resolution_id = k.id
            ) AS chunks
        FROM approved_ticket_resolution_chunks chunk
        JOIN approved_ticket_resolutions k
          ON k.id = chunk.approved_resolution_id
        JOIN ticket_resolutions r ON r.id = k.resolution_id
        JOIN submitted_tickets t ON t.ticket_id = k.source_ticket_id
        WHERE r.resolution_status = 'verified'
          AND r.is_current = TRUE
          AND (
              %s::text[] IS NULL
              OR COALESCE(
                  t.confirmed_primary_category,
                  t.gemini_primary_category,
                  t.bart_primary_category,
                  'Other'
              ) = ANY(%s::text[])
          )
        ORDER BY k.id, chunk.chunk_index
    """

    category_values = list(categories) if categories else None
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (category_values, category_values))
            rows = cur.fetchall()

    columns = (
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
        "ticket_status",
        "source_ticket_id",
        "source_resolution_id",
        "matched_chunk_id",
        "matched_chunk_index",
        "chunks",
    )
    return [dict(zip(columns, row)) for row in rows]


def retrieve_knowledge_base_issues_bm25(query, top_k=5, categories=None):
    """Retrieve curated and approved knowledge using BM25 lexical ranking."""
    if not query or not str(query).strip():
        raise ValueError("Query cannot be empty.")

    if not isinstance(top_k, int) or not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10.")

    records = _fetch_curated_records(categories)
    records.extend(_fetch_approved_resolution_records(categories))
    return rank_documents(query, records, top_k=top_k)
