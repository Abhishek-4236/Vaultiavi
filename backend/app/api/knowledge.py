import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.core.security import get_current_user
from app.models.vault import User
from app.schemas.rag import AskRequest
from app.services.rag_service import RagError, answer_question, index_vault
from app.api.auth import limiter

router = APIRouter(
    prefix="/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(get_current_user)],
)
search_router = APIRouter(prefix="/api/v1/search", tags=["knowledge search"])


def require_rag_api_key(
    x_vault_api_key: str | None = Header(default=None),
) -> None:
    if not settings.rag_api_key:
        raise HTTPException(
            status_code=503,
            detail="RAG_API_KEY is not configured; knowledge endpoints are disabled.",
        )
    if not x_vault_api_key or not secrets.compare_digest(
        x_vault_api_key.encode("utf-8"), settings.rag_api_key.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


@router.post("/ask", dependencies=[Depends(require_rag_api_key)])
def ask(req: AskRequest, user: User = Depends(get_current_user),
        db: Session = Depends(get_db)):
    try:
        return answer_question(db, user.id, req.question, req.top_k,
                               **req.model_dump(include={'platform', 'created_after'}, exclude_none=True))
    except RagError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/index", dependencies=[Depends(require_rag_api_key)])
def index(force: bool = Query(default=False),
          user: User = Depends(get_current_user),
          db: Session = Depends(get_db)):
    try:
        return index_vault(db, user.id, force=force)
    except RagError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@search_router.post("/ask")
@limiter.limit("10/minute")
def ask_search(request: Request, response: Response, req: AskRequest, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    try:
        return answer_question(db, user.id, req.question, req.top_k,
                               **req.model_dump(include={'platform', 'created_after'}, exclude_none=True))
    except RagError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
