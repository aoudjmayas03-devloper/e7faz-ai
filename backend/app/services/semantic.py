"""Optional multilingual semantic similarity with critical-fact safeguards.

Similarity is advisory only: it must never independently mark a recitation correct.
"""
from __future__ import annotations

import re
from collections import Counter
import math
from functools import lru_cache
from typing import Any

from backend.app.services.evaluation import normalize_text, tokenize


_NEGATIONS = {
    "ar": {"لا", "لم", "لن", "ليس", "ليست", "ليسا", "ليسوا", "ما", "لست", "لسنا", "لستم", "غير", "بدون"},
    "fr": {"ne", "pas", "jamais", "aucun", "aucune", "sans", "non", "ni"},
    "en": {"no", "not", "never", "none", "without", "neither", "nor"},
}
_CONTRACTION_NEGATIONS = {
    "fr": re.compile(r"\bn['’](?:est|sont|a|ont|avait|avaient|étais|était|étaient)\b"),
    "en": re.compile(
        r"\b(?:cannot|can['’]t|don['’]t|doesn['’]t|didn['’]t|isn['’]t|aren['’]t|"
        r"wasn['’]t|weren['’]t|won['’]t|wouldn['’]t|shouldn['’]t|"
        r"couldn['’]t|mustn['’]t|haven['’]t|hasn['’]t|hadn['’]t)\b"
    ),
}
# Numeric dates are kept as one marker so changing a day/month/year is visible.
_NUMERIC_DATE = re.compile(
    r"(?<!\d)(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})(?!\d)"
)
_NUMBER_WITH_UNIT = re.compile(
    r"(?<![\w])[-+]?\d+(?:[.,]\d+)?(?:\s?(?:"
    # Keep longer unit symbols before single-letter units and require a
    # boundary after the suffix (so 12 minutes is not misread as 12 m).
    r"km/h|m/s|cm2|mm2|m2|°c|°f|kpa|mpa|pa|kg|mg|cm|mm|km|ml|"
    r"mol|khz|mhz|ghz|hz|kj|mj|kw|mw|kv|mv|ma|μm|µm|nm|"
    r"°|%|٪|n|j|w|v|a|g|l|m|s|k"
    r"))?(?![\w])",
    flags=re.IGNORECASE,
)
# A deliberately small starter vocabulary of meaning-critical school science terms.
# This is a review aid, not a complete scientific ontology or synonym engine.
_SCIENCE_TERMS = {
    "ar": {
        "cell": ("خلية",),
        "nucleus": ("نواة",),
        "cytoplasm": ("سيتوبلازم",),
        "mitochondrion": ("ميتوكندريا", "المتقدرات"),
        "chloroplast": ("بلاستيدة خضراء", "الصانعة الخضراء"),
        "chlorophyll": ("اليخضور", "كلوروفيل"),
        "photosynthesis": ("التركيب الضوئي", "البناء الضوئي"),
        "cellular_respiration": ("التنفس الخلوي",),
        "fermentation": ("التخمر",),
        "oxygen": ("الأكسجين", "اوكسجين"),
        "carbon_dioxide": ("ثاني أكسيد الكربون",),
        "glucose": ("الغلوكوز", "الجلوكوز"),
        "membrane": ("غشاء", "الغشاء البلازمي", "الغشاء الخلوي"),
        "cell_wall": ("جدار خلوي", "الجدار الخلوي"),
        "vacuole": ("فجوة", "فجوة عصارية"),
        "ribosome": ("ريبوسوم", "ريبوزوم"),
        "bacteria": ("بكتيريا",),
        "yeast": ("خميرة", "الخميرة"),
        "aerobic_respiration": ("التنفس الهوائي",),
        "anaerobic_respiration": ("التنفس اللاهوائي",),
        "lactic_fermentation": ("التخمر اللبني", "التخمّر اللبني"),
        "alcoholic_fermentation": ("التخمر الكحولي", "التخمّر الكحولي"),
        "diffusion": ("انتشار", "الانتشار"),
        "osmosis": ("تناضح", "الخاصية الاسموزية", "الخاصية الأسموزية"),
    },
    "fr": {
        "cell": ("cellule",),
        "nucleus": ("noyau",),
        "cytoplasm": ("cytoplasme",),
        "mitochondrion": ("mitochondrie",),
        "chloroplast": ("chloroplaste",),
        "chlorophyll": ("chlorophylle",),
        "photosynthesis": ("photosynthèse",),
        "cellular_respiration": ("respiration cellulaire",),
        "fermentation": ("fermentation",),
        "oxygen": ("oxygène",),
        "carbon_dioxide": ("dioxyde de carbone",),
        "glucose": ("glucose",),
        "membrane": ("membrane", "membrane plasmique"),
        "cell_wall": ("paroi cellulaire",),
        "vacuole": ("vacuole",),
        "ribosome": ("ribosome",),
        "bacteria": ("bactérie", "bactéries"),
        "yeast": ("levure",),
        "aerobic_respiration": ("respiration aérobie",),
        "anaerobic_respiration": ("respiration anaérobie",),
        "lactic_fermentation": ("fermentation lactique",),
        "alcoholic_fermentation": ("fermentation alcoolique",),
        "diffusion": ("diffusion",),
        "osmosis": ("osmose",),
    },
    "en": {
        "cell": ("cell", "cells"),
        "nucleus": ("nucleus", "nuclei"),
        "cytoplasm": ("cytoplasm",),
        "mitochondrion": ("mitochondrion", "mitochondria"),
        "chloroplast": ("chloroplast", "chloroplasts"),
        "chlorophyll": ("chlorophyll",),
        "photosynthesis": ("photosynthesis",),
        "cellular_respiration": ("cellular respiration",),
        "fermentation": ("fermentation",),
        "oxygen": ("oxygen",),
        "carbon_dioxide": ("carbon dioxide",),
        "glucose": ("glucose",),
        "membrane": ("membrane", "plasma membrane", "cell membrane"),
        "cell_wall": ("cell wall",),
        "vacuole": ("vacuole", "vacuoles"),
        "ribosome": ("ribosome", "ribosomes"),
        "bacteria": ("bacterium", "bacteria"),
        "yeast": ("yeast",),
        "aerobic_respiration": ("aerobic respiration",),
        "anaerobic_respiration": ("anaerobic respiration",),
        "lactic_fermentation": ("lactic fermentation",),
        "alcoholic_fermentation": ("alcoholic fermentation",),
        "diffusion": ("diffusion",),
        "osmosis": ("osmosis",),
    },
}
_HIGH_SIMILARITY_THRESHOLD = 0.78
_MODERATE_SIMILARITY_THRESHOLD = 0.55


