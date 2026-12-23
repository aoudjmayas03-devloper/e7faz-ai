from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from backend.app.main import app
from backend.app.services.ocr import _extract_text, clean_recognized_lines


def _png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (8, 8), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_extract_text_reads_paddleocr_v3_result_payload():
    result = [
        {
            "res": {
                "rec_texts": ["  Bonjour ", "le monde", ""],
                "rec_scores": [0.95, 0.85, 0.99],
            }
        }
    ]

    texts, scores = _extract_text(result)

    assert texts == ["Bonjour", "le monde"]
    assert scores == [0.95, 0.85]


def test_extract_text_accepts_result_objects_with_json_property():
    class Result:
        json = {
            "res": {
                "rec_texts": ["النبات"],
                "rec_scores": [0.91],
            }
        }

    texts, scores = _extract_text([Result()])

    assert texts == ["النبات"]
    assert scores == [0.91]


def test_extract_text_handles_empty_or_unexpected_payloads():
    assert _extract_text(None) == ([], [])
    assert _extract_text([{"unexpected": "shape"}]) == ([], [])


def test_ocr_endpoint_rejects_unsupported_language():
    client = TestClient(app)
    response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "es"},
        files={"file": ("lesson.png", _png_bytes(), "image/png")},
    )

    assert response.status_code == 422
    assert "Unsupported language" in response.json()["detail"]


def test_ocr_endpoint_rejects_non_image_content_type():
    client = TestClient(app)
    response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.txt", b"not an image", "text/plain")},
    )

    assert response.status_code == 415


def test_ocr_endpoint_rejects_corrupted_image():
    client = TestClient(app)
    response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "fr"},
        files={"file": ("lesson.png", b"broken image bytes", "image/png")},
    )

    assert response.status_code == 400


def test_ocr_endpoint_returns_structured_result_when_engine_is_mocked(monkeypatch):
    import backend.app.api.ocr as ocr_api

    monkeypatch.setattr(
        ocr_api,
        "extract_text",
        lambda image_bytes, language: {
            "text": "Bonjour le monde",
            "lines": ["Bonjour le monde"],
            "confidence": 0.97,
            "line_count": 1,
            "language": language,
        },
    )
    client = TestClient(app)
    response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "fr"},
        files={"file": ("lesson.png", _png_bytes(), "image/png")},
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["result"]["text"] == "Bonjour le monde"
    assert response.json()["result"]["language"] == "fr"



def test_ocr_endpoint_rejects_images_over_five_megabytes():
    client = TestClient(app)
    oversized = b"x" * (5 * 1024 * 1024 + 1)
    response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.png", oversized, "image/png")},
    )

    assert response.status_code == 413


def test_ocr_endpoint_reports_missing_optional_engine(monkeypatch):
    import backend.app.api.ocr as ocr_api

    def unavailable(image_bytes, language):
        from backend.app.services.ocr import OCRUnavailableError
        raise OCRUnavailableError("OCR engine is not installed.")

    monkeypatch.setattr(ocr_api, "extract_text", unavailable)
    client = TestClient(app)
    response = client.post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.png", _png_bytes(), "image/png")},
    )

    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]



def test_clean_recognized_lines_normalizes_spacing_and_unicode_only():
    lines = ["  Hello   world  ", "", "النَّبات   يحتاج  ٣٠٪ ماء", "La température est 20 °C."]

    assert clean_recognized_lines(lines) == [
        "Hello world",
        "النَّبات يحتاج ٣٠٪ ماء",
        "La température est 20 °C.",
    ]


def test_ocr_endpoint_rejects_images_with_too_many_pixels(monkeypatch):
    import backend.app.api.ocr as ocr_api

    class OversizedImage:
        format = "PNG"
        width = 5_001
        height = 5_000

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def verify(self):
            return None

    monkeypatch.setattr(ocr_api.Image, "open", lambda *args, **kwargs: OversizedImage())
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("large.png", b"synthetic-image", "image/png")},
    )

    assert response.status_code == 413
    assert "dimensions" in response.json()["detail"]


def test_ocr_endpoint_accepts_mime_parameters(monkeypatch):
    import backend.app.api.ocr as ocr_api

    monkeypatch.setattr(
        ocr_api,
        "extract_text",
        lambda image_bytes, language: {
            "text": "Test",
            "lines": ["Test"],
            "confidence": 0.9,
            "line_count": 1,
            "language": language,
        },
    )
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.png", _png_bytes(), "image/png; charset=binary")},
    )

    assert response.status_code == 200
    assert response.json()["result"]["text"] == "Test"


