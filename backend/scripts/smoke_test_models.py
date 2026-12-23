"""Run explicit local smoke tests for optional E7FAZ models.

Examples:
  python -m backend.scripts.smoke_test_models ocr --language ar --file ./sample.png
  python -m backend.scripts.smoke_test_models speech --language fr --file ./sample.wav
  python -m backend.scripts.smoke_test_models semantic --language en

The command prints operational metadata only; it never prints recognized lesson
text, transcript content, or the fixed semantic test sentences.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time


def run_ocr(path: Path, language: str) -> dict:
    from backend.app.services.ocr import extract_text

    started = time.perf_counter()
    result = extract_text(path.read_bytes(), language)
    return {
        "task": "ocr",
        "language": language,
        "status": "ok" if result.get("text", "").strip() else "no_text_detected",
        "line_count": result.get("line_count", 0),
        "confidence": result.get("confidence"),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "text_content_printed": False,
    }


def run_speech(path: Path, language: str) -> dict:
    from backend.app.services.speech import transcribe_audio

    started = time.perf_counter()
    result = transcribe_audio(path.read_bytes(), language, path.suffix.lower())
    return {
        "task": "speech",
        "language": language,
        "status": "ok" if result.get("text", "").strip() else "no_speech_detected",
        "detected_language": result.get("detected_language"),
        "detected_language_probability": result.get("detected_language_probability"),
        "duration_seconds": result.get("duration_seconds"),
        "model": result.get("model"),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "text_content_printed": False,
    }


def run_semantic(language: str) -> dict:
    """Run a small fixed, non-personal pair through the real semantic adapter."""
    from backend.app.services.semantic import assess_semantic_similarity

    examples = {
        "ar": (
            "تحتاج الخلية إلى الطاقة للقيام بوظائفها.",
            "تحتاج الخلية إلى الطاقة لأداء وظائفها.",
        ),
        "fr": (
            "La cellule utilise de l'énergie pour fonctionner.",
            "La cellule a besoin d'énergie pour fonctionner.",
        ),
        "en": (
            "A cell needs energy to carry out its functions.",
            "A cell requires energy to perform its functions.",
        ),
    }
    reference, transcript = examples[language]
    started = time.perf_counter()
    result = assess_semantic_similarity(reference, transcript, language)
    return {
        "task": "semantic",
        "language": language,
        "status": "ok",
        "similarity": result.get("similarity"),
        "critical_markers_match": result.get("critical_markers_match"),
        "requires_manual_review": result.get("requires_manual_review"),
        "is_correct": result.get("is_correct"),
        "review_recommendation": result.get("review_recommendation"),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "text_content_printed": False,
    }


def public_report(report: dict, engine: str) -> dict:
    """Whitelist operational fields so lesson text or transcripts cannot be emitted."""
    common = {"task", "language", "status", "elapsed_seconds", "text_content_printed"}
    engine_fields = {
        "ocr": {"line_count", "confidence"},
        "speech": {
            "detected_language",
            "detected_language_probability",
            "duration_seconds",
            "model",
        },
        "semantic": {
            "similarity",
            "critical_markers_match",
            "requires_manual_review",
            "is_correct",
            "review_recommendation",
        },
    }
    allowed = common | engine_fields[engine]
    return {key: value for key, value in report.items() if key in allowed}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("ocr", "speech", "semantic"))
    parser.add_argument("--language", required=True, choices=("ar", "fr", "en"))
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()

    if args.engine == "semantic":
        if args.file is not None:
            parser.error("The semantic smoke test uses a fixed built-in sample; --file is not used.")
    else:
        if args.file is None:
            parser.error("--file is required for OCR and speech smoke tests.")
        if not args.file.is_file():
            parser.error("Input file does not exist.")
        size = args.file.stat().st_size
        if size == 0:
            parser.error("Input file is empty.")

        allowed_suffixes = (
            {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
            if args.engine == "ocr"
            else {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4"}
        )
        if args.file.suffix.lower() not in allowed_suffixes:
            parser.error("Input file extension is not supported for this engine.")

        max_bytes = 5 * 1024 * 1024 if args.engine == "ocr" else 20 * 1024 * 1024
        if size > max_bytes:
            parser.error(
                f"Input file exceeds the {max_bytes // (1024 * 1024)} MB limit."
            )

    try:
        if args.engine == "ocr":
            report = run_ocr(args.file, args.language)
        elif args.engine == "speech":
            report = run_speech(args.file, args.language)
        else:
            report = run_semantic(args.language)
    except (ImportError, RuntimeError) as exc:
        message = str(exc)
        missing = "not installed" in message.lower() or "install backend/" in message.lower()
        print(json.dumps({
            "status": "dependency_missing" if missing else "failed",
            "engine": args.engine,
            "error_type": type(exc).__name__,
            "message": (
                "Install the optional engine dependencies and verify the compatible runtime."
                if missing
                else "Engine initialization failed; verify dependencies and model availability."
            ),
        }, ensure_ascii=False, indent=2))
        return 2 if missing else 1
    except Exception as exc:
        # Do not print input contents or raw model output in diagnostic logs.
        print(json.dumps({
            "status": "failed",
            "engine": args.engine,
            "error_type": type(exc).__name__,
            "message": "Inference failed; verify the sample format and local model setup.",
        }, ensure_ascii=False, indent=2))
        return 1

    safe_report = public_report(report, args.engine)
    print(json.dumps(safe_report, ensure_ascii=False, indent=2))
    return 0 if safe_report["status"] == "ok" else 3


if __name__ == "__main__":
    raise SystemExit(main())
