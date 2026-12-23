"""Inspect optional E7FAZ model prerequisites without loading models or user files."""
from __future__ import annotations

import argparse
from importlib import metadata
from importlib.util import find_spec
import json
import platform


PACKAGES = {
    "paddle": "paddlepaddle",
    "paddleocr": "paddleocr",
    "faster_whisper": "faster-whisper",
    "sentence_transformers": "sentence-transformers",
}


def _present(module: str) -> bool:
    try:
        return find_spec(module) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def _version(distribution: str) -> str | None:
    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return None


def inspect_environment() -> dict:
    packages = {}
    for module, distribution in PACKAGES.items():
        packages[module] = {
            "installed": _present(module),
            "version": _version(distribution),
        }

    ocr_ready = packages["paddle"]["installed"] and packages["paddleocr"]["installed"]
    # faster-whisper decodes audio with PyAV, which bundles FFmpeg libraries.
    # A system-level ffmpeg executable is not a prerequisite.
    speech_ready = packages["faster_whisper"]["installed"]
    semantic_ready = packages["sentence_transformers"]["installed"]
    return {
        "python_version": platform.python_version(),
        "engines": {
            "ocr": {
                "dependencies_detected": ocr_ready,
                "missing": [
                    name for name, present in (
                        ("paddle", packages["paddle"]["installed"]),
                        ("paddleocr", packages["paddleocr"]["installed"]),
                    ) if not present
                ],
            },
            "speech": {
                "dependencies_detected": speech_ready,
                "missing": [
                    name for name, present in (
                        ("faster_whisper", packages["faster_whisper"]["installed"]),
                        ("ffmpeg", which("ffmpeg") is not None),
                    ) if not present
                ],
            },
            "semantic": {
                "dependencies_detected": semantic_ready,
                "missing": [] if semantic_ready else ["sentence_transformers"],
            },
        },
        "packages": packages,
        "ffmpeg_available": which("ffmpeg") is not None,
        "model_weights_checked": False,
        "model_initialization_tested": False,
        "inference_tested": False,
        "note": (
            "This is a prerequisite check only. It does not inspect model caches, "
            "download weights, initialize models, or run inference."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return exit code 1 if any optional engine prerequisites are missing.",
    )
    args = parser.parse_args()
    report = inspect_environment()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    missing = any(
        not details["dependencies_detected"]
        for details in report["engines"].values()
    )
    return 1 if args.strict and missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