def test_ocr_engine_classifies_missing_paddle_runtime(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    class PaddleOCRWithoutRuntime:
        def __init__(self, **kwargs):
            raise ModuleNotFoundError("paddle runtime missing")

    monkeypatch.setitem(
        sys.modules,
        "paddleocr",
        SimpleNamespace(PaddleOCR=PaddleOCRWithoutRuntime),
    )
    ocr._engine.cache_clear()
    try:
        try:
            ocr._engine("en")
        except ocr.OCRUnavailableError as exc:
            assert "runtime is not installed" in str(exc)
        else:
            raise AssertionError("Expected a missing runtime error")
    finally:
        ocr._engine.cache_clear()


def test_ocr_endpoint_closes_upload_after_rejected_content_type():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.ocr import extract_image_text

    upload = UploadFile(
        filename="lesson.bin",
        file=BytesIO(b"not an image"),
        headers={"content-type": "application/octet-stream"},
    )

    try:
        asyncio.run(extract_image_text(language="en", file=upload))
    except HTTPException as error:
        assert error.status_code == 415
    else:
        raise AssertionError("Expected unsupported image content type")

    assert upload.file.closed


def test_ocr_endpoint_closes_upload_after_oversize_rejection():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.ocr import MAX_IMAGE_BYTES, extract_image_text

    upload = UploadFile(
        filename="lesson.png",
        file=BytesIO(b"x" * (MAX_IMAGE_BYTES + 1)),
        headers={"content-type": "image/png"},
    )

    try:
        asyncio.run(extract_image_text(language="en", file=upload))
    except HTTPException as error:
        assert error.status_code == 413
    else:
        raise AssertionError("Expected oversized image rejection")

    assert upload.file.closed


def test_ocr_endpoint_closes_upload_after_invalid_language():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.ocr import extract_image_text

    upload = UploadFile(
        filename="lesson.png",
        file=BytesIO(_png_bytes()),
        headers={"content-type": "image/png"},
    )

    try:
        asyncio.run(extract_image_text(language="es", file=upload))
    except HTTPException as error:
        assert error.status_code == 422
    else:
        raise AssertionError("Expected unsupported language")

    assert upload.file.closed


def test_ocr_endpoint_closes_empty_upload_after_rejection():
    import asyncio
    from io import BytesIO

    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from backend.app.api.ocr import extract_image_text

    upload = UploadFile(
        filename="empty.png",
        file=BytesIO(b""),
        headers={"content-type": "image/png"},
    )

    try:
        asyncio.run(extract_image_text(language="en", file=upload))
    except HTTPException as error:
        assert error.status_code == 400
    else:
        raise AssertionError("Expected empty image rejection")

    assert upload.file.closed


def test_ocr_endpoint_closes_upload_after_successful_extraction(monkeypatch):
    import asyncio
    from io import BytesIO

    from starlette.datastructures import UploadFile

    import backend.app.api.ocr as ocr_api
    from backend.app.api.ocr import extract_image_text

    monkeypatch.setattr(
        ocr_api,
        "_validate_image",
        lambda content, expected_format: None,
    )
    monkeypatch.setattr(
        ocr_api,
        "extract_text",
        lambda image_bytes, language: {
            "text": "A lesson",
            "lines": ["A lesson"],
            "confidence": 0.9,
            "line_count": 1,
            "language": language,
        },
    )
    upload = UploadFile(
        filename="lesson.png",
        file=BytesIO(_png_bytes()),
        headers={"content-type": "image/png"},
    )

    result = asyncio.run(extract_image_text(language="en", file=upload))

    assert result["ok"] is True
    assert result["result"]["text"] == "A lesson"
    assert upload.file.closed


def test_ocr_endpoint_rejects_mime_that_does_not_match_image_bytes():
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.jpg", _png_bytes(), "image/jpeg")},
    )

    assert response.status_code == 415
    assert "does not match" in response.json()["detail"]


