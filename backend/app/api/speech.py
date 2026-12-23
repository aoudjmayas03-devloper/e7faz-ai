"""Temporary audio transcription endpoint."""
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.app.services.speech import transcribe_audio

router = APIRouter(prefix="/api/v1/speech", tags=["Speech"])

MAX_AUDIO_BYTES = 20 * 1024 * 1024
ALLOWED_TYPES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
}


@router.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    language: str = Form("ar"),
) -> dict:
    try:
        if language not in {"ar", "fr", "en"}:
            raise HTTPException(status_code=422, detail="Unsupported language.")

        content_type = (file.content_type or "").split(";")[0].strip().lower()
        suffix = ALLOWED_TYPES.get(content_type)
        if suffix is None:
            raise HTTPException(
                status_code=415,
                detail="Unsupported audio format. Use WebM, OGG, WAV, MP3, or M4A.",
            )

        audio = await file.read(MAX_AUDIO_BYTES + 1)
        if not audio:
            raise HTTPException(status_code=400, detail="The audio file is empty.")
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Audio must be 20 MB or smaller.")
    finally:
        await file.close()

    try:
        result = await run_in_threadpool(transcribe_audio, audio, language, suffix)
    except RuntimeError as exc:
        message = str(exc)
        if "not installed" in message.lower() or "install backend/requirements-speech.txt" in message.lower():
            detail = message
        else:
            detail = "Speech model is unavailable or failed during inference."
        raise HTTPException(status_code=503, detail=detail) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Could not decode or transcribe this audio.") from exc

    return {"ok": True, "result": result}
