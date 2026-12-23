"""Non-invasive API capability diagnostics.

This endpoint checks whether optional Python packages are discoverable. It does
not load models, download weights, or claim that inference is ready.
"""
from importlib.util import find_spec

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/status", tags=["Status"])


def _package_present(name: str) -> bool:
    try:
        return find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def get_capabilities() -> dict:
    paddle_runtime = _package_present("paddle")
    paddle_ocr = _package_present("paddleocr")
    whisper = _package_present("faster_whisper")
    semantic = _package_present("sentence_transformers")

    return {
        "literal_evaluation": {
            "dependencies_detected": True,
            "runtime_tested": True,
        },
        "ocr": {
            "dependencies_detected": paddle_runtime and paddle_ocr,
            "runtime_tested": False,
        },
        "speech": {
            # faster-whisper uses PyAV, which bundles the FFmpeg libraries.
            "dependencies_detected": whisper,
            "runtime_tested": False,
        },
        "semantic_review": {
            "dependencies_detected": semantic,
            "runtime_tested": False,
        },
        "note": (
            "Dependency detection does not verify model weights, initialization, "
            "accuracy, or production readiness."
        ),
    }


@router.get("/capabilities")
async def capabilities() -> dict:
    """Report optional package presence without loading models or user content."""
    return {"ok": True, "capabilities": get_capabilities()}
