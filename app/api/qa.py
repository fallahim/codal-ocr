from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import QARequest, QAResponse, QASource
from app.services.rag import answer_question

router = APIRouter(prefix="/api/qa", tags=["qa"])


@router.post("", response_model=QAResponse)
def ask(req: QARequest, db: Session = Depends(get_db)):
    answer, sources, mode = answer_question(
        db,
        req.question,
        report_id=req.report_id,
        use_llm=req.use_llm,
    )
    return QAResponse(
        question=req.question,
        answer=answer,
        sources=[QASource(**s) for s in sources],
        mode=mode,
    )
