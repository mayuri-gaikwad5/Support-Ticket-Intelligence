from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.security import get_current_user
from backend.app.api.routes import resolutions


client = TestClient(app)


def supervisor_user():
    return {
        "id": 1,
        "name": "Supervisor",
        "email": "supervisor@example.com",
        "role": "supervisor",
        "is_active": True,
    }


def client_user():
    return {
        "id": 21,
        "name": "Customer",
        "email": "customer@example.com",
        "role": "client",
        "is_active": True,
    }


def setup_database(monkeypatch, fetchone_results):
    connection = MagicMock()
    cursor = MagicMock()
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    cursor.fetchone.side_effect = fetchone_results
    monkeypatch.setattr(resolutions, "get_connection", lambda: connection)
    return cursor


class FakeTokenizer:
    def encode(self, text, add_special_tokens=False):
        return list(range(len(text.split())))

    def decode(self, token_ids, **kwargs):
        return " ".join(f"token-{token_id}" for token_id in token_ids)


class FakeEmbedding:
    def tolist(self):
        return [0.1] * 384


class FakeEmbeddingModel:
    tokenizer = FakeTokenizer()

    def encode(self, texts, **kwargs):
        assert texts
        assert kwargs["normalize_embeddings"] is True
        return [FakeEmbedding() for _ in texts]


def test_supervisor_approval_creates_approved_corpus_and_resolves_ticket(monkeypatch):
    pending = {
        "id": 31,
        "searchable_text": " ".join(f"resolution-token-{index}" for index in range(400)),
        "embedding": None,
    }
    candidate = {
        "id": 31,
        "approval_status": "approved",
        "reviewed_by": 1,
        "reviewed_at": "2026-12-21T10:00:00",
    }
    resolution = {
        "id": 44,
        "ticket_id": "TKT-APPROVE",
        "root_cause": "Connection timeout",
        "resolution_steps": "Restarted the service",
        "verification_notes": "Requests succeeded after restart",
    }
    cursor = setup_database(
        monkeypatch,
        [pending, candidate, resolution, None, {"id": 55}, {"id": 44}],
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, supervisor_user)
    monkeypatch.setattr(resolutions, "load_model", lambda: FakeEmbeddingModel())

    response = client.post(
        "/api/knowledge-candidates/31/decision",
        json={"decision": "approved"},
    )

    assert response.status_code == 200
    assert response.json()["candidate"]["approval_status"] == "approved"
    statements = [call.args[0] for call in cursor.execute.call_args_list]
    assert any("INSERT INTO approved_ticket_resolutions" in sql for sql in statements)
    assert any("INSERT INTO approved_ticket_resolution_chunks" in sql for sql in statements)
    chunk_inserts = [
        call for call in cursor.execute.call_args_list
        if "INSERT INTO approved_ticket_resolution_chunks" in call.args[0]
    ]
    assert len(chunk_inserts) == 3
    assert [call.args[1][1] for call in chunk_inserts] == [0, 1, 2]
    assert all(
        len(call.args[1][3].strip("[]").split(",")) == 384
        for call in chunk_inserts
    )
    assert any(
        "SET resolution_status = 'verified'" in sql and "is_current = TRUE" in sql
        for sql in statements
    )
    assert any(
        "SET ticket_status = 'Resolved'" in sql
        for sql in statements
    )


def test_supervisor_rejection_requires_reason():
    response = client.post(
        "/api/knowledge-candidates/31/decision",
        json={"decision": "rejected", "rejection_reason": "   "},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "A rejection reason is required."


def test_supervisor_rejection_does_not_insert_approved_corpus(monkeypatch):
    pending = {
        "id": 32,
        "searchable_text": "Root cause: invalid configuration",
        "embedding": None,
    }
    candidate = {
        "id": 32,
        "approval_status": "rejected",
        "reviewed_by": 1,
        "reviewed_at": "2026-12-21T10:00:00",
    }
    cursor = setup_database(monkeypatch, [pending, candidate])
    monkeypatch.setitem(app.dependency_overrides, get_current_user, supervisor_user)

    response = client.post(
        "/api/knowledge-candidates/32/decision",
        json={
            "decision": "rejected",
            "rejection_reason": "The proposed fix did not address the root cause.",
        },
    )

    assert response.status_code == 200
    assert response.json()["candidate"]["approval_status"] == "rejected"
    statements = [call.args[0] for call in cursor.execute.call_args_list]
    assert any(
        "SET resolution_status = 'unsuccessful'" in sql
        and "is_current = FALSE" in sql
        for sql in statements
    )
    assert not any("INSERT INTO approved_ticket_resolutions" in sql for sql in statements)


def test_client_reporting_unresolved_reopens_ticket_and_deactivates_resolution(monkeypatch):
    confirmation = {
        "ticket_id": "TKT-CLIENT-FEEDBACK",
        "client_resolution_confirmed": False,
        "client_confirmed_at": "2026-12-21T10:00:00",
    }
    cursor = setup_database(monkeypatch, [confirmation])
    monkeypatch.setitem(app.dependency_overrides, get_current_user, client_user)

    response = client.post(
        "/api/tickets/TKT-CLIENT-FEEDBACK/client-resolution-feedback",
        json={
            "resolved": False,
            "feedback": "The issue returned after the suggested steps.",
        },
    )

    assert response.status_code == 200
    assert response.json()["confirmation"]["client_resolution_confirmed"] is False
    assert cursor.execute.call_count == 2

    ticket_update, resolution_update = [
        call.args[0] for call in cursor.execute.call_args_list
    ]
    assert "ticket_status = CASE WHEN %s = FALSE THEN 'In Progress'" in ticket_update
    assert "WHERE ticket_id = %s AND client_id = %s" in ticket_update
    assert "SET is_current = FALSE" in resolution_update
    assert "WHERE ticket_id = %s AND is_current = TRUE" in resolution_update



def test_embedding_failure_keeps_candidate_pending_for_retry(monkeypatch):
    pending = {
        "id": 33,
        "searchable_text": "Root cause: service unavailable",
        "embedding": None,
    }
    cursor = setup_database(monkeypatch, [pending])
    monkeypatch.setitem(app.dependency_overrides, get_current_user, supervisor_user)

    class BrokenEmbeddingModel:
        def encode(self, texts, **kwargs):
            raise RuntimeError("Embedding model unavailable")

    monkeypatch.setattr(
        resolutions,
        "load_model",
        lambda: BrokenEmbeddingModel(),
    )

    response = client.post(
        "/api/knowledge-candidates/33/decision",
        json={"decision": "approved"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Knowledge embedding is unavailable. Please retry approval later."
    )
    assert cursor.execute.call_count == 1
