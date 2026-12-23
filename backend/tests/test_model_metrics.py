import pytest

from backend.scripts.evaluate_dataset import edit_distance, evaluate_rows


def test_edit_distance_handles_word_and_character_sequences():
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance(["la", "cellule"], ["la", "plante"]) == 1


def test_evaluation_reports_metrics_separately_by_task_and_language():
    rows = [
        {
            "sample_id": "ocr-fr-01",
            "task": "printed_ocr",
            "language": "fr",
            "reference": "La cellule contient 20 °C.",
            "prediction": "La cellule contient 20 °C.",
        },
        {
            "sample_id": "asr-en-01",
            "task": "recitation_asr",
            "language": "en",
            "reference": "Plants do not need 5 kg.",
            "prediction": "Plants need 6 kg.",
        },
    ]

    report = evaluate_rows(rows)

    assert report["printed_ocr:fr"]["wer"] == 0
    assert report["printed_ocr:fr"]["cer"] == 0
    assert report["recitation_asr:en"]["critical_marker_mismatch_samples"] == 1
    assert report["recitation_asr:en"]["sample_count"] == 1
    assert "reference" not in report["recitation_asr:en"]


def test_evaluation_counts_blank_predictions_as_failures():
    report = evaluate_rows([
        {
            "sample_id": "ocr-ar-01",
            "task": "printed_ocr",
            "language": "ar",
            "reference": "النبات يحتاج إلى الماء",
            "prediction": "",
        }
    ])

    result = report["printed_ocr:ar"]
    assert result["failed_samples"] == 1
    assert result["wer"] == 1
    assert result["cer"] == 1


@pytest.mark.parametrize(
    "row",
    [
        {"sample_id": "", "task": "printed_ocr", "language": "en", "reference": "text", "prediction": "text"},
        {"sample_id": "bad-task", "task": "other", "language": "en", "reference": "text", "prediction": "text"},
        {"sample_id": "bad-language", "task": "printed_ocr", "language": "es", "reference": "text", "prediction": "text"},
        {"sample_id": "empty-reference", "task": "printed_ocr", "language": "en", "reference": " ", "prediction": "text"},
    ],
)
def test_evaluation_rejects_invalid_rows(row):
    with pytest.raises(ValueError):
        evaluate_rows([row])


def test_evaluation_rejects_duplicate_sample_ids():
    row = {
        "sample_id": "same-id",
        "task": "printed_ocr",
        "language": "en",
        "reference": "hello",
        "prediction": "hello",
    }
    with pytest.raises(ValueError, match="Duplicate sample_id"):
        evaluate_rows([row, row])
