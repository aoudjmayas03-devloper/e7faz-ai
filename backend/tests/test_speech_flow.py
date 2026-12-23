from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.evaluation import compare_transcripts
from backend.app.services import speech


def test_evaluation_can_be_used_with_transcription_text():
    result = compare_transcripts(
        "La photosynthèse utilise la lumière",
        "La photosynthèse utilise la lumière",
    )
    assert result["score"] == 100.0


def test_speech_endpoint_rejects_unsupported_content_type():
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording.txt", b"not audio", "text/plain")},
    )
    assert response.status_code == 415


def test_speech_endpoint_rejects_unsupported_language():
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "es"},
        files={"file": ("recording.webm", b"audio", "audio/webm")},
    )
    assert response.status_code == 422


def test_speech_endpoint_rejects_empty_audio():
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "fr"},
        files={"file": ("recording.webm", b"", "audio/webm")},
    )
    assert response.status_code == 400


def test_speech_endpoint_rejects_audio_over_twenty_megabytes():
    oversized = b"x" * (20 * 1024 * 1024 + 1)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording.webm", oversized, "audio/webm")},
    )
    assert response.status_code == 413


def test_speech_endpoint_returns_transcription_when_engine_is_mocked(monkeypatch):
    import backend.app.api.speech as speech_api

    def fake_transcribe(audio, language, suffix):
        assert audio == b"sample-audio"
        assert language == "fr"
        assert suffix == ".webm"
        return {
            "text": "Bonjour le monde",
            "language": language,
            "detected_language": "en",
            "detected_language_probability": 0.88,
            "duration_seconds": 1.0,
            "model": "test",
        }

    monkeypatch.setattr(speech_api, "transcribe_audio", fake_transcribe)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "fr"},
        files={"file": ("recording.webm", b"sample-audio", "audio/webm")},
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["text"] == "Bonjour le monde"
    # The selected lesson language stays French even when speech is detected as English.
    assert result["language"] == "fr"
    assert result["detected_language"] == "en"
    assert result["detected_language_probability"] == 0.88


def test_speech_endpoint_reports_missing_optional_engine(monkeypatch):
    import backend.app.api.speech as speech_api

    def unavailable(*args):
        raise RuntimeError("Speech recognition is not installed.")

    monkeypatch.setattr(speech_api, "transcribe_audio", unavailable)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording.webm", b"sample-audio", "audio/webm")},
    )
    assert response.status_code == 503


def test_transcription_temporary_file_is_removed_after_success(monkeypatch):
    created_paths = []

    class Segment:
        text = "Recognized words"

    class Info:
        language = "en"
        language_probability = 0.91
        duration = 1.25

    class FakeModel:
        def transcribe(self, path, **kwargs):
            created_paths.append(Path(path))
            assert created_paths[-1].exists()
            assert kwargs["language"] is None  # Whisper auto-detects the spoken language.
            return [Segment()], Info()

    monkeypatch.setattr(speech, "_load_model", lambda: FakeModel())
    result = speech.transcribe_audio(b"fake-audio", "en", ".webm")

    assert result["text"] == "Recognized words"
    assert result["detected_language_probability"] == 0.91
    assert len(created_paths) == 1
    assert not created_paths[0].exists()


def test_transcription_temporary_file_is_removed_after_model_failure(monkeypatch):
    created_paths = []

    class FakeModel:
        def transcribe(self, path, **kwargs):
            created_paths.append(Path(path))
            assert created_paths[-1].exists()
            raise RuntimeError("simulated model failure")

    monkeypatch.setattr(speech, "_load_model", lambda: FakeModel())
    try:
        speech.transcribe_audio(b"fake-audio", "en", ".webm")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Expected the simulated model failure")

    assert len(created_paths) == 1
    assert not created_paths[0].exists()