def test_ocr_rejects_pillow_decompression_bomb(monkeypatch):
    import pytest
    from fastapi import HTTPException

    from backend.app.api.ocr import _validate_image

    def raise_decompression_bomb(_file):
        raise Image.DecompressionBombError("image exceeds Pillow safety limit")

    monkeypatch.setattr(Image, "open", raise_decompression_bomb)

    with pytest.raises(HTTPException) as error:
        _validate_image(b"image-bytes", "PNG")

    assert error.value.status_code == 413
    assert "dimensions" in error.value.detail


def test_ocr_rejects_image_above_pixel_limit(monkeypatch):
    import pytest
    from fastapi import HTTPException

    from backend.app.api.ocr import _validate_image

    class OversizedImage:
        format = "PNG"
        width = 5_001
        height = 5_000

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def verify(self):
            raise AssertionError("Oversized image must be rejected before verify")

    monkeypatch.setattr(Image, "open", lambda _file: OversizedImage())

    with pytest.raises(HTTPException) as error:
        _validate_image(b"image-bytes", "PNG")

    assert error.value.status_code == 413
    assert "dimensions" in error.value.detail


def test_ocr_rejects_malformed_image_payload():
    import pytest
    from fastapi import HTTPException

    from backend.app.api.ocr import _validate_image

    with pytest.raises(HTTPException) as error:
        _validate_image(b"not-a-real-image", "PNG")

    assert error.value.status_code == 400
    assert "not a valid image" in error.value.detail


def test_ocr_rejects_pillow_decompression_warning_as_error(monkeypatch):
    import pytest
    from fastapi import HTTPException

    from backend.app.api.ocr import _validate_image

    def raise_decompression_warning(_file):
        raise Image.DecompressionBombWarning("image exceeds configured warning limit")

    monkeypatch.setattr(Image, "open", raise_decompression_warning)

    with pytest.raises(HTTPException) as error:
        _validate_image(b"image-bytes", "PNG")

    assert error.value.status_code == 413
    assert "dimensions" in error.value.detail