def extract_scientific_term_counts(value: str, language: str) -> Counter[str]:
    """Count recognized school-science concepts using a small language-specific lexicon."""
    if language not in _SCIENCE_TERMS:
        raise ValueError("Unsupported language. Choose ar, fr, or en.")

    normalized = normalize_text(value)
    markers: Counter[str] = Counter()
    for concept, aliases in _SCIENCE_TERMS[language].items():
        # Prefer the longest matching alias when aliases for the same concept
        # overlap (for example, "membrane" inside "plasma membrane").
        spans: list[tuple[int, int]] = []
        for alias in aliases:
            normalized_alias = re.escape(normalize_text(alias))
            if language == "ar":
                # Arabic conjunction waw can attach directly to the preceding
                # word (e.g. "البلازمي والغشاء الخلوي"). Match after that waw
                # as well as at a normal word boundary.
                pattern = re.compile(
                    r"(?<!\w)" + normalized_alias + r"(?!\w)"
                    + r"|(?<=و)" + normalized_alias + r"(?!\w)"
                )
            else:
                pattern = re.compile(
                    r"(?<!\w)" + normalized_alias + r"(?!\w)"
                )
            spans.extend(match.span() for match in pattern.finditer(normalized))

        accepted: list[tuple[int, int]] = []
        for start, end in sorted(spans, key=lambda span: (span[0], -(span[1] - span[0]))):
            if any(
                start < accepted_end and end > accepted_start
                for accepted_start, accepted_end in accepted
            ):
                continue
            accepted.append((start, end))
        markers[f"term:{concept}"] += len(accepted)
    return markers


def extract_critical_marker_counts(value: str, language: str) -> Counter[str]:
    """Count numbers, common units, and negations, preserving repeated facts."""
    if language not in _NEGATIONS:
        raise ValueError("Unsupported language. Choose ar, fr, or en.")

    normalized = normalize_text(value)
    words = tokenize(normalized)
    markers = Counter(word for word in words if word in _NEGATIONS[language])
    contraction_pattern = _CONTRACTION_NEGATIONS.get(language)
    if contraction_pattern:
        canonical_marker = "ne" if language == "fr" else "not"
        markers[canonical_marker] += len(contraction_pattern.findall(normalized))
    markers.update(extract_scientific_term_counts(normalized, language))
    digit_translation = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    numeric_text = normalized.translate(digit_translation).replace("٪", "%")
    date_spans: list[tuple[int, int]] = []
    for match in _NUMERIC_DATE.finditer(numeric_text):
        date_value = re.sub(r"[/.]", "-", match.group(0))
        markers[f"date:{date_value}"] += 1
        date_spans.append(match.span())

    for match in _NUMBER_WITH_UNIT.finditer(numeric_text):
        if not match.group(0).strip():
            continue
        if any(match.start() < end and match.end() > start for start, end in date_spans):
            continue
        markers[re.sub(r"\s+", "", match.group(0)).casefold()] += 1
    return markers


