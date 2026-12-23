"""Optional faster-whisper adapter for temporary audio transcription."""
from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=3)
def _load_model(language: str):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Speech recognition is not installed. Install backend/requirements-speech.txt."
        ) from exc

    # CPU/int8 keeps the default setup more accessible on modest machines.
    model_size = os.getenv("E7FAZ_WHISPER_MODEL", "base")
    return WhisperModel(model_size, device="cpu", compute_type="int8")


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
        model = _load_model(language)
        segments, info = model.transcribe(
            temp_path,
            language=language,
            vad_filter=True,
            beam_size=3,
        )
        parts = [segment.text.strip() for segment in segments if segment.text.strip()]
        return {
            "text": " ".join(parts),
            "language": language,
            "detected_language": info.language,
            "duration_seconds": round(float(info.duration), 2),
            "model": os.getenv("E7FAZ_WHISPER_MODEL", "base"),
        }
    finally:
        if temp_path and Path(temp_path).exists():
            Path(temp_path).unlink()
