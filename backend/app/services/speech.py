"""Optional faster-whisper adapter for temporary audio transcription."""
from __future__ import annotations

import math
import os
import sys
import tempfile
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _load_model():
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Speech recognition is not installed. Install backend/requirements-speech.txt."
        ) from exc

    # CPU/int8 keeps the default setup more accessible on modest machines.
    model_size = os.getenv("E7FAZ_WHISPER_MODEL", "base")
    try:
        return WhisperModel(model_size, device="cpu", compute_type="int8")
    except Exception as exc:
        # Model downloads, native runtime setup, or incompatible weights can
        # fail with several exception types. Normalize them for the API layer.
        raise RuntimeError("Speech model could not be initialized.") from exc


def transcribe_audio(audio: bytes, language: str, suffix: str) -> dict:
    """Transcribe in-memory audio via a temporary file that is always deleted."""
    if language not in {"ar", "fr", "en"}:
        raise ValueError("Unsupported language.")
    safe_suffix = suffix if suffix in {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4"} else ".webm"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=safe_suffix, delete=False) as temp:
            temp.write(audio)
            temp_path = temp.name
        model = _load_model()
        segments, info = model.transcribe(
            temp_path,
            language=None,  # Let Whisper detect the spoken language for mismatch warnings.
            vad_filter=True,
            beam_size=3,
        )
        parts = []
        for segment in segments:
            segment_text = getattr(segment, "text", None)
            if isinstance(segment_text, str) and segment_text.strip():
                parts.append(segment_text.strip())
        try:
            duration = float(info.duration)
            safe_duration = round(duration, 2) if duration >= 0 and math.isfinite(duration) else None
        except (AttributeError, TypeError, ValueError, OverflowError):
            safe_duration = None

        detected_language = getattr(info, "language", None)
        if detected_language not in {"ar", "fr", "en"}:
            detected_language = None

        raw_language_probability = getattr(info, "language_probability", None)
        try:
            if isinstance(raw_language_probability, bool):
                raise ValueError("Boolean is not a probability.")
            language_probability = float(raw_language_probability)
            safe_language_probability = (
                round(language_probability, 3)
                if math.isfinite(language_probability) and 0.0 <= language_probability <= 1.0
                else None
            )
        except (TypeError, ValueError, OverflowError):
            safe_language_probability = None
        if detected_language is None:
            safe_language_probability = None

        return {
            "text": " ".join(parts),
            "language": language,
            "detected_language": detected_language,
            "detected_language_probability": safe_language_probability,
            "duration_seconds": safe_duration,
            "model": os.getenv("E7FAZ_WHISPER_MODEL", "base"),
        }
    finally:
        active_error = sys.exc_info()[1]
        if temp_path:
            try:
                Path(temp_path).unlink(missing_ok=True)
            except OSError as cleanup_error:
                if active_error is None:
                    raise RuntimeError(
                        "Temporary audio file could not be removed."
                    ) from cleanup_error
                # Preserve the original inference exception while recording that
                # temporary-file cleanup also needs attention.
                if hasattr(active_error, "add_note"):
                    active_error.add_note(
                        "E7FAZ could not remove a temporary audio file after failure."
                    )