def build_review_dimensions(
    reference_markers: Counter[str],
    transcript_markers: Counter[str],
    language: str,
) -> list[dict[str, Any]]:
    """Group marker differences into learner-readable review dimensions."""
    negations = _NEGATIONS[language]
    dimensions = (
        ("negations", lambda marker: marker in negations),
        ("scientific_terms", lambda marker: marker.startswith("term:")),
        ("numeric_facts", lambda marker: marker not in negations and not marker.startswith("term:")),
    )
    result: list[dict[str, Any]] = []
    for name, belongs in dimensions:
        reference = Counter({key: count for key, count in reference_markers.items() if belongs(key)})
        transcript = Counter({key: count for key, count in transcript_markers.items() if belongs(key)})
        missing = sorted(
            marker for marker, count in (reference - transcript).items() for _ in range(count)
        )
        unexpected = sorted(
            marker for marker, count in (transcript - reference).items() for _ in range(count)
        )
        result.append({
            "dimension": name,
            "matches": not missing and not unexpected,
            "missing": missing,
            "unexpected": unexpected,
        })
    return result


def extract_critical_markers(value: str, language: str) -> set[str]:
    """Return unique critical markers for callers that need set semantics."""
    return set(extract_critical_marker_counts(value, language))


@lru_cache(maxsize=1)
def _load_model() -> Any:
    """Load the optional multilingual sentence-transformers model on demand."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Semantic evaluation is optional. Install backend/requirements-semantic.txt."
        ) from exc

    return SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")


def assess_semantic_similarity(
    reference: str,
    transcript: str,
    language: str,
) -> dict[str, Any]:
    """Return advisory similarity and a conservative, explainable review recommendation."""
    if not reference.strip() or not transcript.strip():
        raise ValueError("Both reference and transcript must contain text.")

    reference_markers = extract_critical_marker_counts(reference, language)
    transcript_markers = extract_critical_marker_counts(transcript, language)
    missing_markers = sorted(
        marker
        for marker, count in (reference_markers - transcript_markers).items()
        for _ in range(count)
    )
    unexpected_markers = sorted(
        marker
        for marker, count in (transcript_markers - reference_markers).items()
        for _ in range(count)
    )

    try:
        model = _load_model()
        embeddings = model.encode(
            [reference, transcript],
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        if len(embeddings) != 2:
            raise ValueError("The semantic model returned an unexpected number of embeddings.")
        reference_vector = [float(value) for value in embeddings[0]]
        transcript_vector = [float(value) for value in embeddings[1]]
        if (
            not reference_vector
            or len(reference_vector) != len(transcript_vector)
            or not all(math.isfinite(value) for value in reference_vector)
            or not all(math.isfinite(value) for value in transcript_vector)
        ):
            raise ValueError("The semantic model returned invalid embedding values.")
        reference_norm = math.sqrt(sum(value * value for value in reference_vector))
        transcript_norm = math.sqrt(sum(value * value for value in transcript_vector))
        if (
            not math.isfinite(reference_norm)
            or not math.isfinite(transcript_norm)
            or reference_norm == 0.0
            or transcript_norm == 0.0
        ):
            raise ValueError("The semantic model returned a zero or invalid embedding.")
        similarity = sum(
            left * right
            for left, right in zip(reference_vector, transcript_vector)
        ) / (reference_norm * transcript_norm)
        if not math.isfinite(similarity):
            raise ValueError("The semantic model returned a non-finite similarity.")
    except RuntimeError as exc:
        if "install backend/requirements-semantic.txt" in str(exc):
            raise
        raise RuntimeError(
            "Semantic model could not be initialized or inference failed. "
            "Verify the model files, runtime, and available memory."
        ) from exc
    except Exception as exc:
        raise RuntimeError(
            "Semantic model could not be initialized or inference failed. "
            "Verify the model files, runtime, and available memory."
        ) from exc
    similarity = max(0.0, min(1.0, similarity))
    critical_match = not missing_markers and not unexpected_markers

    if not critical_match:
        recommendation = "critical_fact_review"
        explanation = (
            "A number, unit, negation, or recognized scientific term differs. Check "
            "the original lesson before considering whether the wording is equivalent."
        )
    elif similarity >= _HIGH_SIMILARITY_THRESHOLD:
        recommendation = "possible_paraphrase_review"
        explanation = (
            "The meaning may be similar despite different wording. A person must "
            "confirm that every fact in the lesson is preserved."
        )
    elif similarity >= _MODERATE_SIMILARITY_THRESHOLD:
        recommendation = "wording_review"
        explanation = (
            "The texts have partial semantic similarity. Review the changed wording "
            "against the lesson."
        )
    else:
        recommendation = "low_similarity_review"
        explanation = (
            "The texts appear substantially different. Review the recitation manually."
        )

    review_dimensions = build_review_dimensions(
        reference_markers, transcript_markers, language
    )

    return {
        "similarity": round(similarity, 4),
        "review_dimensions": review_dimensions,
        "critical_markers_match": critical_match,
        "missing_critical_markers": missing_markers,
        "unexpected_critical_markers": unexpected_markers,
        "requires_manual_review": True,
        "review_recommendation": recommendation,
        "review_explanation": explanation,
        "is_correct": None,
        "notice": (
            "Similarity is advisory only. It does not establish correctness; "
            "review critical facts and the original lesson."
        ),
    }
