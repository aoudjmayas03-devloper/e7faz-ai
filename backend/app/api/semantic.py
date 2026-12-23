"""Optional semantic comparison endpoint."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.semantic import semantic_check

router = APIRouter(prefix="/api/v1/practice", tags=["Practice"])


class SemanticRequest(BaseModel):
    reference_text: str = Field(min_length=1, max_length=30_000)
    transcript: str = Field(min_length=1, max_length=30_000)


@router.post("/semantic-check")
async def check_semantics(payload: SemanticRequest) -> dict:
    """Return advisory multilingual similarity; never a final correctness grade."""
    try:
        result = semantic_check(payload.reference_text, payload.transcript)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (ImportError, OSError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Optional semantic model unavailable. Install backend/requirements-semantic.txt.",
        ) from exc
    return {"ok": True, "result": result}
