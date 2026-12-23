import json

from backend.scripts import check_model_environment


def test_environment_report_does_not_claim_model_readiness(monkeypatch):
    monkeypatch.setattr(check_model_environment, "_present", lambda name: True)
    monkeypatch.setattr(check_model_environment, "_version", lambda name: "1.2.3")
    monkeypatch.setattr(check_model_environment, "which", lambda name: "/usr/bin/ffmpeg")

    report = check_model_environment.inspect_environment()

    assert all(
        engine["dependencies_detected"]
        for engine in report["engines"].values()
    )
    assert report["model_weights_checked"] is False
    assert report["model_initialization_tested"] is False
    assert report["inference_tested"] is False


def test_environment_report_identifies_missing_prerequisites(monkeypatch):
    monkeypatch.setattr(
        check_model_environment,
        "_present",
        lambda name: name == "sentence_transformers",
    )
    monkeypatch.setattr(check_model_environment, "_version", lambda name: None)
    monkeypatch.setattr(check_model_environment, "which", lambda name: None)

    report = check_model_environment.inspect_environment()

    assert report["engines"]["ocr"]["missing"] == ["paddle", "paddleocr"]
    assert report["engines"]["speech"]["missing"] == ["faster_whisper", "ffmpeg"]
    assert report["engines"]["semantic"]["dependencies_detected"] is True
    assert "model caches" in report["note"]


def test_environment_check_strict_mode_fails_when_optional_dependencies_missing(
    monkeypatch, capsys
):
    monkeypatch.setattr(
        "sys.argv", ["check_model_environment", "--strict"]
    )
    monkeypatch.setattr(
        check_model_environment,
        "inspect_environment",
        lambda: {
            "engines": {
                "ocr": {"dependencies_detected": False},
                "speech": {"dependencies_detected": True},
                "semantic": {"dependencies_detected": True},
            }
        },
    )

    assert check_model_environment.main() == 1
    output = json.loads(capsys.readouterr().out)
    assert output["engines"]["ocr"]["dependencies_detected"] is False


def test_environment_check_non_strict_mode_is_diagnostic_success(
    monkeypatch, capsys
):
    monkeypatch.setattr(
        "sys.argv", ["check_model_environment"]
    )
    monkeypatch.setattr(
        check_model_environment,
        "inspect_environment",
        lambda: {
            "engines": {
                "ocr": {"dependencies_detected": False},
                "speech": {"dependencies_detected": False},
                "semantic": {"dependencies_detected": False},
            }
        },
    )

    assert check_model_environment.main() == 0
    json.loads(capsys.readouterr().out)
