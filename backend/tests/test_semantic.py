import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

from backend.app.services import semantic
from backend.app.services.semantic import (
    assess_semantic_similarity,
    extract_critical_markers,
)


class FakeModel:
    def __init__(self, similarity=0.8):
        self.similarity = similarity

    def encode(self, texts, normalize_embeddings, convert_to_numpy):
        assert normalize_embeddings is True
        assert convert_to_numpy is True
        # Deterministic stand-in: tests the safety contract, not model quality.
        return [[1.0, 0.0], [self.similarity, (1 - self.similarity**2) ** 0.5]]


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("Plants do not need 5 kg of salt.", "en", {"not", "5kg"}),
        ("Les plantes ne sont pas à 20 °C.", "fr", {"ne", "pas", "20°c"}),
        ("لا تحتاج النباتات إلى ٣٠٪ من الماء", "ar", {"لا", "30%"}),
    ],
)
def test_extracts_negation_and_numeric_markers(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("Plants don't need water.", "en", {"not"}),
        ("Plants don’t need water.", "en", {"not"}),
        ("The result isn't correct.", "en", {"not"}),
        ("La plante n'est pas verte.", "fr", {"ne", "pas"}),
        ("La cellule n’a aucun noyau.", "fr", {"ne", "aucun"}),
        ("النباتات ليسوا بحاجة إلى الماء", "ar", {"ليسوا"}),
    ],
)
def test_extracts_common_contracted_and_inflected_negations(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))


def test_english_cannot_and_cant_share_the_same_negation_marker():
    contracted = semantic.extract_critical_marker_counts("Plants can't need water.", "en")
    expanded = semantic.extract_critical_marker_counts("Plants cannot need water.", "en")
    assert contracted == expanded


def test_unsupported_language_is_rejected():
    with pytest.raises(ValueError):
        extract_critical_markers("Hello", "es")


def test_high_similarity_is_only_a_possible_paraphrase_for_human_review(monkeypatch):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.8))
    result = assess_semantic_similarity(
        "Plants absorb water.", "Vegetation takes in water.", "en"
    )
    assert result["similarity"] == 0.8
    assert result["is_correct"] is None
    assert result["critical_markers_match"] is True
    assert result["requires_manual_review"] is True
    assert result["review_recommendation"] == "possible_paraphrase_review"
    assert "advisory only" in result["notice"]


@pytest.mark.parametrize(
    ("reference", "transcript", "language"),
    [
        ("Plants do not need 5 kg.", "Plants need 6 kg.", "en"),
        ("La température est 20 °C.", "La température est 30 °C.", "fr"),
        ("لا تحتاج النبتة ٣٠٪", "تحتاج النبتة ٤٠٪", "ar"),
    ],
)
def test_changed_negation_or_number_overrides_similarity_and_requires_review(
    monkeypatch, reference, transcript, language
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(reference, transcript, language)
    assert result["similarity"] == 0.99
    assert result["critical_markers_match"] is False
    assert result["requires_manual_review"] is True
    assert result["review_recommendation"] == "critical_fact_review"
    assert result["is_correct"] is None
    assert result["missing_critical_markers"]
    assert result["unexpected_critical_markers"]


@pytest.mark.parametrize(
    ("similarity", "expected"),
    [
        (0.7, "wording_review"),
        (0.3, "low_similarity_review"),
    ],
)
def test_moderate_and_low_similarity_are_never_automatically_accepted(
    monkeypatch, similarity, expected
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(similarity))
    result = assess_semantic_similarity("Plants absorb water.", "Plants use light.", "en")
    assert result["review_recommendation"] == expected
    assert result["requires_manual_review"] is True
    assert result["is_correct"] is None


def test_empty_transcript_is_rejected():
    with pytest.raises(ValueError):
        assess_semantic_similarity("Reference text", " ", "en")


def test_arabic_and_western_digits_are_equivalent_for_numeric_markers():
    arabic = extract_critical_markers("النسبة ٣٠٪ والحرارة ٢٠ °C", "ar")
    western = extract_critical_markers("النسبة 30% والحرارة 20 °C", "ar")
    assert arabic == western



def test_semantic_api_exposes_explainable_review_recommendation(monkeypatch):
    import backend.app.api.semantic as semantic_api

    monkeypatch.setattr(
        semantic_api,
        "assess_semantic_similarity",
        lambda reference, transcript, language: {
            "similarity": 0.82,
            "review_dimensions": [
                {"dimension": "negations", "matches": True, "missing": [], "unexpected": []},
                {"dimension": "scientific_terms", "matches": True, "missing": [], "unexpected": []},
                {"dimension": "numeric_facts", "matches": False, "missing": ["5kg"], "unexpected": ["6kg"]},
            ],
            "critical_markers_match": False,
            "missing_critical_markers": [],
            "unexpected_critical_markers": [],
            "requires_manual_review": True,
            "review_recommendation": "critical_fact_review",
            "review_explanation": "A numeric fact differs; check the original lesson.",
            "is_correct": None,
            "notice": "Similarity is advisory only.",
        },
    )
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "Plants absorb water.",
            "transcript": "Vegetation takes in water.",
            "language": "en",
        },
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["review_recommendation"] == "critical_fact_review"
    dimensions = {item["dimension"]: item for item in result["review_dimensions"]}
    assert dimensions["numeric_facts"]["missing"] == ["5kg"]
    assert dimensions["numeric_facts"]["unexpected"] == ["6kg"]
    assert result["review_explanation"]
    assert result["is_correct"] is None
    assert result["requires_manual_review"] is True


