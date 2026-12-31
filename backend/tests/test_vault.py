from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.core.security import get_current_user
from app.main import app
from app.models.vault import User, VideoJob
from app.api import intake
from app.config import settings
from app.services.resource_service import save_video

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False)


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    setup = TestingSession()
    owner = User(email="owner@example.test", password_hash="test-hash")
    setup.add(owner)
    setup.commit()
    setup.refresh(owner)
    setup.close()

    def override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[get_current_user] = lambda: owner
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
                      "evidence_type": "github_readme",
                      "evidence_text": "License: MIT", "collected_at": now}],
    }]
    db = TestingSession()
    save_video(
        db, "dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ",
        "en", "transcript", "A summary", items, user_id=1,
    )
    db.close()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_list_and_status_mapping(client):
    _seed()
    data = client.get("/resources").json()
    assert len(data) == 1
    assert data[0]["verification_status"] == "verified"  # supported claim -> verified
    assert data[0]["tags"] == ["python", "api"] or set(data[0]["tags"]) == {"python", "api"}


def test_reachability_and_missing_url_do_not_verify_claims(client):
    db = TestingSession()
    now = datetime.now(timezone.utc)
    items = [
        {"name": "Reachable", "resource_type": "other",
         "verification": {"status": "reachable", "reason": "HTTP 200", "checked_at": now}},
        {"name": "No link", "resource_type": "other",
         "verification": {"status": "no_url", "reason": "No URL", "checked_at": now}},
    ]
    save_video(db, "test-video", "", "en", "transcript", "summary", items, user_id=1)
    db.close()
    statuses = {r["name"]: r["verification_status"] for r in client.get("/resources").json()}
    assert statuses == {"Reachable": "not_verified", "No link": "needs_review"}


def test_editing_claim_resets_verdict_and_blocks_private_source(client):
    _seed()
    response = client.patch('/api/v1/resources/1', json={'claim': 'Free for everyone'})
    assert response.status_code == 200
    assert response.json()['verification_status'] == 'needs_review'
    assert response.json()['claim_quote'] is None
    assert client.patch('/api/v1/resources/1', json={'url': 'https://127.0.0.1/'}).status_code == 422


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


def test_vault_routes_reject_missing_authentication():
    response = TestClient(app).get("/resources")
    assert response.status_code == 401


def test_another_user_cannot_read_owner_video_or_resources(client):
    _seed()
    db = TestingSession()
    other = User(email="other@example.test", password_hash="test-hash")
    db.add(other)
    db.commit()
    db.refresh(other)
    app.dependency_overrides[get_current_user] = lambda: other

    assert client.get("/resources").json() == []
    assert client.get("/search?q=FastAPI").json()["count"] == 0
    assert client.get("/resources/1").status_code == 404
    assert client.get("/videos/1").status_code == 404

    db.close()


def test_owner_can_create_collection_edit_export_and_delete_resource(client):
    _seed()
    created = client.post("/api/v1/collections", json={"name": "Useful tools"})
    assert created.status_code == 201
    collection_id = created.json()["id"]

    added = client.post(
        f"/api/v1/collections/{collection_id}/resources/1"
    )
    assert added.status_code == 204
    assert client.get(f"/api/v1/collections/{collection_id}").json()[
        "resource_ids"
    ] == [1]
    filtered = client.get(
        f"/api/v1/vault/resources?category=github_repo&collection_id={collection_id}"
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    updated = client.patch(
        "/api/v1/resources/1",
        json={"name": "FastAPI framework", "tags": ["python"], "is_favorite": True},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "FastAPI framework"
    assert updated.json()["is_favorite"] is True
    assert client.get("/api/v1/export.json").json()["resources"][0]["id"] == 1
    assert "FastAPI framework" in client.get("/api/v1/export.csv").text
    assert client.get("/api/v1/stats").json()["total_resources"] == 1

    assert client.delete("/api/v1/resources/1").status_code == 204
    assert client.get(f"/api/v1/collections/{collection_id}").json()[
        "resource_ids"
    ] == []


def test_public_link_job_is_owned_and_pollable(client, monkeypatch):
    monkeypatch.setattr(intake, "process_video_job", lambda job_id: None)
    response = client.post(
        "/api/v1/videos/link",
        json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    assert client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "queued"

    db = TestingSession()
    other = User(email="job-other@example.test", password_hash="test-hash")
    db.add(other)
    db.commit()
    db.refresh(other)
    app.dependency_overrides[get_current_user] = lambda: other
    assert client.get(f"/api/v1/jobs/{job_id}").status_code == 404
    db.close()


def test_upload_rejects_mismatched_media_type(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_directory", str(tmp_path))
    response = client.post(
        "/api/v1/videos/upload",
        files={"file": ("sample.mp4", b"not a video", "text/plain")},
    )
    assert response.status_code == 415
    assert list(tmp_path.iterdir()) == []


def test_upload_creates_private_queued_job(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_directory", str(tmp_path))
    monkeypatch.setattr(intake, "process_video_job", lambda job_id: None)
    response = client.post(
        "/api/v1/videos/upload",
        files={"file": ("sample.mp4", b"video-bytes", "video/mp4")},
        data={"custom_name": "Test upload"},
    )

    assert response.status_code == 202
    job = client.get(f"/api/v1/jobs/{response.json()['job_id']}").json()
    assert job["status"] == "queued"
    saved_files = list(tmp_path.iterdir())
    assert len(saved_files) == 1
    assert saved_files[0].name != "sample.mp4"
    saved_files[0].unlink()


def test_link_rejects_private_or_unapproved_platform(client):
    response = client.post(
        "/api/v1/videos/link",
        json={"url": "https://example.com/reel/123"},
    )
    assert response.status_code == 422


def test_invalid_url_on_process(client):
    r = client.post("/videos/process", json={"youtube_url": "hello"})
    assert r.status_code == 400
