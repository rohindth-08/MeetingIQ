from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.rag import answer_question

router = APIRouter(prefix="/search", tags=["cross-meeting search"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    limit: int = Field(default=6, ge=1, le=12)


@router.post("/ask")
def ask_meetings(payload: AskRequest, db: Session = Depends(get_db)):
    try:
        return answer_question(db, payload.question.strip(), limit=payload.limit)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "Meeting search provider failed. Check API configuration and logs.") from exc
