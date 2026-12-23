"""Tests for privacy-safe optional-model smoke-test reports."""
from backend.scripts.smoke_test_models import public_report


def test_speech_smoke_report_includes_detection_metadata_without_transcript():
    report = {
        "task": "speech",
        "language": "fr",
        "status": "ok",
        "detected_language": "en",
        "detected_language_probability": 0.87,
        "duration_seconds": 12.5,
        "model": "base",
        "elapsed_seconds": 3.2,
        "text_content_printed": False,
        "text": "private spoken lesson",
        "transcript": "private spoken lesson",
    }

    safe = public_report(report, "speech")

    assert safe == {
        "task": "speech",
        "language": "fr",
        "status": "ok",
        "detected_language": "en",
        "detected_language_probability": 0.87,
        "duration_seconds": 12.5,
        "model": "base",
        "elapsed_seconds": 3.2,
        "text_content_printed": False,
    }
    assert "text" not in safe
    assert "transcript" not in safe


def test_all_smoke_reports_exclude_recognized_content():
    for engine, report in (
        ("ocr", {"task": "ocr", "text": "private lesson"}),
        ("speech", {"task": "speech", "text": "private transcript"}),
        ("semantic", {"task": "semantic", "reference": "private reference"}),
    ):
        safe = public_report(report, engine)
        assert "text" not in safe
        assert "transcript" not in safe
        assert "reference" not in safe
