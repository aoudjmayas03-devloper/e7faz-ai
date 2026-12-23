"""API-level integration tests for the complete E7FAZ practice flow.

Optional OCR and speech engines are mocked here; these tests verify routing,
validation, response contracts, and hand-off between the API stages, not model
accuracy or real microphone/browser behavior.
"""
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from backend.app.main import app


def _lesson_image() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (24, 24), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_end_to_end_ocr_transcription_and_literal_evaluation(monkeypatch):
    import backend.app.api.ocr as ocr_api
    import backend.app.api.speech as speech_api

    def fake_ocr(image_bytes: bytes, language: str) -> dict:
        assert image_bytes.startswith(b"\x89PNG")
        assert language == "en"
        return {
            "text": "Plants don't need water.",
            "lines": ["Plants don't need water."],
            "confidence": 0.98,
            "line_count": 1,
            "language": language,
        }

    def fake_transcription(audio: bytes, language: str, suffix: str) -> dict:
        assert audio == b"mock-audio"
        assert language == "en"
        assert suffix == ".webm"
        return {
            "text": "Plants do need water.",
            "language": language,
            "detected_language": language,
            "detected_language_probability": 0.94,
            "duration_seconds": 2.0,
            "model": "mock-speech-engine",
        }

    monkeypatch.setattr(ocr_api, "extract_text", fake_ocr)
    monkeypatch.setattr(speech_api, "transcribe_audio", fake_transcription)
    client = TestClient(app)

    ocr_response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.png", _lesson_image(), "image/png")},
    )
    assert ocr_response.status_code == 200
    reference = ocr_response.json()["result"]["text"]
    assert reference == "Plants don't need water."
    assert ocr_response.headers["cache-control"] == "no-store"

    speech_response = client.post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recitation.webm", b"mock-audio", "audio/webm")},
    )
    assert speech_response.status_code == 200
    speech_result = speech_response.json()["result"]
    transcript = speech_result["text"]
    assert transcript == "Plants do need water."
    assert speech_result["detected_language"] == "en"
    assert speech_result["detected_language_probability"] == 0.94
    assert speech_response.headers["cache-control"] == "no-store"

    evaluation_response = client.post(
        "/api/v1/practice/evaluate",
        json={"reference_text": reference, "transcript": transcript},
    )
    assert evaluation_response.status_code == 200
    result = evaluation_response.json()["result"]
    assert result["score"] < 100
    assert "not" in result["missing"]
    assert result["error_summary"]["critical"] >= 1
    assert result["spelling_review_count"] == 0
    assert evaluation_response.headers["cache-control"] == "no-store"


def test_end_to_end_flow_returns_clear_503_when_ocr_engine_is_unavailable(monkeypatch):
    import backend.app.api.ocr as ocr_api
    from backend.app.services.ocr import OCRUnavailableError

    def unavailable(*args):
        raise OCRUnavailableError("OCR engine is not installed.")

    monkeypatch.setattr(ocr_api, "extract_text", unavailable)
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "ar"},
        files={"file": ("lesson.png", _lesson_image(), "image/png")},
    )

    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]
    assert response.headers["cache-control"] == "no-store"


def test_semantic_endpoint_remains_advisory_when_model_is_mocked(monkeypatch):
    import backend.app.api.semantic as semantic_api

    def advisory_result(reference: str, transcript: str, language: str) -> dict:
        assert language == "fr"
        return {
            "similarity": 0.91,
            "is_correct": None,
            "requires_manual_review": True,
            "recommendation": "possible_paraphrase",
            "critical_markers": {"missing": [], "unexpected": []},
        }

    monkeypatch.setattr(semantic_api, "assess_semantic_similarity", advisory_result)
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "La cellule utilise de l'énergie.",
            "transcript": "La cellule emploie de l'énergie.",
            "language": "fr",
        },
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["is_correct"] is None
    assert result["requires_manual_review"] is True

def test_practice_api_preserves_critical_negation_in_all_supported_languages():
    cases = [
        ("النبات لا يحتاج الماء", "النبات يحتاج الماء", "لا"),
        ("La cellule n'est pas active", "La cellule est pas active", "ne"),
        ("Plants don't need water", "Plants do need water", "not"),
    ]
    client = TestClient(app)
    for reference, transcript, expected_marker in cases:
        response = client.post(
            "/api/v1/practice/evaluate",
            json={"reference_text": reference, "transcript": transcript},
        )
        assert response.status_code == 200
        result = response.json()["result"]
        assert expected_marker in result["missing"]
        assert result["error_summary"]["critical"] >= 1
        assert result["spelling_review_count"] == 0


def test_semantic_endpoint_reports_unavailable_optional_model(monkeypatch):
    import backend.app.api.semantic as semantic_api

    def unavailable(*args):
        raise RuntimeError("Semantic model is not installed.")

    monkeypatch.setattr(semantic_api, "assess_semantic_similarity", unavailable)
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "Plants need light.",
            "transcript": "Plants require light.",
            "language": "en",
        },
    )
    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]
    assert response.headers["cache-control"] == "no-store"

def test_ocr_rejects_invalid_image_bytes_before_calling_engine(monkeypatch):
    import backend.app.api.ocr as ocr_api

    monkeypatch.setattr(
        ocr_api,
        "extract_text",
        lambda *args: (_ for _ in ()).throw(AssertionError("OCR must not run")),
    )
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "ar"},
        files={"file": ("lesson.png", b"not-an-image", "image/png")},
    )

    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"


def test_ocr_rejects_oversized_image_before_calling_engine(monkeypatch):
    import backend.app.api.ocr as ocr_api

    monkeypatch.setattr(
        ocr_api,
        "extract_text",
        lambda *args: (_ for _ in ()).throw(AssertionError("OCR must not run")),
    )
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={
            "file": (
                "lesson.png",
                b"x" * (ocr_api.MAX_IMAGE_BYTES + 1),
                "image/png",
            )
        },
    )

    assert response.status_code == 413
    assert response.headers["cache-control"] == "no-store"


def test_speech_api_reports_missing_optional_engine_as_503(monkeypatch):
    import backend.app.api.speech as speech_api

    def unavailable(*args):
        raise RuntimeError("Speech model is not installed.")

    monkeypatch.setattr(speech_api, "transcribe_audio", unavailable)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "ar"},
        files={"file": ("recitation.wav", b"mock-audio", "audio/wav")},
    )

    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]
    assert response.headers["cache-control"] == "no-store"


def test_speech_api_hides_unexpected_decoder_exception(monkeypatch):
    import backend.app.api.speech as speech_api

    def broken_decoder(*args):
        raise ValueError("private decoder diagnostic")

    monkeypatch.setattr(speech_api, "transcribe_audio", broken_decoder)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "fr"},
        files={"file": ("recitation.wav", b"mock-audio", "audio/wav")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Could not decode or transcribe this audio."
    assert "private decoder diagnostic" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_practice_api_rejects_blank_or_oversized_text():
    client = TestClient(app)
    blank = client.post(
        "/api/v1/practice/evaluate",
        json={"reference_text": "   ", "transcript": "answer"},
    )
    oversized = client.post(
        "/api/v1/practice/evaluate",
        json={"reference_text": "x" * 30_001, "transcript": "answer"},
    )

    assert blank.status_code == 422
    assert oversized.status_code == 422
