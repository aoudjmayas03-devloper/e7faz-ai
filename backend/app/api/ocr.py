from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from PIL import Image, UnidentifiedImageError

from backend.app.services.ocr import OCRUnavailableError, extract_text

router = APIRouter(prefix="/api/v1/ocr", tags=["OCR"])

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MIME_FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
LANGUAGE_MAP = {"ar": "ar", "fr": "fr", "en": "en"}


def _validate_image(content: bytes, expected_format: str) -> None:
    """Validate decoded image format and pixel count without blocking the event loop."""
    from io import BytesIO

    try:
        with Image.open(BytesIO(content)) as image:
            image_format = image.format
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(status_code=413, detail="Image dimensions are too large.")
            image.verify()
        if image_format not in ALLOWED_FORMATS or image_format != expected_format:
            raise HTTPException(
                status_code=415,
                detail="Image content does not match its declared file type.",
            )
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(
            status_code=413, detail="Image dimensions are too large."
        ) from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=400, detail="The uploaded file is not a valid image."
        ) from exc


@router.post("/extract")
async def extract_image_text(
    language: str = Form(...),
    file: UploadFile = File(...),
) -> dict:
    """Extract printed text from one image. The image is processed in memory."""
    try:
        if language not in LANGUAGE_MAP:
            raise HTTPException(
                status_code=422,
                detail="Unsupported language. Choose ar, fr, or en.",
            )

        content_type = (file.content_type or "").split(";")[0].strip().lower()
        expected_format = MIME_FORMATS.get(content_type)
        if expected_format is None:
            raise HTTPException(
                status_code=415,
                detail="Unsupported image type. Upload a JPEG, PNG, or WEBP image.",
            )

        content = await file.read(MAX_IMAGE_BYTES + 1)
        if not content:
            raise HTTPException(status_code=400, detail="The uploaded image is empty.")
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds the 5 MB limit.")
    finally:
        await file.close()

    await run_in_threadpool(_validate_image, content, expected_format)

    try:
        result = await run_in_threadpool(extract_text, content, LANGUAGE_MAP[language])
    except OCRUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=422,
            detail="Could not extract text from this image.",
        ) from exc

    return {"ok": True, "result": result}