def test_semantic_api_rejects_unsupported_language():
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "Texte de référence",
            "transcript": "Texte récité",
            "language": "es",
        },
    )
    assert response.status_code == 422


def test_semantic_api_reports_missing_optional_model(monkeypatch):
    import backend.app.api.semantic as semantic_api

    def unavailable(*args):
        raise RuntimeError("Semantic model is not installed.")

    monkeypatch.setattr(semantic_api, "assess_semantic_similarity", unavailable)
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "Reference text",
            "transcript": "Spoken text",
            "language": "en",
        },
    )
    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]



def test_repeated_numeric_fact_cannot_disappear_undetected(monkeypatch):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(
        "The values are 20 °C and 20 °C.",
        "The value is 20 °C.",
        "en",
    )
    assert result["critical_markers_match"] is False
    assert result["missing_critical_markers"].count("20°c") == 1
    assert result["review_recommendation"] == "critical_fact_review"
    assert result["is_correct"] is None


def test_repeated_negation_marker_is_counted(monkeypatch):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(
        "No plant needs no water.",
        "No plant needs water.",
        "en",
    )
    assert result["critical_markers_match"] is False
    assert result["missing_critical_markers"] == ["no"]
    assert result["review_recommendation"] == "critical_fact_review"



@pytest.mark.parametrize(
    ("reference", "transcript", "language", "expected_missing"),
    [
        ("The exam is on 2026-12-23.", "The exam is on 2026-12-24.", "en", "date:2026-12-23"),
        ("La date est 23/12/2026.", "La date est 24/12/2026.", "fr", "date:23-12-2026"),
        ("موعد الاختبار ٢٣/١٢/٢٠٢٦", "موعد الاختبار ٢٤/١٢/٢٠٢٦", "ar", "date:23-12-2026"),
    ],
)
def test_changed_numeric_dates_are_critical(monkeypatch, reference, transcript, language, expected_missing):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(reference, transcript, language)
    assert result["critical_markers_match"] is False
    assert expected_missing in result["missing_critical_markers"]
    assert result["review_recommendation"] == "critical_fact_review"


@pytest.mark.parametrize(
    ("reference", "transcript", "language", "expected_missing"),
    [
        ("The speed is 10 km/h.", "The speed is 12 km/h.", "en", "10km/h"),
        ("La surface est 5 cm².", "La surface est 6 cm².", "fr", "5cm2"),
        ("الطاقة ٣٠ kJ", "الطاقة ٤٠ kJ", "ar", "30kj"),
    ],
)
def test_changed_scientific_units_are_critical(monkeypatch, reference, transcript, language, expected_missing):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(reference, transcript, language)
    assert result["critical_markers_match"] is False
    assert expected_missing in result["missing_critical_markers"]
    assert result["review_recommendation"] == "critical_fact_review"


def test_equivalent_arabic_and_western_digit_dates_match():
    arabic = semantic.extract_critical_marker_counts("التاريخ ٢٣/١٢/٢٠٢٦", "ar")
    western = semantic.extract_critical_marker_counts("التاريخ 23/12/2026", "ar")
    assert arabic == western


