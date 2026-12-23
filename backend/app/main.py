import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.ocr import router as ocr_router
from backend.app.api.practice import router as practice_router
from backend.app.api.speech import router as speech_router
from backend.app.api.semantic import router as semantic_router

app = FastAPI(
    title="E7FAZ API",
    description="API for the E7FAZ memorization practice application.",
    version="0.3.0",
)

# Configure the deployed frontend origin(s) with a comma-separated environment variable.
# Local development origins are used only when no production value is provided.
_default_origins = "http://localhost:5173,http://127.0.0.1:5173"
cors_origins = [
    origin.strip()
    for origin in os.getenv("E7FAZ_CORS_ORIGINS", _default_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)

app.include_router(ocr_router)
app.include_router(practice_router)
app.include_router(speech_router)
app.include_router(semantic_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "e7faz-api"}
