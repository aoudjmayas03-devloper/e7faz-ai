from fastapi.testclient import TestClient

from backend.app.main import app, resolve_cors_origins


client = TestClient(app)


def test_health_endpoint_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_api_responses_disable_caching_and_set_security_headers():
    response = client.get("/health")

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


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


def test_cors_allows_local_frontend_origin():
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_does_not_allow_unknown_origin():
    response = client.options(
        "/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers


def test_cors_rejects_unused_http_methods():
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
        },
    )

    assert response.status_code == 400



def test_cors_origin_resolver_uses_local_defaults_when_unset():
    origins = resolve_cors_origins(None)
    assert origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_cors_origin_resolver_strips_empty_entries():
    origins = resolve_cors_origins(" https://e7faz.example , , https://admin.example ")
    assert origins == ["https://e7faz.example", "https://admin.example"]


def test_cors_origin_resolver_rejects_wildcard():
    import pytest

    with pytest.raises(ValueError, match="Wildcard CORS is disabled"):
        resolve_cors_origins("*")


def test_cors_origin_resolver_rejects_empty_configuration():
    import pytest

    with pytest.raises(ValueError, match="At least one exact CORS origin"):
        resolve_cors_origins(" ,  ")



def test_cors_origin_resolver_rejects_paths_and_queries():
    import pytest

    for invalid_origin in (
        "https://e7faz.example/app",
        "https://e7faz.example?debug=1",
        "https://user:password@e7faz.example",
        "ftp://e7faz.example",
        "https://e7faz.example:99999",
    ):
        with pytest.raises(ValueError, match="exact http"):
            resolve_cors_origins(invalid_origin)


def test_cors_origin_resolver_accepts_https_origin_with_port():
    assert resolve_cors_origins("https://e7faz.example:8443") == [
        "https://e7faz.example:8443"
    ]


def test_capabilities_endpoint_reports_dependencies_without_claiming_runtime_ready(monkeypatch):
    from backend.app.api import status

    monkeypatch.setattr(status, "_package_present", lambda name: name in {
        "paddle", "paddleocr", "faster_whisper", "sentence_transformers"
    })
    monkeypatch.setattr(status, "which", lambda name: "/usr/bin/ffmpeg")

    response = client.get("/api/v1/status/capabilities")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["capabilities"]["literal_evaluation"]["runtime_tested"] is True
    assert payload["capabilities"]["ocr"]["dependencies_detected"] is True
    assert payload["capabilities"]["speech"]["dependencies_detected"] is True
    assert payload["capabilities"]["semantic_review"]["dependencies_detected"] is True
    assert payload["capabilities"]["ocr"]["runtime_tested"] is False
    assert "does not verify model weights" in payload["capabilities"]["note"]


def test_capabilities_endpoint_marks_optional_engines_missing(monkeypatch):
    from backend.app.api import status

    monkeypatch.setattr(status, "_package_present", lambda name: False)
    monkeypatch.setattr(status, "which", lambda name: None)

    response = client.get("/api/v1/status/capabilities")

    assert response.status_code == 200
    capabilities = response.json()["capabilities"]
    assert capabilities["literal_evaluation"]["dependencies_detected"] is True
    assert capabilities["ocr"]["dependencies_detected"] is False
    assert capabilities["speech"]["dependencies_detected"] is False
    assert capabilities["semantic_review"]["dependencies_detected"] is False
