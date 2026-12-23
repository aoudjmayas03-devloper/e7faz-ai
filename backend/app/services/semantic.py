"""Optional multilingual semantic similarity with critical-fact safeguards.

Similarity is advisory only: it must never independently mark a recitation correct.
"""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from typing import Any

from backend.app.services.evaluation import normalize_text, tokenize


_NEGATIONS = {
    "ar": {"لا", "لم", "لن", "ليس", "ليست", "غير", "بدون"},
    "fr": {"ne", "pas", "jamais", "aucun", "aucune", "sans"},
    "en": {"no", "not", "never", "none", "without", "neither"},
}
# Numeric dates are kept as one marker so changing a day/month/year is visible.
_NUMERIC_DATE = re.compile(
    r"(?<!\d)(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})(?!\d)"
)
_NUMBER_WITH_UNIT = re.compile(
    r"(?<![\w])[-+]?\d+(?:[.,]\d+)?\s?(?:"
    r"km/h|m/s|cm²|m²|mm²|°c|°f|kpa|mpa|pa|kg|mg|cm|mm|km|ml|"
    r"mol|hz|khz|mhz|ghz|kj|mj|kw|mw|kv|mv|ma|μm|µm|nm|"
    r"°|%|٪|n|j|w|v|a|g|l|m|s|k"
    r")?",
    flags=re.IGNORECASE,
)
_HIGH_SIMILARITY_THRESHOLD = 0.78
_MODERATE_SIMILARITY_THRESHOLD = 0.55


def extract_critical_marker_counts(value: str, language: str) -> Counter[str]:
    """Count numbers, common units, and negations, preserving repeated facts."""
    if language not in _NEGATIONS:
        raise ValueError("Unsupported language. Choose ar, fr, or en.")

    normalized = normalize_text(value)
    words = tokenize(normalized)
    markers = Counter(word for word in words if word in _NEGATIONS[language])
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
        markers[re.sub(r"\\s+", "", match.group(0)).casefold()] += 1
    return markers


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

    model = _load_model()
    embeddings = model.encode(
        [reference, transcript],
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    similarity = float(
        sum(float(left) * float(right) for left, right in zip(embeddings[0], embeddings[1]))
    )
    similarity = max(0.0, min(1.0, similarity))
    critical_match = not missing_markers and not unexpected_markers

    if not critical_match:
        recommendation = "critical_fact_review"
        explanation = (
            "A number, unit, or negation differs. Check the original lesson before "
            "considering whether the wording is equivalent."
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

    return {
        "similarity": round(similarity, 4),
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
