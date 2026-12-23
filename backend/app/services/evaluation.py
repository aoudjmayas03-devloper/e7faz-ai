"""Baseline transcript comparison for the first E7FAZ practice milestone.

This is a transparent lexical baseline, not semantic grading. It deliberately
does not claim that synonyms or paraphrases are equivalent.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any


_ARABIC_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")
_TOKEN_PATTERN = re.compile(
    r"(?<!\w)(?:\d{1,4}[-/]\d{1,2}(?:[-/]\d{1,4})?"
    r"|[-+]?\d+(?:[.,]\d+)?\s?(?:km/h|m/s|cm2|m2|mm2|°\s?[cf]|"
    r"kpa|mpa|pa|kg|mg|cm|mm|km|ml|mol|hz|khz|mhz|ghz|kj|mj|"
    r"kw|mw|kv|mv|ma|μm|µm|nm|%|٪|°))(?=$|[^\w])"
    r"|[\w]+",
    flags=re.UNICODE | re.IGNORECASE,
)
_NEGATION_MARKERS = {
    "لا", "لم", "لن", "ليس", "ليست", "ليستا", "ليسوا", "لست", "لسنا", "لستم", "لستن", "غير", "بدون",
    "ne", "pas", "jamais", "aucun", "aucune", "sans",
    "no", "not", "never", "none", "without", "neither",
}
_UNIT_MARKERS = {
    "%", "٪", "°c", "kg", "mg", "g", "km", "cm", "mm", "ml", "l", "m", "s",
}


def normalize_text(value: str) -> str:
    """Normalize Unicode and remove Arabic vowel marks for fairer alignment."""
    value = unicodedata.normalize("NFKC", value).casefold()
    value = _ARABIC_DIACRITICS.sub("", value)
    return value.replace("ـ", "")


def tokenize(value: str) -> list[str]:
    normalized = normalize_text(value).replace("’", "'")
    # Expand common English contractions so the negative marker remains explicit.
    # This is lexical normalization only; it does not judge whether a paraphrase
    # preserves the original meaning.
    english_negative_contractions = {
        "don't": "do not",
        "doesn't": "does not",
        "didn't": "did not",
        "isn't": "is not",
        "aren't": "are not",
        "wasn't": "was not",
        "weren't": "were not",
        "haven't": "have not",
        "hasn't": "has not",
        "hadn't": "had not",
        "won't": "will not",
        "wouldn't": "would not",
        "shouldn't": "should not",
        "couldn't": "could not",
        "mustn't": "must not",
        "can't": "can not",
        "cannot": "can not",
    }
    contraction_pattern = re.compile(
        r"\b(?:" + "|".join(re.escape(item) for item in english_negative_contractions) + r")\b"
    )
    normalized = contraction_pattern.sub(
        lambda match: english_negative_contractions[match.group(0)],
        normalized,
    )

    # Expand common French elided negation so the negative particle is not lost
    # when punctuation tokenization separates an apostrophe.
    normalized = re.sub(
        r"\bn['’](?=(?:est|a|as|avons|avez|ont|avait|avaient|étais|était|étaient)\b)",
        "ne ",
        normalized,
        flags=re.IGNORECASE,
    )
    tokens = [token.strip() for token in _TOKEN_PATTERN.findall(normalized) if token.strip()]
    # Treat optional spacing between a numeric value and its unit as equivalent.
    unit_suffix = (
        r"(?:km/h|m/s|cm2|m2|mm2|°\s?[cf]|kpa|mpa|pa|kg|mg|cm|mm|km|"
        r"ml|mol|hz|khz|mhz|ghz|kj|mj|kw|mw|kv|mv|ma|μm|µm|nm|%|٪|°)"
    )
    return [
        re.sub(r"(?<=\d)\s+(?=" + unit_suffix + r"(?:$|[^\w]))", "", token, flags=re.IGNORECASE)
        for token in tokens
    ]

def _is_critical_token(token: str) -> bool:
    """Conservatively identify negations, numeric values, dates, and units."""
    compact = token.replace(",", "").replace(".", "")
    return (
        token in _NEGATION_MARKERS
        or any(character.isdigit() for character in token)
        or token in _UNIT_MARKERS
        or bool(re.fullmatch(r"\d{1,4}[-/]\d{1,2}(?:[-/]\d{1,4})?", compact))
    )


def _looks_like_spelling_variant(expected: str, spoken: str) -> bool:
    """Flag close non-critical token pairs for spelling review, never auto-correct them."""
    if _is_critical_token(expected) or _is_critical_token(spoken):
        return False
    if min(len(expected), len(spoken)) < 4 or abs(len(expected) - len(spoken)) > 2:
        return False
    return SequenceMatcher(a=expected, b=spoken, autojunk=False).ratio() >= 0.82


def compare_transcripts(reference: str, transcript: str) -> dict[str, Any]:
    """Compare two texts and return an explainable token-level report."""
    expected = tokenize(reference)
    spoken = tokenize(transcript)

    if not expected:
        raise ValueError("Reference text must contain at least one word.")
    if not spoken:
        raise ValueError("Transcript must contain at least one word.")

    matcher = SequenceMatcher(a=expected, b=spoken, autojunk=False)
    matched: list[str] = []
    missing: list[str] = []
    different: list[dict[str, str]] = []
    inserted: list[str] = []
    error_categories: list[dict[str, str]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            matched.extend(expected[i1:i2])
        elif tag == "delete":
            for token in expected[i1:i2]:
                missing.append(token)
                critical = _is_critical_token(token)
                error_categories.append({
                    "type": "critical_fact_mismatch" if critical else "omission",
                    "severity": "critical" if critical else "major",
                    "expected": token,
                    "spoken": "",
                    "explanation": (
                        "A potentially critical fact or negation is missing; verify it against the lesson."
                        if critical else "A word from the reference was omitted."
                    ),
                })
        elif tag == "insert":
            for token in spoken[j1:j2]:
                inserted.append(token)
                critical = _is_critical_token(token)
                error_categories.append({
                    "type": "unexpected_critical_fact" if critical else "extra_words",
                    "severity": "critical" if critical else "minor",
                    "expected": "",
                    "spoken": token,
                    "explanation": (
                        "An unexpected number, unit, date, or negation was spoken; verify it."
                        if critical else "An extra word was spoken."
                    ),
                })
        elif tag == "replace":
            expected_part = expected[i1:i2]
            spoken_part = spoken[j1:j2]
            paired = min(len(expected_part), len(spoken_part))
            for index in range(paired):
                expected_token = expected_part[index]
                spoken_token = spoken_part[index]
                different.append({"expected": expected_token, "spoken": spoken_token})
                critical = _is_critical_token(expected_token) or _is_critical_token(spoken_token)
                spelling_like = not critical and _looks_like_spelling_variant(expected_token, spoken_token)
                error_categories.append({
                    "type": "critical_fact_mismatch" if critical else ("spelling_review" if spelling_like else "terminology_change"),
                    "severity": "critical" if critical else ("minor" if spelling_like else "review"),
                    "expected": expected_token,
                    "spoken": spoken_token,
                    "explanation": (
                        "A number, unit, date, or negation may have changed; manual verification is required."
                        if critical else (
                            "These words are similar in spelling; check whether this is a transcription or spelling error."
                            if spelling_like else "The wording differs; check whether the meaning is still equivalent."
                        )
                    ),
                })
            for token in expected_part[paired:]:
                missing.append(token)
                critical = _is_critical_token(token)
                error_categories.append({
                    "type": "critical_fact_mismatch" if critical else "omission",
                    "severity": "critical" if critical else "major",
                    "expected": token,
                    "spoken": "",
                    "explanation": "A reference token is missing; verify the lesson.",
                })
            for token in spoken_part[paired:]:
                inserted.append(token)
                critical = _is_critical_token(token)
                error_categories.append({
                    "type": "unexpected_critical_fact" if critical else "extra_words",
                    "severity": "critical" if critical else "minor",
                    "expected": "",
                    "spoken": token,
                    "explanation": "An extra spoken token needs review.",
                })

    correct_count = len(matched)
    score = round((correct_count / len(expected)) * 100, 1)
    return {
        "score": score,
        "score_type": "literal_token_match_rate",
        "spelling_review_count": sum(item["type"] == "spelling_review" for item in error_categories),
        "requires_manual_review": bool(error_categories),
        "score_explanation": (
            "This percentage measures exact normalized word matches only. "
            "It is not a measure of understanding or factual correctness. "
            "Review changed terminology and critical facts manually."
        ),
        "reference_word_count": len(expected),
        "spoken_word_count": len(spoken),
        "matched": matched,
        "missing": missing,
        "different": different,
        "inserted": inserted,
        "error_categories": error_categories,
        "error_summary": {
            "critical": sum(item["severity"] == "critical" for item in error_categories),
            "major": sum(item["severity"] == "major" for item in error_categories),
            "review": sum(item["severity"] == "review" for item in error_categories),
            "minor": sum(item["severity"] == "minor" for item in error_categories),
        },
        "method": "normalized_token_alignment",
        "notice": (
            "Preliminary literal comparison only. Synonyms and valid paraphrases "
            "may be flagged; verify meaning manually."
        ),
    }
