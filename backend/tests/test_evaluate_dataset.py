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