@pytest.mark.parametrize(
    ("reference", "transcript", "language", "expected_term", "unexpected_term"),
    [
        ("La photosynthèse produit du glucose.", "La fermentation produit du glucose.", "fr", "term:photosynthesis", "term:fermentation"),
        ("The nucleus is inside the cell.", "The cytoplasm is inside the cell.", "en", "term:nucleus", "term:cytoplasm"),
        ("التركيب الضوئي يحتاج إلى الضوء", "التخمر يحتاج إلى الضوء", "ar", "term:photosynthesis", "term:fermentation"),
    ],
)
def test_scientific_term_substitution_requires_critical_review(
    monkeypatch, reference, transcript, language, expected_term, unexpected_term
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(reference, transcript, language)

    assert result["critical_markers_match"] is False
    assert expected_term in result["missing_critical_markers"]
    assert unexpected_term in result["unexpected_critical_markers"]
    assert result["review_recommendation"] == "critical_fact_review"
    assert result["is_correct"] is None


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("التركيب الضوئي والتنفس الخلوي", "ar", {"term:photosynthesis", "term:cellular_respiration"}),
        ("La cellule contient un noyau.", "fr", {"term:cell", "term:nucleus"}),
        ("Chlorophyll helps photosynthesis.", "en", {"term:chlorophyll", "term:photosynthesis"}),
    ],
)
def test_scientific_term_lexicon_detects_known_school_terms(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))



def test_semantic_result_groups_differences_by_review_dimension(monkeypatch):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(
        "Plants do not need 5 kg. The nucleus is important.",
        "Plants need 6 kg. The cytoplasm is important.",
        "en",
    )
    dimensions = {item["dimension"]: item for item in result["review_dimensions"]}
    assert dimensions["negations"]["matches"] is False
    assert dimensions["negations"]["missing"] == ["not"]
    assert dimensions["numeric_facts"]["matches"] is False
    assert "5kg" in dimensions["numeric_facts"]["missing"]
    assert "6kg" in dimensions["numeric_facts"]["unexpected"]
    assert dimensions["scientific_terms"]["matches"] is False
    assert "term:nucleus" in dimensions["scientific_terms"]["missing"]
    assert "term:cytoplasm" in dimensions["scientific_terms"]["unexpected"]


def test_review_dimensions_mark_matching_categories_clearly(monkeypatch):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.9))
    result = assess_semantic_similarity(
        "La cellule contient 20 °C.",
        "La cellule contient 20 °C.",
        "fr",
    )
    dimensions = {item["dimension"]: item for item in result["review_dimensions"]}
    assert set(dimensions) == {"negations", "scientific_terms", "numeric_facts"}
    assert all(item["matches"] for item in dimensions.values())
    assert all(item["missing"] == [] and item["unexpected"] == [] for item in dimensions.values())


@pytest.mark.parametrize(
    ("reference", "transcript", "language", "expected_missing", "expected_unexpected"),
    [
        (
            "La membrane plasmique contrôle les échanges.",
            "La paroi cellulaire contrôle les échanges.",
            "fr",
            "term:membrane",
            "term:cell_wall",
        ),
        (
            "Aerobic respiration releases energy.",
            "Anaerobic respiration releases energy.",
            "en",
            "term:aerobic_respiration",
            "term:anaerobic_respiration",
        ),
        (
            "يحدث التخمر اللبني في بعض الخلايا.",
            "يحدث التخمر الكحولي في بعض الخلايا.",
            "ar",
            "term:lactic_fermentation",
            "term:alcoholic_fermentation",
        ),
    ],
)
def test_related_but_distinct_science_terms_are_not_treated_as_synonyms(
    monkeypatch, reference, transcript, language, expected_missing, expected_unexpected
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(reference, transcript, language)

    assert result["critical_markers_match"] is False
    assert expected_missing in result["missing_critical_markers"]
    assert expected_unexpected in result["unexpected_critical_markers"]
    assert result["review_recommendation"] == "critical_fact_review"
    assert result["is_correct"] is None


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        (
            "الغشاء البلازمي والجدار الخلوي والفجوة والريبوسوم",
            "ar",
            {"term:membrane", "term:cell_wall", "term:vacuole", "term:ribosome"},
        ),
        (
            "La levure réalise une fermentation lactique ou alcoolique.",
            "fr",
            {"term:yeast", "term:lactic_fermentation", "term:alcoholic_fermentation"},
        ),
        (
            "Bacteria use diffusion and osmosis across the cell membrane.",
            "en",
            {"term:bacteria", "term:diffusion", "term:osmosis", "term:membrane"},
        ),
    ],
)
def test_expanded_multilingual_science_vocabulary_is_detected(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))


