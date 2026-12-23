"""Practice evaluation endpoint."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.evaluation import compare_transcripts

router = APIRouter(prefix="/api/v1/practice", tags=["Practice"])


class EvaluationRequest(BaseModel):
    reference_text: str = Field(min_length=1, max_length=30_000)
    transcript: str = Field(min_length=1, max_length=30_000)


@router.post("/evaluate")
async def evaluate_practice(payload: EvaluationRequest) -> dict:
    """Compare a learner transcript against the reviewed reference text."""
    try:
        result = compare_transcripts(payload.reference_text, payload.transcript)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"ok": True, "result": result}
