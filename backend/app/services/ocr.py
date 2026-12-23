"""Optional PaddleOCR adapter.

PaddleOCR is intentionally an optional, separately installed dependency because
its runtime packages and model downloads are large and platform-sensitive.
"""
from __future__ import annotations

from functools import lru_cache
import math
from io import BytesIO
from typing import Any
import unicodedata

from PIL import Image


class OCRUnavailableError(RuntimeError):
    """Raised when the optional OCR engine is not installed or initialized."""


@lru_cache(maxsize=3)
def _engine(language: str) -> Any:
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise OCRUnavailableError(
            "OCR engine is not installed. Install backend/requirements-ocr.txt "
            "and the compatible PaddlePaddle runtime."
        ) from exc

    try:
        return PaddleOCR(
            lang=language,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
    except (ImportError, ModuleNotFoundError) as exc:
        raise OCRUnavailableError(
            "PaddlePaddle runtime is not installed or is incompatible. Install a "
            "compatible CPU/GPU runtime using the official installation guide."
        ) from exc
    except Exception as exc:  # PaddleOCR may fail while downloading/loading models.
        raise OCRUnavailableError(
            "The OCR engine could not be initialized. Check the PaddleOCR and "
            "PaddlePaddle installation and model availability."
        ) from exc


def _extract_text(result: Any) -> tuple[list[str], list[float]]:
    """Read PaddleOCR 3.x prediction output without depending on one wrapper type."""
    texts: list[str] = []
    scores: list[float] = []

    if result is None:
        return texts, scores

    items = result if isinstance(result, (list, tuple)) else [result]
    for item in items:
        payload = item
        if hasattr(item, "json"):
            payload = item.json
            if callable(payload):
                payload = payload()
        if isinstance(payload, dict) and isinstance(payload.get("res"), dict):
            payload = payload["res"]

        if isinstance(payload, dict):
            raw_texts = payload.get("rec_texts")
            raw_scores = payload.get("rec_scores")
            if not isinstance(raw_texts, (list, tuple)):
                continue
            if not isinstance(raw_scores, (list, tuple)):
                raw_scores = []
            for index, text in enumerate(raw_texts):
                if isinstance(text, str) and text.strip():
                    texts.append(text.strip())
                    if index < len(raw_scores):
                        try:
                            score = float(raw_scores[index])
                            if math.isfinite(score) and 0.0 <= score <= 1.0:
                                scores.append(score)
                        except (TypeError, ValueError, OverflowError):
                            pass

    return texts, scores


def clean_recognized_lines(lines: list[str]) -> list[str]:
    """Clean layout noise without rewriting recognized words or factual content."""
    cleaned: list[str] = []
    for line in lines:
        normalized = unicodedata.normalize("NFC", line)
        normalized = " ".join(normalized.split())
        if normalized:
            cleaned.append(normalized)
    return cleaned

def extract_text(image_bytes: bytes, language: str) -> dict[str, Any]:
    """Run OCR on validated image bytes and return text lines and confidence."""
    engine = _engine(language)
    try:
        import numpy as np

        with Image.open(BytesIO(image_bytes)) as source:
            with source.convert("RGB") as image:
                image_array = np.asarray(image)
                # Keep the converted PIL image alive until the OCR engine has
                # finished consuming the NumPy view backed by its pixel buffer.
                prediction = engine.predict(input=image_array)
                # PaddleOCR versions may return a lazy iterator. Consume it
                # before closing the PIL image that owns the pixel buffer.
                if prediction is not None and not isinstance(
                    prediction, (list, tuple, dict, str, bytes)
                ):
                    try:
                        prediction = list(iter(prediction))
                    except TypeError:
                        # Some PaddleOCR wrappers return a single non-iterable
                        # result object rather than a collection.
                        pass
        lines, scores = _extract_text(prediction)
        lines = clean_recognized_lines(lines)
    except OCRUnavailableError:
        raise
    except Exception as exc:
        raise RuntimeError("OCR processing failed for this image.") from exc

    confidence = round(sum(scores) / len(scores), 4) if scores else None
    return {
        "text": "\n".join(lines),
        "lines": lines,
        "confidence": confidence,
        "line_count": len(lines),
        "language": language,
    }
