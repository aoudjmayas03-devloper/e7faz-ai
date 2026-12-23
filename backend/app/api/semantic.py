"""Optional semantic comparison endpoint."""
from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.app.services.semantic import assess_semantic_similarity

router = APIRouter(prefix="/api/v1/practice", tags=["Practice"])


class SemanticRequest(BaseModel):
    reference_text: str = Field(min_length=1, max_length=30_000)
    transcript: str = Field(min_length=1, max_length=30_000)
    language: str = Field(default="en", pattern="^(ar|fr|en)$")


@router.post("/semantic-check")
async def check_semantics(payload: SemanticRequest) -> dict:
    """Return advisory multilingual similarity; never a final correctness grade."""
    try:
        result = await run_in_threadpool(
            assess_semantic_similarity,
            payload.reference_text,
            payload.transcript,
            payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        message = str(exc)
        if "not installed" in message.lower() or "install backend/requirements-semantic.txt" in message.lower():
            detail = message
        else:
            detail = "Semantic model is unavailable or failed during inference."
        raise HTTPException(status_code=503, detail=detail) from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Semantic model could not be loaded.") from exc
    return {"ok": True, "result": result}
