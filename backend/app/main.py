from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database import get_db, engine, Base
from app.models import vault  # noqa: F401  (registers the tables)
from app.api.videos import router as videos_router
from app.api.resources import router as resources_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="VaultAvi")
app.include_router(videos_router)
app.include_router(resources_router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "error", "database": str(e)}