import pytest

from backend.scripts.evaluate_dataset import evaluate_rows


def test_evaluate_rows_rejects_empty_dataset():
    with pytest.raises(ValueError, match="at least one sample"):
        evaluate_rows([])


def test_evaluate_rows_reports_metrics_by_task_and_language():
    report = evaluate_rows([
        {
            "sample_id": "sample-001",
            "task": "printed_ocr",
            "language": "fr",
            "reference": "La cellule contient un noyau.",
            "prediction": "La cellule contient un noyau.",
        }
    ])

    metrics = report["printed_ocr:fr"]
    assert metrics["sample_count"] == 1
    assert metrics["failed_samples"] == 0
    assert metrics["wer"] == 0.0
    assert metrics["cer"] == 0.0



def test_evaluate_rows_flags_critical_marker_changes_and_empty_output():
    report = evaluate_rows([
        {
            "sample_id": "sample-negation",
            "task": "recitation_asr",
            "language": "en",
            "reference": "Plants do not need 5 kg.",
            "prediction": "Plants need 6 kg.",
        },
        {
            "sample_id": "sample-empty",
            "task": "printed_ocr",
            "language": "fr",
            "reference": "La cellule contient un noyau.",
            "prediction": "",
        },
    ])

    speech = report["recitation_asr:en"]
    assert speech["critical_marker_mismatch_samples"] == 1
    assert speech["failed_samples"] == 0
    assert speech["wer"] > 0

    ocr = report["printed_ocr:fr"]
    assert ocr["failed_samples"] == 1
    assert ocr["critical_marker_mismatch_samples"] == 0
    assert ocr["wer"] == 1.0


def test_evaluate_rows_rejects_duplicate_sample_ids():
    row = {
        "sample_id": "duplicate",
        "task": "printed_ocr",
        "language": "ar",
        "reference": "نص مرجعي",
        "prediction": "نص مرجعي",
    }
    with pytest.raises(ValueError, match="Duplicate sample_id"):
        evaluate_rows([row, row])
