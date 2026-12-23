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


def test_speech_endpoint_closes_upload_after_rejected_content_type():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.speech import transcribe

    upload = UploadFile(
        filename="recording.bin",
        file=BytesIO(b"not audio"),
        headers={"content-type": "application/octet-stream"},
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(transcribe(file=upload, language="en"))

    assert error.value.status_code == 415
    assert upload.file.closed


def test_speech_endpoint_closes_upload_after_oversize_rejection():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.speech import MAX_AUDIO_BYTES, transcribe

    upload = UploadFile(
        filename="recording.webm",
        file=BytesIO(b"x" * (MAX_AUDIO_BYTES + 1)),
        headers={"content-type": "audio/webm"},
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(transcribe(file=upload, language="en"))

    assert error.value.status_code == 413
    assert upload.file.closed


def test_speech_endpoint_closes_upload_after_invalid_language():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.speech import transcribe

    upload = UploadFile(
        filename="recording.webm",
        file=BytesIO(b"sample-audio"),
        headers={"content-type": "audio/webm"},
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(transcribe(file=upload, language="es"))

    assert error.value.status_code == 422
    assert upload.file.closed


def test_speech_endpoint_closes_empty_upload():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.speech import transcribe

    upload = UploadFile(
        filename="empty.webm",
        file=BytesIO(b""),
        headers={"content-type": "audio/webm"},
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(transcribe(file=upload, language="en"))

    assert error.value.status_code == 400
    assert upload.file.closed


def test_speech_endpoint_closes_upload_after_success(monkeypatch):
    import asyncio
    from io import BytesIO

    from starlette.datastructures import UploadFile

    import backend.app.api.speech as speech_api

    monkeypatch.setattr(
        speech_api,
        "transcribe_audio",
        lambda audio, language, suffix: {
            "text": "Recognized words",
            "language": language,
            "detected_language": language,
            "duration_seconds": 1.0,
            "model": "test",
        },
    )
    upload = UploadFile(
        filename="recording.webm",
        file=BytesIO(b"sample-audio"),
        headers={"content-type": "audio/webm"},
    )

    result = asyncio.run(speech_api.transcribe(file=upload, language="en"))

    assert result["ok"] is True
    assert result["result"]["text"] == "Recognized words"
    assert upload.file.closed

def test_speech_endpoint_hides_raw_inference_exception(monkeypatch):
    import backend.app.api.speech as speech_api

    def fail_transcription(*_args):
        raise ValueError("private decoder details and local path")

    monkeypatch.setattr(speech_api, "transcribe_audio", fail_transcription)
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording.webm", b"sample-audio", "audio/webm")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Could not decode or transcribe this audio."
    assert "private decoder details" not in response.text
    assert "local path" not in response.text


def test_speech_endpoint_returns_service_unavailable_for_missing_model(monkeypatch):
    import backend.app.api.speech as speech_api

    monkeypatch.setattr(
        speech_api,
        "transcribe_audio",
        lambda *_args: (_ for _ in ()).throw(
            RuntimeError("Speech recognition is not installed.")
        ),
    )
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording.webm", b"sample-audio", "audio/webm")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Speech recognition is not installed."

def test_speech_endpoint_hides_unexpected_runtime_error_details(monkeypatch):
    import backend.app.api.speech as speech_api

    monkeypatch.setattr(
        speech_api,
        "transcribe_audio",
        lambda *_args: (_ for _ in ()).throw(
            RuntimeError("private ffmpeg trace with /tmp/student-audio.webm")
        ),
    )
    response = TestClient(app).post(
        "/api/v1/speech/transcribe",
        data={"language": "en"},
        files={"file": ("recording.webm", b"sample-audio", "audio/webm")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Speech model is unavailable or failed during inference."
    assert "private ffmpeg trace" not in response.text
    assert "/tmp/student-audio.webm" not in response.text

