import pytest

from backend.app.services.evaluation import compare_transcripts, normalize_text, tokenize


def test_arabic_diacritics_do_not_change_tokens():
    assert tokenize("الرَّحْمَٰنُ") == tokenize("الرحمن")


def test_exact_match_scores_one_hundred():
    result = compare_transcripts("The cell produces energy.", "The cell produces energy.")
    assert result["score"] == 100.0
    assert result["missing"] == []
    assert result["different"] == []
    assert result["error_categories"] == []


def test_missing_word_is_reported():
    result = compare_transcripts("Plants need water and light", "Plants need light")
    assert "water" in result["missing"]
    assert result["score"] < 100
    assert any(item["type"] == "omission" for item in result["error_categories"])


def test_replaced_word_is_reported_as_different():
    result = compare_transcripts("La cellule contient un noyau", "La cellule contient un cytoplasme")
    assert {"expected": "noyau", "spoken": "cytoplasme"} in result["different"]
    assert any(item["type"] == "terminology_change" for item in result["error_categories"])


@pytest.mark.parametrize(
    ("reference", "transcript"),
    [
        ("Plants do not need water", "Plants need water"),
        ("La température est 20 °C", "La température est 30 °C"),
        ("النبات يحتاج ٣٠٪ ماء", "النبات يحتاج ٤٠٪ ماء"),
    ],
)
def test_negation_or_numeric_change_is_critical(reference, transcript):
    result = compare_transcripts(reference, transcript)
    assert any(item["severity"] == "critical" for item in result["error_categories"])
    assert result["error_summary"]["critical"] >= 1


def test_unexpected_extra_word_is_reported():
    result = compare_transcripts("Plants need water", "Plants really need water")
    assert "really" in result["inserted"]
    assert any(item["type"] == "extra_words" for item in result["error_categories"])


def test_empty_reference_is_rejected():
    with pytest.raises(ValueError):
        compare_transcripts("   ", "some words")


def test_empty_transcript_is_rejected_instead_of_scored_as_zero():
    with pytest.raises(ValueError, match="Transcript must contain at least one word"):
        compare_transcripts("The cell produces energy", "   ")


def test_score_is_explicitly_a_literal_match_rate_not_correctness():
    result = compare_transcripts("La cellule contient un noyau", "La cellule contient un cytoplasme")

    assert result["score_type"] == "literal_token_match_rate"
    assert result["requires_manual_review"] is True
    assert "not a measure of understanding" in result["score_explanation"]


def test_exact_match_does_not_require_terminology_review():
    result = compare_transcripts("Plants need water", "Plants need water")

    assert result["score"] == 100.0
    assert result["requires_manual_review"] is False


def test_close_word_change_is_flagged_as_spelling_review_not_auto_corrected():
    result = compare_transcripts(
        "Photosynthesis produces glucose",
        "Photosyntesis produces glucose",
    )

    assert {"expected": "photosynthesis", "spoken": "photosyntesis"} in result["different"]
    assert any(item["type"] == "spelling_review" for item in result["error_categories"])
    assert result["spelling_review_count"] == 1
    assert result["score"] < 100.0


def test_different_scientific_term_is_not_misclassified_as_typo():
    result = compare_transcripts(
        "La cellule contient un noyau",
        "La cellule contient un cytoplasme",
    )

    assert any(item["type"] == "terminology_change" for item in result["error_categories"])
    assert result["spelling_review_count"] == 0


def test_numeric_or_negation_change_is_never_a_spelling_review():
    result = compare_transcripts("Plants do not need water", "Plants need water")

    assert any(item["type"] == "critical_fact_mismatch" for item in result["error_categories"])
    assert result["spelling_review_count"] == 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("La température est de 20 °C.", ["la", "température", "est", "de", "20°c"]),
        ("The speed is 12 km/h.", ["the", "speed", "is", "12km/h"]),
        ("La surface est 5 cm².", ["la", "surface", "est", "5cm2"]),
        ("The date is 2026-12-23.", ["the", "date", "is", "2026-12-23"]),
        ("النسبة ٣٠٪", ["النسبة", "٣٠٪"]),
    ],
)
def test_tokenize_keeps_scientific_values_with_units_and_dates_together(text, expected):
    assert tokenize(text) == expected


@pytest.mark.parametrize(
    ("reference", "transcript", "expected", "spoken"),
    [
        ("La température est 20 °C.", "La température est 30 °C.", "20°c", "30°c"),
        ("The speed is 10 km/h.", "The speed is 12 km/h.", "10km/h", "12km/h"),
        ("La surface est 5 cm².", "La surface est 6 cm².", "5cm2", "6cm2"),
        ("The date is 2026-12-23.", "The date is 2026-12-24.", "2026-12-23", "2026-12-24"),
    ],
)
def test_changed_scientific_value_is_one_critical_difference(reference, transcript, expected, spoken):
    result = compare_transcripts(reference, transcript)
    assert {"expected": expected, "spoken": spoken} in result["different"]
    assert any(item["type"] == "critical_fact_mismatch" for item in result["error_categories"])
    assert result["error_summary"]["critical"] >= 1


