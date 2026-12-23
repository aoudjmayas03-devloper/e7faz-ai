"""Audio upload MIME handling regression tests."""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.mark.parametrize(
    ("content_type", "expected_suffix"),
    [
        ("audio/webm", ".webm"),
        ("audio/webm;codecs=opus", ".webm"),
        ("audio/ogg", ".ogg"),
        ("audio/ogg; codecs=opus", ".ogg"),
        ("audio/wav", ".wav"),
        ("audio/x-wav", ".wav"),
        ("audio/mpeg", ".mp3"),
        ("audio/mp3", ".mp3"),
        ("audio/mp4", ".m4a"),
        ("audio/x-m4a", ".m4a"),
    ],
)
def test_speech_endpoint_accepts_supported_audio_mime_types(
    monkeypatch, content_type, expected_suffix
):
    import backend.app.api.speech as speech_api

    received = {}

    def fake_transcribe(audio, language, suffix):
        received.update(audio=audio, language=language, suffix=suffix)
        return {
            "text": "A short test",
            "language": language,
            "detected_language": language,
            "duration_seconds": 1.0,
            "model": "test",
        }

    monkeypatch.setattr(speech_api, "transcribe_audio", fake_transcribe)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording", b"sample-audio", content_type)},
    )

    assert response.status_code == 200
    assert received == {
        "audio": b"sample-audio",
        "language": "en",
        "suffix": expected_suffix,
    }


@pytest.mark.parametrize(
    "content_type",
    ["application/octet-stream", "video/webm", "audio/aac", "audio/flac", ""],
)
def test_speech_endpoint_rejects_unsupported_audio_mime_types(content_type):
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording", b"sample-audio", content_type)},
    )

    assert response.status_code == 415
