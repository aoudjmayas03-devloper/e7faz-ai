from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_health_endpoint_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_practice_endpoint_returns_explainable_exact_match():
    response = client.post(
        "/api/v1/practice/evaluate",
        json={
            "reference_text": "La cellule contient un noyau.",
            "transcript": "La cellule contient un noyau.",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["result"]["score"] == 100.0
    assert payload["result"]["missing"] == []


def test_practice_endpoint_rejects_blank_reference():
    response = client.post(
        "/api/v1/practice/evaluate",
        json={"reference_text": "   ", "transcript": "un texte"},
    )
    assert response.status_code == 422


def test_practice_endpoint_rejects_missing_fields():
    response = client.post(
        "/api/v1/practice/evaluate",
        json={"reference_text": "Un cours."},
    )
    assert response.status_code == 422


def test_practice_endpoint_enforces_text_size_limit():
    response = client.post(
        "/api/v1/practice/evaluate",
        json={"reference_text": "a" * 30_001, "transcript": "a"},
    )
    assert response.status_code == 422
