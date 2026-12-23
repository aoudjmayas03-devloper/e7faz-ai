import json

import pytest

from backend.scripts import smoke_test_models


@pytest.mark.parametrize(
    ("engine", "report"),
    [
        (
            "ocr",
            {
                "task": "ocr",
                "language": "ar",
                "status": "ok",
                "line_count": 3,
                "confidence": 0.91,
                "text": "private lesson text",
                "file_path": "/private/student/lesson.png",
                "text_content_printed": False,
            },
        ),
        (
            "speech",
            {
                "task": "speech",
                "language": "fr",
                "status": "ok",
                "detected_language": "fr",
                "duration_seconds": 2.4,
                "model": "base",
                "text": "private voice transcript",
                "file_path": "/private/student/voice.wav",
                "text_content_printed": False,
            },
        ),
    ],
)
def test_public_smoke_report_excludes_lesson_content_and_local_paths(engine, report):
    safe = smoke_test_models.public_report(report, engine)
    serialized = json.dumps(safe, ensure_ascii=False)

    assert "private" not in serialized
    assert "file_path" not in safe
    assert "text" not in safe
    assert safe["text_content_printed"] is False
    assert safe["status"] == "ok"


def test_smoke_cli_rejects_unsupported_extension_before_model_load(
    monkeypatch, tmp_path
):
    sample = tmp_path / "lesson.txt"
    sample.write_text("not an image", encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        ["smoke_test_models", "ocr", "--language", "en", "--file", str(sample)],
    )
    monkeypatch.setattr(
        smoke_test_models,
        "run_ocr",
        lambda *args: pytest.fail("OCR model must not load for an unsupported file"),
    )

    with pytest.raises(SystemExit) as error:
        smoke_test_models.main()

    assert error.value.code == 2


def test_smoke_cli_rejects_empty_file_before_model_load(monkeypatch, tmp_path):
    sample = tmp_path / "lesson.png"
    sample.write_bytes(b"")
    monkeypatch.setattr(
        "sys.argv",
        ["smoke_test_models", "ocr", "--language", "en", "--file", str(sample)],
    )
    monkeypatch.setattr(
        smoke_test_models,
        "run_ocr",
        lambda *args: pytest.fail("OCR model must not load for an empty file"),
    )

    with pytest.raises(SystemExit) as error:
        smoke_test_models.main()

    assert error.value.code == 2


def test_smoke_cli_rejects_oversized_image_before_model_load(monkeypatch, tmp_path):
    sample = tmp_path / "lesson.png"
    sample.write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    monkeypatch.setattr(
        "sys.argv",
        ["smoke_test_models", "ocr", "--language", "en", "--file", str(sample)],
    )
    monkeypatch.setattr(
        smoke_test_models,
        "run_ocr",
        lambda *args: pytest.fail("OCR model must not load for an oversized file"),
    )

    with pytest.raises(SystemExit) as error:
        smoke_test_models.main()

    assert error.value.code == 2
