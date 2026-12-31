import pytest

from ai_engine.knowledge_base import retriever


class FakeVector:
    def tolist(self):
        return [0.1, 0.2, 0.3]


class FakeModel:
    def __init__(self):
        self.received_texts = None
        self.received_options = None

    def encode(self, texts, **kwargs):
        self.received_texts = texts
        self.received_options = kwargs
        return [FakeVector()]


class FakeCursor:
    def __init__(self, rows, followup_rows=None):
        self.rows = rows
        self.followup_rows = followup_rows or []
        self.fetchall_count = 0
        self.query = None
        self.params = None
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params):
        self.query = query
        self.params = params
        self.queries.append(query)

    def fetchall(self):
        self.fetchall_count += 1
        if self.fetchall_count == 1:
            return self.rows
        return self.followup_rows


class FakeConnection:
    def __init__(self, rows, followup_rows=None):
        self.fake_cursor = FakeCursor(rows, followup_rows)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self.fake_cursor


def sample_row(score=0.92):
    return (
        "KB-001",
        "Unable to access employee portal",
        "Account / Authentication",
        "Employee Portal",
        "Cannot sign in",
        "Access Issue",
        ["Login failure"],
        ["Incorrect credentials"],
        ["Check account status"],
        ["Reset password"],
        ["Escalate to IT administrator"],
        "verified",
        "Open",
        score,
    )


def setup_retrieval(monkeypatch, rows=None, approved_rows=None, approved_chunks=None):
    model = FakeModel()
    # The retriever intentionally opens one connection for curated KB records
    # and a second connection for Supervisor-approved resolved-ticket knowledge.
    curated_connection = FakeConnection(rows or [])
    approved_connection = FakeConnection(approved_rows or [], approved_chunks or [])
    connections = iter([curated_connection, approved_connection])

    monkeypatch.setattr(
        retriever,
        "load_model",
        lambda: model,
    )

    monkeypatch.setattr(
        retriever,
        "get_connection",
        lambda: next(connections),
    )

    # pgvector registration is an integration with a real Psycopg connection.
    # These unit tests use lightweight fake connections, so isolate that
    # database-specific setup while still testing retrieval queries and results.
    monkeypatch.setattr(
        retriever,
        "register_vector",
        lambda connection: None,
    )

    return model, curated_connection, approved_connection


def test_retrieves_knowledge_base_results(monkeypatch):
    model, connection, _ = setup_retrieval(
        monkeypatch,
        [sample_row()],
    )

    results = retriever.retrieve_knowledge_base_issues(
        "  Cannot sign in  ",
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["issue_id"] == "KB-001"
    assert results[0]["issue_title"] == "Unable to access employee portal"
    assert results[0]["similarity_score"] == 0.92
    assert results[0]["ticket_status"] == "Open"
    assert "ticket_status" in connection.fake_cursor.query
    assert results[0]["rank"] == 1

    assert model.received_texts == ["Cannot sign in"]
    assert model.received_options == {
        "convert_to_numpy": True,
        "normalize_embeddings": True,
    }

    assert "FROM knowledge_base" in connection.fake_cursor.query


def approved_sample_row(score=0.91):
    return (
        21,
        "RES-21",
        "Approved ticket resolution",
        "Technical Issue",
        "SupportIQ Resolved Ticket",
        "Ticket title and description with root cause and resolution",
        "verified_resolution",
        "API request timeout",
        "Database connection timeout",
        "Connection pool verified",
        "Restarted service and validated recovery",
        "",
        "verified",
        "Resolved",
        score,
        "TKT-SOURCE",
        21,
        301,
        0,
        "Ticket title and description with root cause and resolution",
        1,
    )


def test_retrieves_only_approved_ticket_resolution_corpus(monkeypatch):
    _, _, approved_connection = setup_retrieval(
        monkeypatch,
        [],
        [approved_sample_row()],
        [{"approved_resolution_id": 21, "id": 301, "chunk_index": 0,
          "chunk_text": "Ticket title and description with root cause and resolution"}],
    )

    results = retriever.retrieve_knowledge_base_issues("API timeout", top_k=5)

    assert len(results) == 1
    assert results[0]["issue_id"] == "RES-21"
    assert results[0]["source_ticket_id"] == "TKT-SOURCE"
    assert results[0]["ticket_status"] == "Resolved"
    assert any("t.ticket_status" in query for query in approved_connection.fake_cursor.queries)
    assert results[0]["source_resolution_id"] == 21
    assert any("FROM approved_ticket_resolution_chunks" in query for query in approved_connection.fake_cursor.queries)
    assert results[0]["chunks"][0]["chunk_index"] == 0
    assert all("approval_status = 'approved'" not in query for query in approved_connection.fake_cursor.queries)
    assert any("r.is_current = TRUE" in query for query in approved_connection.fake_cursor.queries)


def test_applies_category_filter(monkeypatch):
    _, connection, _ = setup_retrieval(monkeypatch)

    retriever.retrieve_knowledge_base_issues(
        "Payment failed",
        top_k=3,
        categories=["Payment / Billing"],
    )

    query = connection.fake_cursor.query
    params = connection.fake_cursor.params

    assert "WHERE category = ANY(%s)" in query
    assert params[2] == ["Payment / Billing"]
    assert params[3] == 3


def test_uses_requested_top_k(monkeypatch):
    _, connection, _ = setup_retrieval(monkeypatch)

    retriever.retrieve_knowledge_base_issues(
        "Application is slow",
        top_k=7,
    )

    assert connection.fake_cursor.params[-1] == 7


def test_returns_empty_list_when_no_matches(monkeypatch):
    setup_retrieval(monkeypatch, [])

    results = retriever.retrieve_knowledge_base_issues(
        "Unknown support issue",
    )

    assert results == []


def test_assigns_sequential_ranks(monkeypatch):
    rows = [
        sample_row(0.95),
        ("KB-002", *sample_row(0.88)[1:]),
    ]

    setup_retrieval(monkeypatch, rows)

    results = retriever.retrieve_knowledge_base_issues(
        "Portal login problem",
    )

    assert [item["rank"] for item in results] == [1, 2]
    assert [item["similarity_score"] for item in results] == [
        0.95,
        0.88,
    ]


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        None,
    ],
)
def test_rejects_empty_query(query):
    with pytest.raises(ValueError, match="Query cannot be empty"):
        retriever.retrieve_knowledge_base_issues(query)


@pytest.mark.parametrize(
    "top_k",
    [
        0,
        -1,
        11,
        1.5,
        "5",
        None,
    ],
)
def test_rejects_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k must be between 1 and 10"):
        retriever.retrieve_knowledge_base_issues(
            "Application issue",
            top_k=top_k,
        )


def test_applies_category_filter_to_approved_ticket_resolutions(monkeypatch):
    _, _, approved_connection = setup_retrieval(monkeypatch)

    retriever.retrieve_knowledge_base_issues(
        "Payment failed",
        top_k=4,
        categories=["Payment / Billing"],
    )

    query = approved_connection.fake_cursor.query
    params = approved_connection.fake_cursor.params

    assert "approved_ticket_resolution_chunks" in query
    assert "ANY(%s::text[])" in query
    assert params[2] == ["Payment / Billing"]
    assert params[3] == ["Payment / Billing"]
    assert params[4] == 4
