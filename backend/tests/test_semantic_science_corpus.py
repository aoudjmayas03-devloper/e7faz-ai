"""Small multilingual science corpus for meaning-critical fact safeguards.

These are deterministic contract tests, not a claim that the semantic model
understands every scientific paraphrase. A human must still review results.
"""
import pytest

from backend.app.services import semantic
from backend.app.services.semantic import assess_semantic_similarity, extract_critical_marker_counts


class FixedSimilarityModel:
    def encode(self, texts, normalize_embeddings, convert_to_numpy):
        assert normalize_embeddings and convert_to_numpy
        return [[1.0, 0.0], [0.9, (1 - 0.9**2) ** 0.5]]


# A change to any of these facts must block a possible-paraphrase recommendation.
SCIENCE_FACT_CASES = [
    ("La température est de 20 °C.", "La température est de 25 °C.", "fr"),
    ("The solution contains 5 g of salt.", "The solution contains 8 g of salt.", "en"),
    ("السرعة هي 10 km/h", "السرعة هي 12 km/h", "ar"),
    ("La surface est de 5 cm².", "La surface est de 6 cm².", "fr"),
    ("The reaction lasts 30 s.", "The reaction lasts 40 s.", "en"),
    ("النسبة هي ٣٠٪", "النسبة هي ٤٠٪", "ar"),
    ("Plants do not produce light.", "Plants produce light.", "en"),
    ("Les plantes ne produisent pas de lumière.", "Les plantes produisent de la lumière.", "fr"),
    ("النبات لا يحتاج إلى الضوء", "النبات يحتاج إلى الضوء", "ar"),
    ("The experiment date is 2026-12-23.", "The experiment date is 2026-12-24.", "en"),
]


@pytest.mark.parametrize("reference,transcript,language", SCIENCE_FACT_CASES)
def test_science_fact_changes_always_require_critical_review(
    monkeypatch, reference, transcript, language
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FixedSimilarityModel())
    result = assess_semantic_similarity(reference, transcript, language)

    assert result["critical_markers_match"] is False
    assert result["requires_manual_review"] is True
    assert result["review_recommendation"] == "critical_fact_review"
    assert result["is_correct"] is None


@pytest.mark.parametrize(
    "text,language,expected",
    [
        ("القيمة ٣٠٪ ودرجة الحرارة ٢٠ °C", "ar", {"30%", "20°c"}),
        ("La vitesse est 12 km/h et la durée 5 s", "fr", {"12km/h", "5s"}),
        ("The mass is 2 kg and area is 4 cm²", "en", {"2kg", "4cm2"}),
    ],
)
def test_science_corpus_extracts_expected_numbers_and_units(text, language, expected):
    markers = extract_critical_marker_counts(text, language)
    assert expected.issubset(markers)