def test_numeric_tokenizer_does_not_absorb_the_start_of_an_ordinary_word():
    assert tokenize("The lesson lasts 20 minutes and 20 paragraphs.") == [
        "the", "lesson", "lasts", "20", "minutes", "and", "20", "paragraphs"
    ]


def test_unit_spacing_is_normalized_without_changing_the_value():
    assert tokenize("The temperature is 20°C.") == tokenize("The temperature is 20 °C.")
    assert tokenize("The speed is 12km/h.") == tokenize("The speed is 12 km/h.")


@pytest.mark.parametrize(
    ("reference", "transcript"),
    [
        ("La cellule n'est pas active.", "La cellule est pas active."),
        ("Les plantes n'ont pas besoin de lumière.", "Les plantes ont pas besoin de lumière."),
    ],
)
def test_french_elided_negation_is_preserved_as_a_critical_marker(reference, transcript):
    result = compare_transcripts(reference, transcript)
    assert "ne" in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == "ne"
        for item in result["error_categories"]
    )

@pytest.mark.parametrize(
    ("reference", "transcript"),
    [
        ("Plants don't need water.", "Plants do need water."),
        ("The cell cannot divide.", "The cell can divide."),
        ("Bacteria aren't plants.", "Bacteria are plants."),
        ("The process didn't occur.", "The process did occur."),
    ],
)
def test_english_contracted_negation_remains_critical(reference, transcript):
    result = compare_transcripts(reference, transcript)
    assert "not" in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == "not"
        for item in result["error_categories"]
    )
    assert result["spelling_review_count"] == 0


@pytest.mark.parametrize(
    ("reference", "transcript", "marker"),
    [
        ("النبات لا يحتاج الماء", "النبات يحتاج الماء", "لا"),
        ("لم تمتص الخلايا الماء", "تمتص الخلايا الماء", "لم"),
        ("لن تنمو البذرة", "تنمو البذرة", "لن"),
        ("هذا الكائن ليس نباتا", "هذا الكائن نباتا", "ليس"),
        ("هذه الخلية ليست نشطة", "هذه الخلية نشطة", "ليست"),
        ("لست بحاجة إلى الضوء", "بحاجة إلى الضوء", "لست"),
    ],
)
def test_arabic_negation_remains_critical_when_omitted(reference, transcript, marker):
    result = compare_transcripts(reference, transcript)
    assert marker in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == marker
        for item in result["error_categories"]
    )
    assert result["spelling_review_count"] == 0


def test_english_negative_contraction_and_expanded_form_tokenize_equally():
    assert tokenize("Plants don't need water.") == tokenize("Plants do not need water.")
    assert tokenize("Plants don’t need water.") == tokenize("Plants do not need water.")
    assert tokenize("The cell cannot divide.") == tokenize("The cell can not divide.")



@pytest.mark.parametrize(
    ("reference", "transcript"),
    [
        ("L'eau n'existe pas dans ce milieu.", "L'eau existe pas dans ce milieu."),
        ("Il n'aurait pas besoin de lumière.", "Il aurait pas besoin de lumière."),
        ("La réaction n'ira pas plus loin.", "La réaction ira pas plus loin."),
    ],
)
def test_french_elided_negation_is_preserved_before_unlisted_verb_forms(reference, transcript):
    result = compare_transcripts(reference, transcript)
    assert "ne" in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == "ne"
        for item in result["error_categories"]
    )


def test_french_nimporte_expression_is_not_misread_as_negation():
    assert "ne" not in tokenize("N'importe quelle cellule peut être observée.")

def test_arabic_ma_negation_is_flagged_when_omitted():
    result = compare_transcripts(
        "ما تحتاج الخلية إلى الضوء",
        "تحتاج الخلية إلى الضوء",
    )

    assert "ما" in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == "ما"
        for item in result["error_categories"]
    )

def test_french_non_negation_is_flagged_when_omitted():
    result = compare_transcripts(
        "Cette solution est non saturée",
        "Cette solution est saturée",
    )

    assert "non" in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == "non"
        for item in result["error_categories"]
    )

@pytest.mark.parametrize(
    ("reference", "transcript", "marker"),
    [
        ("La cellule ne contient ni eau ni sel.", "La cellule ne contient eau ni sel.", "ni"),
        ("The cell needs neither oxygen nor light.", "The cell needs neither oxygen light.", "nor"),
    ],
)
def test_correlative_negation_markers_are_critical_when_omitted(reference, transcript, marker):
    result = compare_transcripts(reference, transcript)

    assert marker in result["missing"]
    assert any(
        item["type"] == "critical_fact_mismatch" and item["expected"] == marker
        for item in result["error_categories"]
    )
