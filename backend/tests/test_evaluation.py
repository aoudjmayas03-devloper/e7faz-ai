import pytest

from backend.app.services.evaluation import compare_transcripts, normalize_text, tokenize


def test_arabic_diacritics_do_not_change_tokens():
    assert tokenize("الرَّحْمَٰنُ") == tokenize("الرحمن")


def test_exact_match_scores_one_hundred():
    result = compare_transcripts("The cell produces energy.", "The cell produces energy.")
    assert result["score"] == 100.0
    assert result["missing"] == []
    assert result["different"] == []


def test_missing_word_is_reported():
    result = compare_transcripts("Plants need water and light", "Plants need light")
    assert "water" in result["missing"]
    assert result["score"] < 100


def test_replaced_word_is_reported_as_different():
    result = compare_transcripts("La cellule contient un noyau", "La cellule contient un cytoplasme")
    assert {"expected": "noyau", "spoken": "cytoplasme"} in result["different"]


def test_empty_reference_is_rejected():
    with pytest.raises(ValueError):
        compare_transcripts("   ", "some words")
