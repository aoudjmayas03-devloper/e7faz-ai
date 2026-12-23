import pytest

from backend.app.services import semantic
from backend.app.services.semantic import (
    assess_semantic_similarity,
    extract_critical_markers,
)


class FakeModel:
    def encode(self, texts, normalize_embeddings, convert_to_numpy):
        assert normalize_embeddings is True
        assert convert_to_numpy is True
        # Deterministic stand-in: tests the safety contract, not model quality.
        return [[1.0, 0.0], [0.8, 0.6]]


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("Plants do not need 5 kg of salt.", "en", {"not", "5kg"}),
        ("Les plantes ne sont pas à 20 °C.", "fr", {"ne", "pas", "20°c"}),
        ("لا تحتاج النباتات إلى ٣٠٪ من الماء", "ar", {"لا", "٣٠٪"}),
    ],
)
def test_extracts_negation_and_numeric_markers(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))


def test_unsupported_language_is_rejected():
    with pytest.raises(ValueError):
        extract_critical_markers("Hello", "es")


def test_semantic_similarity_is_advisory_and_never_sets_correctness(monkeypatch):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel())
    result = assess_semantic_similarity(
        "Plants absorb water.", "Vegetation takes in water.", "en"
    )
    assert result["similarity"] == 0.8
    assert result["is_correct"] is None
    assert result["critical_markers_match"] is True
    assert "advisory only" in result["notice"]


@pytest.mark.parametrize(
    ("reference", "transcript", "language"),
    [
        ("Plants do not need 5 kg.", "Plants need 6 kg.", "en"),
        ("La température est 20 °C.", "La température est 30 °C.", "fr"),
        ("لا تحتاج النبتة ٣٠٪", "تحتاج النبتة ٤٠٪", "ar"),
    ],
)
def test_changed_negation_or_number_requires_manual_review(
    monkeypatch, reference, transcript, language
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel())
    result = assess_semantic_similarity(reference, transcript, language)
    assert result["critical_markers_match"] is False
    assert result["requires_manual_review"] is True
    assert result["is_correct"] is None
    assert result["missing_critical_markers"]
    assert result["unexpected_critical_markers"]


def test_empty_transcript_is_rejected():
    with pytest.raises(ValueError):
        assess_semantic_similarity("Reference text", " ", "en")


def test_arabic_and_western_digits_are_equivalent_for_numeric_markers():
    arabic = extract_critical_markers("النسبة ٣٠٪ والحرارة ٢٠ °C", "ar")
    western = extract_critical_markers("النسبة 30% والحرارة 20 °C", "ar")
    assert arabic == western
