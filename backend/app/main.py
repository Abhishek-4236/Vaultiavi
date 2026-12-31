from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import settings
from app.database import get_db
from app.models import vault  # noqa: F401 (registers model metadata)
from app.api.auth import router as auth_router
from app.api.auth import limiter as auth_limiter
from app.api.intake import router as intake_router
from app.api.vault import router as vault_router
from app.api.videos import router as videos_router
from app.api.resources import router as resources_router
from app.api.knowledge import router as knowledge_router
from app.api.knowledge import search_router as knowledge_search_router

app = FastAPI(title="VaultAvi")
app.state.limiter = auth_limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Vault-API-Key"],
)


@app.middleware("http")
async def security_and_size_headers(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.max_request_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"error": {
                        "code": "request_too_large",
                        "message": "Request exceeds the configured size limit.",
                    }},
                )
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"error": {
                    "code": "invalid_content_length",
                    "message": "Invalid Content-Length header.",
                }},
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"error": {"code": "rate_limited", "message": "Too many requests."}},
    )


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={"error": {
            "code": "http_error",
            "message": detail,
        }},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {
            "code": "validation_error",
            "message": "Request validation failed.",
        }},
    )

app.include_router(auth_router)
app.include_router(intake_router)
app.include_router(vault_router)
app.include_router(videos_router)
app.include_router(resources_router)
app.include_router(knowledge_router)
app.include_router(knowledge_search_router)
app.include_router(videos_router, prefix="/api/v1")
app.include_router(resources_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database is unavailable.")