def test_extract_text_passes_rgb_array_to_paddle_engine(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    calls = {}

    class FakeEngine:
        def predict(self, *, input):
            calls["input"] = input
            return [{
                "res": {
                    "rec_texts": ["  La cellule  ", "contient un noyau."],
                    "rec_scores": [0.9, 0.8],
                }
            }]

    monkeypatch.setitem(
        sys.modules,
        "numpy",
        SimpleNamespace(asarray=lambda image: "rgb-array"),
    )
    monkeypatch.setattr(ocr, "_engine", lambda language: FakeEngine())

    result = ocr.extract_text(_png_bytes(), "fr")

    assert calls["input"] == "rgb-array"
    assert result["text"] == "La cellule\ncontient un noyau."
    assert result["lines"] == ["La cellule", "contient un noyau."]
    assert result["confidence"] == 0.85
    assert result["language"] == "fr"


def test_extract_text_ignores_invalid_confidence_values():
    result = [{
        "res": {
            "rec_texts": ["valid", "nan", "too high", "negative", "infinite"],
            "rec_scores": [0.92, float("nan"), 1.5, -0.2, float("inf")],
        }
    }]

    texts, scores = _extract_text(result)

    assert texts == ["valid", "nan", "too high", "negative", "infinite"]
    assert scores == [0.92]


def test_extract_text_returns_empty_result_without_confidence(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    class EmptyEngine:
        def predict(self, *, input):
            return []

    monkeypatch.setitem(
        sys.modules,
        "numpy",
        SimpleNamespace(asarray=lambda image: "rgb-array"),
    )
    monkeypatch.setattr(ocr, "_engine", lambda language: EmptyEngine())

    result = ocr.extract_text(_png_bytes(), "ar")

    assert result == {
        "text": "",
        "lines": [],
        "confidence": None,
        "line_count": 0,
        "language": "ar",
    }


def test_extract_text_returns_no_confidence_when_all_scores_are_invalid(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    class InvalidScoreEngine:
        def predict(self, *, input):
            return [{
                "res": {
                    "rec_texts": ["النبات يحتاج إلى الماء."],
                    "rec_scores": [float("nan")],
                }
            }]

    monkeypatch.setitem(
        sys.modules,
        "numpy",
        SimpleNamespace(asarray=lambda image: "rgb-array"),
    )
    monkeypatch.setattr(ocr, "_engine", lambda language: InvalidScoreEngine())

    result = ocr.extract_text(_png_bytes(), "ar")

    assert result["text"] == "النبات يحتاج إلى الماء."
    assert result["lines"] == ["النبات يحتاج إلى الماء."]
    assert result["confidence"] is None
    assert result["line_count"] == 1

def test_extract_text_closes_converted_rgb_image_after_prediction(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    state = {"closed": False, "predicted": False}

    class ConvertedImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            state["closed"] = True
            return False

    class SourceImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def convert(self, mode):
            assert mode == "RGB"
            return ConvertedImage()

    class FakeEngine:
        def predict(self, *, input):
            assert state["closed"] is False
            state["predicted"] = True
            return [{"res": {"rec_texts": ["OCR"], "rec_scores": [0.9]}}]

    monkeypatch.setattr(ocr.Image, "open", lambda *_args, **_kwargs: SourceImage())
    monkeypatch.setitem(
        sys.modules,
        "numpy",
        SimpleNamespace(asarray=lambda image: "rgb-array"),
    )
    monkeypatch.setattr(ocr, "_engine", lambda language: FakeEngine())

    result = ocr.extract_text(b"synthetic-image-bytes", "en")

    assert result["text"] == "OCR"
    assert state["predicted"] is True
    assert state["closed"] is True

def test_extract_text_ignores_malformed_text_and_score_collections():
    assert _extract_text([{"res": {"rec_texts": "not-a-list", "rec_scores": [0.9]}}]) == ([], [])
    assert _extract_text([{"res": {"rec_texts": ["Bonjour"], "rec_scores": "not-a-list"}}]) == (["Bonjour"], [])

def test_extract_text_consumes_lazy_predictions_before_closing_image(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    state = {"closed": False, "yielded": False}

    class ConvertedImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            state["closed"] = True
            return False

    class SourceImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def convert(self, mode):
            assert mode == "RGB"
            return ConvertedImage()

    class LazyEngine:
        def predict(self, *, input):
            def results():
                assert state["closed"] is False
                state["yielded"] = True
                yield {"res": {"rec_texts": ["Image-backed OCR"], "rec_scores": [0.95]}}
            return results()

    monkeypatch.setattr(ocr.Image, "open", lambda *_args, **_kwargs: SourceImage())
    monkeypatch.setitem(
        sys.modules,
        "numpy",
        SimpleNamespace(asarray=lambda image: "rgb-array"),
    )
    monkeypatch.setattr(ocr, "_engine", lambda language: LazyEngine())

    result = ocr.extract_text(b"synthetic-image-bytes", "en")

    assert result["text"] == "Image-backed OCR"
    assert state["yielded"] is True
    assert state["closed"] is True

def test_extract_text_consumes_lazy_iterable_predictions_before_closing_image(monkeypatch):
    import sys
    from types import SimpleNamespace

    from backend.app.services import ocr

    state = {"closed": False, "iterated": False}

    class ConvertedImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            state["closed"] = True
            return False

    class SourceImage:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def convert(self, mode):
            assert mode == "RGB"
            return ConvertedImage()

    class LazyIterable:
        def __iter__(self):
            assert state["closed"] is False
            state["iterated"] = True
            yield {"res": {"rec_texts": ["Iterable OCR"], "rec_scores": [0.96]}}

    class LazyIterableEngine:
        def predict(self, *, input):
            return LazyIterable()

    monkeypatch.setattr(ocr.Image, "open", lambda *_args, **_kwargs: SourceImage())
    monkeypatch.setitem(
        sys.modules,
        "numpy",
        SimpleNamespace(asarray=lambda image: "rgb-array"),
    )
    monkeypatch.setattr(ocr, "_engine", lambda language: LazyIterableEngine())

    result = ocr.extract_text(b"synthetic-image-bytes", "en")

    assert result["text"] == "Iterable OCR"
    assert state["iterated"] is True
    assert state["closed"] is True

def test_ocr_endpoint_hides_raw_inference_exception(monkeypatch):
    import backend.app.api.ocr as ocr_api

    def fail_extraction(*_args):
        raise RuntimeError("private OCR engine trace and local image path")

    monkeypatch.setattr(ocr_api, "extract_text", fail_extraction)
    response = TestClient(app).post(
        "/api/v1/ocr/extract",
        data={"language": "en"},
        files={"file": ("lesson.png", _png_bytes(), "image/png")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Could not extract text from this image."
    assert "private OCR engine trace" not in response.text
    assert "local image path" not in response.text

