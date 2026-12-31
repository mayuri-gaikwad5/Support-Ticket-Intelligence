from ai_engine.knowledge_base import retriever


class FakeVector:
    def __init__(self, value):
        self.value = value

    def tolist(self):
        return [self.value]


class FakeTokenizer:
    def encode(self, text, add_special_tokens=False):
        return [int(token) for token in text.split()]

    def decode(
        self,
        token_ids,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=True,
    ):
        return " ".join(str(token) for token in token_ids)


class FakeModel:
    tokenizer = FakeTokenizer()

    def __init__(self):
        self.encoded_texts = []

    def encode(self, texts, **kwargs):
        self.encoded_texts = texts
        return [FakeVector(index + 1) for index, _ in enumerate(texts)]


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params):
        self.query = query
        self.params = params

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, rows):
        self.fake_cursor = FakeCursor(rows)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self.fake_cursor


def dense_row(issue_id, score):
    return (
        issue_id,
        f"Issue {issue_id}",
        "Technical Issue",
        "Application",
        f"Matched variation for {issue_id}",
        "curated",
        "symptoms",
        "causes",
        "diagnostics",
        "resolution",
        "escalation",
        "draft",
        None,
        score,
        None,
        None,
    )


def test_long_query_embeds_chunks_and_keeps_best_similarity_per_issue(monkeypatch):
    model = FakeModel()
    # Three query chunks each trigger one curated query and one
    # approved-resolution query. These rows simulate repeated issue matches.
    rows_by_connection = [
        [dense_row("KB-1", 0.74), dense_row("KB-2", 0.82)],
        [],
        [dense_row("KB-1", 0.91), dense_row("KB-3", 0.79)],
        [],
        [dense_row("KB-1", 0.91), dense_row("KB-3", 0.79)],
        [],
    ]
    connections = iter(
        FakeConnection(rows) for rows in rows_by_connection
    )

    monkeypatch.setattr(retriever, "load_model", lambda: model)
    monkeypatch.setattr(
        retriever,
        "get_connection",
        lambda: next(connections),
    )
    monkeypatch.setattr(retriever, "register_vector", lambda connection: None)
    monkeypatch.setattr(retriever, "Vector", lambda values: values)

    query = " ".join(str(token) for token in range(400))
    results = retriever.retrieve_knowledge_base_issues(query, top_k=3)

    assert len(model.encoded_texts) == 3
    assert [item["issue_id"] for item in results] == [
        "KB-1",
        "KB-2",
        "KB-3",
    ]
    assert results[0]["similarity_score"] == 0.91
    assert [item["rank"] for item in results] == [1, 2, 3]


class MultiFetchCursor:
    def __init__(self, result_sets):
        self.result_sets = iter(result_sets)
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params):
        self.queries.append((query, params))

    def fetchall(self):
        return next(self.result_sets)


class MultiFetchConnection:
    def __init__(self, result_sets):
        self.fake_cursor = MultiFetchCursor(result_sets)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self.fake_cursor


def test_dense_retrieval_reconstructs_all_sibling_chunks_in_order(monkeypatch):
    approved_parent_row = (
        42,
        "RES-42",
        "Issue 42",
        "Technical Issue",
        "SupportIQ Resolved Ticket",
        "Complete searchable resolution",
        "verified_resolution",
        "Ticket description",
        "Root cause",
        "Verification notes",
        "Resolution steps",
        "",
        "verified",
        "resolved",
        0.93,
        "TKT-42",
        7,
        102,
        1,
        "best matching child chunk",
        1,
    )
    sibling_rows = [
        (42, 100, 0, "first resolution chunk"),
        (42, 101, 1, "second resolution chunk"),
        (42, 102, 2, "third resolution chunk"),
    ]
    approved_connection = MultiFetchConnection([[approved_parent_row], sibling_rows])
    connections = iter([
        FakeConnection([]),  # curated knowledge query
        approved_connection,  # approved parent search and sibling reconstruction
    ])

    monkeypatch.setattr(
        retriever, "get_connection", lambda: next(connections)
    )
    monkeypatch.setattr(retriever, "register_vector", lambda connection: None)
    monkeypatch.setattr(retriever, "Vector", lambda values: values)

    results = retriever._retrieve_for_embedding(
        vector=[0.1] * 384,
        top_k=5,
        categories=None,
    )

    assert len(results) == 1
    result = results[0]
    assert result["issue_id"] == "RES-42"
    assert result["matched_chunk_index"] == 1
    assert [chunk["chunk_index"] for chunk in result["chunks"]] == [0, 1, 2]
    assert [chunk["chunk_text"] for chunk in result["chunks"]] == [
        "first resolution chunk",
        "second resolution chunk",
        "third resolution chunk",
    ]
    approved_search_sql = approved_connection.fake_cursor.queries[0][0]
    assert "PARTITION BY k.id" in approved_search_sql
    assert "ORDER BY approved_resolution_id, chunk_index" in (
        approved_connection.fake_cursor.queries[1][0]
    )

