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
        (
            "semantic",
            {
                "task": "semantic",
                "language": "en",
                "status": "ok",
                "similarity": 0.9,
                "critical_markers_match": True,
                "requires_manual_review": True,
                "is_correct": None,
                "review_recommendation": "possible_paraphrase_review",
                "reference": "private lesson text",
                "transcript": "private student response",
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
    assert "reference" not in safe
    assert "transcript" not in safe
    assert "text" not in safe
    assert safe["text_content_printed"] is False
    assert safe["status"] == "ok"


@pytest.mark.parametrize(
    ("engine", "filename"),
    [("ocr", "lesson.txt"), ("speech", "voice.txt")],
)
def test_smoke_cli_rejects_unsupported_extension_before_model_load(
    monkeypatch, tmp_path, engine, filename
):
    sample = tmp_path / filename
    sample.write_text("not supported", encoding="utf-8")
    runner = smoke_test_models.run_ocr if engine == "ocr" else smoke_test_models.run_speech
    monkeypatch.setattr(
        "sys.argv",
        ["smoke_test_models", engine, "--language", "en", "--file", str(sample)],
    )
    monkeypatch.setattr(
        smoke_test_models,
        "run_ocr" if engine == "ocr" else "run_speech",
        lambda *args: pytest.fail("Model must not load for an unsupported file"),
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


@pytest.mark.parametrize("language", ["ar", "fr", "en"])
def test_semantic_smoke_test_uses_fixed_sample_and_reports_advisory_contract(
    monkeypatch, language
):
    captured = {}

    def fake_assess(reference, transcript, selected_language):
        captured["reference"] = reference
        captured["transcript"] = transcript
        captured["language"] = selected_language
        return {
            "similarity": 0.87,
            "critical_markers_match": True,
            "requires_manual_review": True,
            "is_correct": None,
            "review_recommendation": "possible_paraphrase_review",
        }

    monkeypatch.setattr(
        "backend.app.services.semantic.assess_semantic_similarity", fake_assess
    )
    report = smoke_test_models.run_semantic(language)
    safe = smoke_test_models.public_report(report, "semantic")
    serialized = json.dumps(safe, ensure_ascii=False)

    assert captured["language"] == language
    assert captured["reference"] != captured["transcript"]
    assert safe["similarity"] == 0.87
    assert safe["requires_manual_review"] is True
    assert safe["is_correct"] is None
    assert captured["reference"] not in serialized
    assert captured["transcript"] not in serialized


def test_semantic_smoke_cli_does_not_require_or_accept_a_file(monkeypatch):
    monkeypatch.setattr(
        "sys.argv", ["smoke_test_models", "semantic", "--language", "ar"]
    )
    monkeypatch.setattr(
        smoke_test_models,
        "run_semantic",
        lambda language: {
            "task": "semantic",
            "language": language,
            "status": "ok",
            "similarity": 0.8,
            "requires_manual_review": True,
            "is_correct": None,
            "text_content_printed": False,
        },
    )

    assert smoke_test_models.main() == 0


def test_semantic_smoke_cli_rejects_file_argument(monkeypatch, tmp_path):
    sample = tmp_path / "unused.txt"
    sample.write_text("not used", encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        [
            "smoke_test_models",
            "semantic",
            "--language",
            "en",
            "--file",
            str(sample),
        ],
    )

    with pytest.raises(SystemExit) as error:
        smoke_test_models.main()

    assert error.value.code == 2
