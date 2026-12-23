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
_TOKEN_PATTERN = re.compile(r"[^\w]+", flags=re.UNICODE)


def normalize_text(value: str) -> str:
    """Normalize Unicode and remove Arabic vowel marks for fairer alignment."""
    value = unicodedata.normalize("NFKC", value).casefold()
    value = _ARABIC_DIACRITICS.sub("", value)
    value = value.replace("ـ", "")
    return value


def tokenize(value: str) -> list[str]:
    normalized = normalize_text(value)
    return [token for token in _TOKEN_PATTERN.split(normalized) if token]


def compare_transcripts(reference: str, transcript: str) -> dict[str, Any]:
    """Compare two texts and return an explainable token-level report."""
    expected = tokenize(reference)
    spoken = tokenize(transcript)

    if not expected:
        raise ValueError("Reference text must contain at least one word.")

    matcher = SequenceMatcher(a=expected, b=spoken, autojunk=False)
    matched: list[str] = []
    missing: list[str] = []
    different: list[dict[str, str]] = []
    inserted: list[str] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            matched.extend(expected[i1:i2])
        elif tag == "delete":
            missing.extend(expected[i1:i2])
        elif tag == "insert":
            inserted.extend(spoken[j1:j2])
        elif tag == "replace":
            expected_part = expected[i1:i2]
            spoken_part = spoken[j1:j2]
            paired = min(len(expected_part), len(spoken_part))
            different.extend(
                {"expected": expected_part[index], "spoken": spoken_part[index]}
                for index in range(paired)
            )
            missing.extend(expected_part[paired:])
            inserted.extend(spoken_part[paired:])

    correct_count = len(matched)
    score = round((correct_count / len(expected)) * 100, 1)
    return {
        "score": score,
        "reference_word_count": len(expected),
        "spoken_word_count": len(spoken),
        "matched": matched,
        "missing": missing,
        "different": different,
        "inserted": inserted,
        "method": "normalized_token_alignment",
        "notice": (
            "Preliminary literal comparison only. Synonyms and valid paraphrases "
            "may be flagged; verify meaning manually."
        ),
    }