@pytest.mark.parametrize(
    ("text", "language", "plain_number"),
    [
        ("The lesson lasts 12 minutes and 20 seconds.", "en", "12"),
        ("La séance dure 15 minutes et 30 secondes.", "fr", "15"),
        ("The exercise has 20 paragraphs and 5 pages.", "en", "20"),
    ],
)
def test_number_followed_by_ordinary_word_is_not_misread_as_a_unit(
    text, language, plain_number
):
    markers = semantic.extract_critical_marker_counts(text, language)
    assert plain_number in markers
    assert not any(marker.endswith(("m", "s", "p")) and marker[:-1].isdigit() for marker in markers)



@pytest.mark.parametrize(
    ("text", "language", "concept"),
    [
        ("La membrane plasmique protège la cellule.", "fr", "term:membrane"),
        ("The plasma membrane surrounds the cell.", "en", "term:membrane"),
        ("الغشاء البلازمي يحمي الخلية", "ar", "term:membrane"),
    ],
)
def test_overlapping_science_aliases_are_counted_once_per_mention(text, language, concept):
    markers = semantic.extract_scientific_term_counts(text, language)
    assert markers[concept] == 1



@pytest.mark.parametrize(
    ("text", "language", "concept", "expected_count"),
    [
        ("The plasma membrane surrounds the cell; the membrane protects it.", "en", "term:membrane", 2),
        ("La membrane plasmique et la membrane cellulaire.", "fr", "term:membrane", 2),
        ("الغشاء البلازمي والغشاء الخلوي", "ar", "term:membrane", 2),
    ],
)
def test_overlapping_alias_matcher_preserves_repeated_mentions(
    text, language, concept, expected_count
):
    markers = semantic.extract_scientific_term_counts(text, language)
    assert markers[concept] == expected_count


@pytest.mark.parametrize("failure", [ValueError("bad model cache"), OSError("offline")])
def test_model_initialization_failures_become_safe_runtime_errors(monkeypatch, failure):
    def fail_loading():
        raise failure

    monkeypatch.setattr(semantic, "_load_model", fail_loading)
    with pytest.raises(RuntimeError, match="Semantic model could not be initialized"):
        assess_semantic_similarity(
            "Plants absorb water.", "Plants take in water.", "en"
        )


def test_model_inference_failure_becomes_safe_runtime_error(monkeypatch):
    class BrokenModel:
        def encode(self, *args, **kwargs):
            raise ValueError("private runtime detail")

    monkeypatch.setattr(semantic, "_load_model", lambda: BrokenModel())
    with pytest.raises(RuntimeError, match="Semantic model could not be initialized") as error:
        assess_semantic_similarity(
            "Plants absorb water.", "Plants take in water.", "en"
        )
    assert "private runtime detail" not in str(error.value)


def test_semantic_api_returns_503_for_model_runtime_failure(monkeypatch):
    import backend.app.api.semantic as semantic_api

    def failed_inference(*args):
        raise RuntimeError(
            "Semantic model could not be initialized or inference failed. "
            "Verify the model files, runtime, and available memory."
        )

    monkeypatch.setattr(semantic_api, "assess_semantic_similarity", failed_inference)
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "Reference text",
            "transcript": "Spoken text",
            "language": "en",
        },
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Semantic model is unavailable or failed during inference."


@pytest.mark.parametrize(
    "embeddings",
    [
        [[1.0, 0.0]],
        [[1.0, 0.0], [0.5]],
        [[], []],
        [[float("nan"), 0.0], [1.0, 0.0]],
        [[float("inf"), 0.0], [1.0, 0.0]],
        [[1.0, 0.0], [float("nan"), 0.0]],
    ],
)
def test_invalid_semantic_embeddings_fail_safely(monkeypatch, embeddings):
    class InvalidEmbeddingModel:
        def encode(self, *args, **kwargs):
            return embeddings

    monkeypatch.setattr(semantic, "_load_model", lambda: InvalidEmbeddingModel())
    with pytest.raises(RuntimeError, match="Semantic model could not be initialized"):
        assess_semantic_similarity(
            "Plants absorb water.", "Plants take in water.", "en"
        )


