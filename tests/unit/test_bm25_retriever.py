import pytest

from ai_engine.knowledge_base.bm25_retriever import (
    rank_documents,
    retrieve_knowledge_base_issues_bm25,
    tokenize,
)


def record(issue_id, title, query_text="", symptoms="", **extra):
    return {
        "issue_id": issue_id,
        "issue_title": title,
        "query_text": query_text,
        "symptoms": symptoms,
        "possible_causes": extra.get("possible_causes", ""),
        "diagnostic_steps": extra.get("diagnostic_steps", ""),
        "resolution_steps": extra.get("resolution_steps", ""),
        "escalation_conditions": extra.get("escalation_conditions", ""),
        "application": extra.get("application", ""),
        "verification_status": extra.get("verification_status", "verified"),
        "query_type": extra.get("query_type", "curated"),
        "category": extra.get("category", "Account / Authentication"),
        "source_ticket_id": extra.get("source_ticket_id"),
        "source_resolution_id": extra.get("source_resolution_id"),
    }


def test_tokenize_normalizes_case_and_punctuation():
    assert tokenize("Login ERROR: Password-reset!") == [
        "login", "error", "password", "reset"
    ]


def test_bm25_ranks_matching_document_first():
    records = [
        record("KB-1", "Payment gateway unavailable", "checkout transaction failed"),
        record("KB-2", "Password reset failure", "login authentication error"),
        record("KB-3", "Slow dashboard", "application performance issue"),
    ]

    results = rank_documents(
        "login authentication error",
        records,
        top_k=3,
    )

    assert results[0]["issue_id"] == "KB-2"
    assert results[0]["rank"] == 1
    assert "bm25_score" in results[0]


def test_bm25_uses_richer_symptom_and_resolution_fields():
    records = [
        record("KB-1", "Generic account issue"),
        record(
            "KB-2",
            "Access problem",
            symptoms="authentication error after password reset",
            resolution_steps="reset authentication token",
        ),
        record(
            "KB-3",
            "Payment processing delay",
            symptoms="checkout transaction is pending",
        ),
    ]

    results = rank_documents("authentication error password reset", records)

    assert results[0]["issue_id"] == "KB-2"


def test_returns_only_best_variation_per_issue():
    records = [
        record("KB-1", "Password issue", "password login"),
        record("KB-1", "Password issue", "password reset login failure"),
        record("KB-2", "Payment issue", "payment declined"),
    ]

    results = rank_documents("password reset login failure", records)

    assert [item["issue_id"] for item in results].count("KB-1") == 1
    assert results[0]["issue_id"] == "KB-1"
    assert results[0]["query_text"] == "password reset login failure"


def test_returns_empty_for_empty_corpus():
    assert rank_documents("login failure", []) == []


def test_returns_empty_for_query_without_searchable_tokens():
    assert rank_documents("!!! ...", [record("KB-1", "Password issue")]) == []


@pytest.mark.parametrize("query", ["", "   ", None])
def test_rejects_empty_query(query):
    with pytest.raises(ValueError, match="Query cannot be empty"):
        rank_documents(query, [])


@pytest.mark.parametrize("top_k", [0, -1, 11, 1.5, "5", None])
def test_rejects_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k must be between 1 and 10"):
        rank_documents("login failure", [], top_k=top_k)


def test_database_retriever_combines_curated_and_approved_sources(monkeypatch):
    curated = [
        record("KB-1", "Password reset", "login password failure"),
    ]
    approved = [
        record(
            "RES-7",
            "Login failure after password reset",
            "verified login issue",
            symptoms="authentication error",
            query_type="verified_resolution",
            source_ticket_id="TKT-7",
            source_resolution_id=7,
        ),
    ]

    monkeypatch.setattr(
        "ai_engine.knowledge_base.bm25_retriever._fetch_curated_records",
        lambda categories=None: curated,
    )
    monkeypatch.setattr(
        "ai_engine.knowledge_base.bm25_retriever._fetch_approved_resolution_records",
        lambda categories=None: approved,
    )

    results = retrieve_knowledge_base_issues_bm25("login authentication error")

    assert {item["issue_id"] for item in results} == {"KB-1", "RES-7"}
    approved_result = next(item for item in results if item["issue_id"] == "RES-7")
    assert approved_result["verification_status"] == "verified"
    assert approved_result["source_ticket_id"] == "TKT-7"


def test_approved_resolution_fetch_preserves_all_ordered_sibling_chunks(monkeypatch):
    from ai_engine.knowledge_base import bm25_retriever

    chunks = [
        {"chunk_id": 100, "chunk_index": 0, "chunk_text": "first chunk"},
        {"chunk_id": 101, "chunk_index": 1, "chunk_text": "second chunk"},
        {"chunk_id": 102, "chunk_index": 2, "chunk_text": "third chunk"},
    ]
    row = (
        "RES-42",
        "Approved resolution title",
        "Technical Issue",
        "SupportIQ Resolved Ticket",
        "second chunk",
        "verified_resolution",
        "Ticket description",
        "Root cause",
        "Verification notes",
        "Resolution steps",
        "",
        "verified",
        "resolved",
        "TKT-42",
        7,
        101,
        1,
        chunks,
    )

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params):
            self.query = query
            self.params = params

        def fetchall(self):
            return [row]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def cursor(self):
            return Cursor()

    monkeypatch.setattr(
        bm25_retriever, "get_connection", lambda: Connection()
    )

    results = bm25_retriever._fetch_approved_resolution_records()

    assert len(results) == 1
    assert results[0]["issue_id"] == "RES-42"
    assert results[0]["matched_chunk_index"] == 1
    assert [chunk["chunk_index"] for chunk in results[0]["chunks"]] == [0, 1, 2]
    assert [chunk["chunk_text"] for chunk in results[0]["chunks"]] == [
        "first chunk",
        "second chunk",
        "third chunk",
    ]

