from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.services.resource_service import save_video

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False)


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    def override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def _seed():
    now = datetime.now(timezone.utc)
    items = [{
        "name": "FastAPI", "resource_type": "github",
        "url": "https://github.com/tiangolo/fastapi",
        "description": "Web framework", "claim": "open source", "tags": ["python", "api"],
        "verification": {"status": "reachable", "reason": "ok",
                         "final_url": "https://github.com/tiangolo/fastapi", "checked_at": now},
        "claim_result": {"verdict": "supported", "confidence": 0.8,
                         "explanation": "MIT license", "quote": "License: MIT"},
        "evidence": [{"source_url": "https://github.com/tiangolo/fastapi",
                      "evidence_type": "github_metadata",
                      "evidence_text": "License: MIT", "collected_at": now}],
    }]
    db = TestingSession()
    save_video(db, "dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ", "en", "transcript", "A summary", items)
    db.close()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_list_and_status_mapping(client):
    _seed()
    data = client.get("/resources").json()
    assert len(data) == 1
    assert data[0]["verification_status"] == "verified"  # supported claim -> verified
    assert data[0]["tags"] == ["python", "api"] or set(data[0]["tags"]) == {"python", "api"}


def test_search_finds_by_tag_and_name(client):
    _seed()
    assert client.get("/search?q=python").json()["count"] == 1
    assert client.get("/search?q=fastapi").json()["count"] == 1
    assert client.get("/search?q=zzzzzz").json()["count"] == 0


def test_resource_detail_has_evidence(client):
    _seed()
    r = client.get("/resources/1").json()
    assert len(r["evidence"]) == 1


def test_not_found(client):
    assert client.get("/resources/9999").status_code == 404
    assert client.get("/videos/9999").status_code == 404


def test_invalid_url_on_process(client):
    r = client.post("/videos/process", json={"youtube_url": "hello"})
    assert r.status_code == 400