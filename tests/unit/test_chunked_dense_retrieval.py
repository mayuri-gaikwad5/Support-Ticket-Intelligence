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
