"""Evaluate saved OCR/ASR transcripts with transparent CER/WER metrics.

Input CSV columns: sample_id, task, language, reference, prediction.
The report contains aggregate metrics only and never echoes lesson text.
"""
from __future__ import annotations

import argparse
import csv
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from backend.app.services.semantic import extract_critical_marker_counts

VALID_TASKS = {"printed_ocr", "recitation_asr"}
VALID_LANGUAGES = {"ar", "fr", "en"}
REQUIRED_COLUMNS = {"sample_id", "task", "language", "reference", "prediction"}


def _normalize_for_metrics(value: str) -> str:
    """Normalize Unicode composition and whitespace, preserving case and diacritics."""
    return " ".join(unicodedata.normalize("NFC", value).split())


def edit_distance(reference: list[str] | str, hypothesis: list[str] | str) -> int:
    """Compute Levenshtein distance with O(min(n, m)) memory."""
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    previous = list(range(len(hypothesis) + 1))
    for index, left in enumerate(reference, start=1):
        current = [index]
        for column, right in enumerate(hypothesis, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (left != right),
            ))
        previous = current
    return previous[-1]


def evaluate_rows(rows: Iterable[dict[str, str]]) -> dict[str, dict[str, int | float]]:
    """Aggregate OCR/ASR errors and selected critical-marker mismatches per task/language."""
    groups: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {
            "sample_count": 0,
            "failed_samples": 0,
            "reference_words": 0,
            "reference_characters": 0,
            "word_edits": 0,
            "character_edits": 0,
            "critical_marker_mismatch_samples": 0,
        }
    )
    seen_ids: set[str] = set()

    for row in rows:
        sample_id = (row.get("sample_id") or "").strip()
        task = (row.get("task") or "").strip()
        language = (row.get("language") or "").strip().lower()
        reference = _normalize_for_metrics(row.get("reference") or "")
        prediction = _normalize_for_metrics(row.get("prediction") or "")

        if not sample_id:
            raise ValueError("Every row must have a non-empty sample_id.")
        if sample_id in seen_ids:
            raise ValueError(f"Duplicate sample_id: {sample_id}")
        seen_ids.add(sample_id)
        if task not in VALID_TASKS:
            raise ValueError(f"Unsupported task for sample {sample_id}: {task}")
        if language not in VALID_LANGUAGES:
            raise ValueError(f"Unsupported language for sample {sample_id}: {language}")
        if not reference:
            raise ValueError(f"Reference text is empty for sample {sample_id}.")

        reference_words = reference.split()
        prediction_words = prediction.split()
        group = groups[(task, language)]
        group["sample_count"] += 1
        group["failed_samples"] += int(not prediction)
        group["reference_words"] += len(reference_words)
        group["reference_characters"] += len(reference)
        group["word_edits"] += edit_distance(reference_words, prediction_words)
        group["character_edits"] += edit_distance(reference, prediction)

        reference_markers = extract_critical_marker_counts(reference, language)
        prediction_markers = extract_critical_marker_counts(prediction, language)
        group["critical_marker_mismatch_samples"] += int(
            reference_markers != prediction_markers
        )

    if not seen_ids:
        raise ValueError("The evaluation CSV must contain at least one sample.")

    report: dict[str, dict[str, int | float]] = {}
    for (task, language), values in sorted(groups.items()):
        report[f"{task}:{language}"] = {
            **values,
            "wer": round(values["word_edits"] / values["reference_words"], 4),
            "cer": round(
                values["character_edits"] / values["reference_characters"], 4
            ),
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="CSV containing anonymous evaluation samples")
    parser.add_argument("--output", type=Path, help="Optional JSON report destination")
    args = parser.parse_args()

    with args.csv_file.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        missing = REQUIRED_COLUMNS - columns
        if missing:
            parser.error("CSV is missing columns: " + ", ".join(sorted(missing)))
        try:
            report = evaluate_rows(reader)
        except ValueError as exc:
            parser.error(str(exc))

    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(serialized + "\n", encoding="utf-8")
    else:
        print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
