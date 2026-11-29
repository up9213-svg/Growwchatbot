from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["collection"] == "hdfc_mf_faq"
    assert body["embedding_model"] == "all-MiniLM-L6-v2"
    assert isinstance(body["chunk_count"], int)


def test_schemes_returns_four_schemes() -> None:
    response = client.get("/api/schemes")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 4
    ids = {item["id"] for item in body}
    assert ids == {"hdfc-large-cap", "hdfc-flexi-cap", "hdfc-elss", "hdfc-mid-cap"}


def test_api_info_mentions_no_advice() -> None:
    response = client.get("/api")
    assert response.status_code == 200
    assert "No investment advice" in response.json()["note"]