def test_semantic_embedding_shape_is_not_silently_truncated(monkeypatch):
    class UnequalEmbeddingModel:
        def encode(self, *args, **kwargs):
            return [[1.0, 0.0, 0.5], [1.0, 0.0]]

    monkeypatch.setattr(semantic, "_load_model", lambda: UnequalEmbeddingModel())
    with pytest.raises(RuntimeError, match="Semantic model could not be initialized"):
        assess_semantic_similarity(
            "Plants absorb water.", "Plants take in water.", "en"
        )


def test_cosine_similarity_is_invariant_to_embedding_magnitude(monkeypatch):
    class ScaledModel:
        def encode(self, *args, **kwargs):
            return [[10.0, 0.0], [3.0, 4.0]]

    monkeypatch.setattr(semantic, "_load_model", lambda: ScaledModel())
    result = assess_semantic_similarity(
        "Plants absorb water.", "Plants take in water.", "en"
    )
    assert result["similarity"] == 0.6


@pytest.mark.parametrize(
    "embeddings",
    [
        [[0.0, 0.0], [1.0, 0.0]],
        [[1.0, 0.0], [0.0, 0.0]],
    ],
)
def test_zero_length_semantic_embeddings_fail_safely(monkeypatch, embeddings):
    class ZeroVectorModel:
        def encode(self, *args, **kwargs):
            return embeddings

    monkeypatch.setattr(semantic, "_load_model", lambda: ZeroVectorModel())
    with pytest.raises(RuntimeError, match="Semantic model could not be initialized"):
        assess_semantic_similarity(
            "Plants absorb water.", "Plants take in water.", "en"
        )

def test_semantic_api_hides_unexpected_runtime_error_details(monkeypatch):
    import backend.app.api.semantic as semantic_api

    monkeypatch.setattr(
        semantic_api,
        "assess_semantic_similarity",
        lambda *_args: (_ for _ in ()).throw(
            RuntimeError("private embedding trace and /home/student/model-cache")
        ),
    )
    response = TestClient(app).post(
        "/api/v1/practice/semantic-check",
        json={
            "reference_text": "Reference text",
            "transcript": "Spoken text",
            "language": "en",
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Semantic model is unavailable or failed during inference."
    assert "private embedding trace" not in response.text
    assert "/home/student/model-cache" not in response.text

@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("Cette solution est non saturée.", "fr", {"non"}),
        ("La cellule ne contient ni eau ni sel.", "fr", {"ni"}),
        ("The cell needs neither oxygen nor light.", "en", {"nor"}),
        ("ما تحتاج الخلية إلى الضوء", "ar", {"ما"}),
    ],
)
def test_semantic_guard_extracts_correlative_and_additional_negation_markers(text, language, expected):
    assert expected.issubset(extract_critical_markers(text, language))

@pytest.mark.parametrize(
    ("reference", "transcript", "language", "marker"),
    [
        ("Cette solution est non saturée.", "Cette solution est saturée.", "fr", "non"),
        (
            "La cellule ne contient ni eau ni sel.",
            "La cellule ne contient eau ni sel.",
            "fr",
            "ni",
        ),
        (
            "The cell needs neither oxygen nor light.",
            "The cell needs neither oxygen light.",
            "en",
            "nor",
        ),
        ("ما تحتاج الخلية إلى الضوء", "تحتاج الخلية إلى الضوء", "ar", "ما"),
    ],
)
def test_new_negation_markers_force_semantic_critical_review(
    monkeypatch, reference, transcript, language, marker
):
    monkeypatch.setattr(semantic, "_load_model", lambda: FakeModel(0.99))
    result = assess_semantic_similarity(reference, transcript, language)

    assert marker in result["missing_critical_markers"]
    assert result["critical_markers_match"] is False
    assert result["review_recommendation"] == "critical_fact_review"
    assert result["requires_manual_review"] is True
    assert result["is_correct"] is None
