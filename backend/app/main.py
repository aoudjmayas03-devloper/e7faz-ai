import os
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.ocr import router as ocr_router
from backend.app.api.practice import router as practice_router
from backend.app.api.speech import router as speech_router
from backend.app.api.semantic import router as semantic_router
from backend.app.api.status import router as status_router

app = FastAPI(
    title="E7FAZ API",
    description="API for the E7FAZ memorization practice application.",
    version="0.3.0",
)

# Configure the deployed frontend origin(s) with a comma-separated environment variable.
# Local development origins are used only when no production value is provided.
_default_origins = "http://localhost:5173,http://127.0.0.1:5173"


def resolve_cors_origins(configured: str | None) -> list[str]:
    """Resolve exact browser origins and reject unsafe wildcard configuration."""
    raw_origins = configured if configured is not None else _default_origins
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    if "*" in origins:
        raise ValueError(
            "Wildcard CORS is disabled. Configure the exact trusted frontend origin(s)."
        )
    if not origins:
        raise ValueError("At least one exact CORS origin must be configured.")

    for origin in origins:
        parsed = urlsplit(origin)
        try:
            valid_port = parsed.port is None or 1 <= parsed.port <= 65535
        except ValueError:
            valid_port = False
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path
            or parsed.query
            or parsed.fragment
            or not valid_port
        ):
            raise ValueError(
                "Each CORS entry must be an exact http(s) origin "
                "without credentials, path, query, or fragment."
            )
    return origins


cors_origins = resolve_cors_origins(os.getenv("E7FAZ_CORS_ORIGINS"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(ocr_router)
app.include_router(practice_router)
app.include_router(speech_router)
app.include_router(semantic_router)
app.include_router(status_router)


@app.middleware("http")
async def add_privacy_and_security_headers(request, call_next):
    """Prevent sensitive API responses from being cached by browsers or proxies."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "e7faz-api"}
