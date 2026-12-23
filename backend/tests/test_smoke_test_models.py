import json

from backend.scripts import smoke_test_models


def test_smoke_cli_reports_metadata_without_printing_recognized_text(
    monkeypatch, tmp_path, capsys
):
    sample = tmp_path / "sample.png"
    sample.write_bytes(b"sample image bytes")
    secret_lesson = "PRIVATE LESSON CONTENT THAT MUST NOT APPEAR"

    monkeypatch.setattr(
        smoke_test_models,
        "run_ocr",
        lambda path, language: {
            "task": "ocr",
            "language": language,
            "status": "ok",
            "line_count": 2,
            "confidence": 0.95,
            "recognized_text": secret_lesson,
        },
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "smoke_test_models",
            "ocr",
            "--language",
            "ar",
            "--file",
            str(sample),
        ],
    )

    assert smoke_test_models.main() == 0
    output = capsys.readouterr().out
    payload = json.loads(output)

    assert payload["status"] == "ok"
    assert payload["language"] == "ar"
    assert secret_lesson not in output


def test_smoke_cli_returns_three_when_engine_detects_no_content(
    monkeypatch, tmp_path, capsys
):
    sample = tmp_path / "silent.wav"
    sample.write_bytes(b"sample audio bytes")

    monkeypatch.setattr(
        smoke_test_models,
        "run_speech",
        lambda path, language: {
            "task": "speech",
            "language": language,
            "status": "no_speech_detected",
            "text_content_printed": False,
        },
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "smoke_test_models",
            "speech",
            "--language",
            "fr",
            "--file",
            str(sample),
        ],
    )

    assert smoke_test_models.main() == 3
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "no_speech_detected"


def test_smoke_cli_classifies_missing_dependency(monkeypatch, tmp_path, capsys):
    sample = tmp_path / "sample.wav"
    sample.write_bytes(b"sample audio bytes")

    def missing_engine(path, language):
        raise RuntimeError("Speech recognition is not installed.")

    monkeypatch.setattr(smoke_test_models, "run_speech", missing_engine)
    monkeypatch.setattr(
        "sys.argv",
        [
            "smoke_test_models",
            "speech",
            "--language",
            "en",
            "--file",
            str(sample),
        ],
    )

    assert smoke_test_models.main() == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "dependency_missing"


def test_smoke_cli_rejects_empty_file(monkeypatch, tmp_path):
    sample = tmp_path / "empty.png"
    sample.write_bytes(b"")
    monkeypatch.setattr(
        "sys.argv",
        [
            "smoke_test_models",
            "ocr",
            "--language",
            "en",
            "--file",
            str(sample),
        ],
    )

    try:
        smoke_test_models.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("Expected argparse to reject an empty file")


def test_smoke_cli_does_not_print_raw_model_exception(monkeypatch, tmp_path, capsys):
    sample = tmp_path / "sample.wav"
    sample.write_bytes(b"sample audio bytes")
    private_detail = "PRIVATE TRANSCRIPT DATA"

    def failed_engine(path, language):
        raise ValueError(private_detail)

    monkeypatch.setattr(smoke_test_models, "run_speech", failed_engine)
    monkeypatch.setattr(
        "sys.argv",
        [
            "smoke_test_models",
            "speech",
            "--language",
            "en",
            "--file",
            str(sample),
        ],
    )

    assert smoke_test_models.main() == 1
    output = capsys.readouterr().out
    payload = json.loads(output)
    assert payload["status"] == "failed"
    assert private_detail not in output



def test_smoke_cli_rejects_unsupported_extension(monkeypatch, tmp_path):
    sample = tmp_path / "sample.txt"
    sample.write_bytes(b"not an image")
    monkeypatch.setattr(
        "sys.argv",
        ["smoke_test_models", "ocr", "--language", "en", "--file", str(sample)],
    )

    try:
        smoke_test_models.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("Expected argparse to reject an unsupported extension")


def test_smoke_cli_rejects_oversized_ocr_file(monkeypatch, tmp_path):
    sample = tmp_path / "large.png"
    sample.write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    monkeypatch.setattr(
        "sys.argv",
        ["smoke_test_models", "ocr", "--language", "en", "--file", str(sample)],
    )

    try:
        smoke_test_models.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("Expected argparse to reject an oversized image")
