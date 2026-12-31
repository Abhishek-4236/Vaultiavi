from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base
from app.database import get_db
from app.core.security import get_current_user
from app.main import app
from app.models.vault import KnowledgeChunk, Resource, VerificationEvidence, Video, User
from app.api import knowledge as knowledge_api
from app.schemas.rag import AskRequest
from app.services import rag_service
from app.services.rag_service import answer_question, chunk_text, index_vault


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, autoflush=False)
    session = test_session()
    owner = User(email="rag-owner@example.test", password_hash="test-hash")
    session.add(owner)
    session.commit()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _vault_material(db):
    video = Video(
        user_id=1,
        youtube_video_id="dQw4w9WgXcQ",
        url="https://youtu.be/dQw4w9WgXcQ",
        summary="A lesson about building APIs.",
        transcript="FastAPI is a Python web framework for building APIs.",
    )
    resource = Resource(
        video=video,
        resource_type="tool",
        name="FastAPI",
        url="https://fastapi.tiangolo.com/",
        description="A Python framework for APIs.",
        verification_status="reachable",
    )
    resource.evidence.append(VerificationEvidence(
        source_url="https://fastapi.tiangolo.com/",
        evidence_type="page",
        evidence_text="FastAPI is a modern web framework for Python.",
    ))
    db.add(video)
    db.commit()


def test_chunk_text_splits_long_text_with_overlap():
    text = "one two three four five six seven eight nine ten " * 8
    chunks = chunk_text(text, max_chars=35, overlap=8)

    assert len(chunks) > 1
    assert all(len(chunk) <= 35 for chunk in chunks)
    assert any(chunks[index][-8:] in chunks[index + 1]
               for index in range(len(chunks) - 1))


def test_ask_request_rejects_blank_questions():
    with pytest.raises(ValueError):
        AskRequest(question="   ")


def test_rag_indexes_vault_and_returns_cited_sources(db, monkeypatch):
    _vault_material(db)
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    generation_prompts = []
    embedding_calls = []

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            batch = contents if isinstance(contents, list) else [contents]
            embedding_calls.append((batch, config.task_type))
            return SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=[1.0] + [0.0] * 767)
                    for _ in batch
                ]
            )

        def generate_content(self, *, model, contents, config):
            generation_prompts.append(contents)
            return SimpleNamespace(text="FastAPI is a Python API framework. [S1]")

    monkeypatch.setattr(
        rag_service.genai,
        "Client",
        lambda **kwargs: SimpleNamespace(models=FakeModels()),
    )

    result = answer_question(db, 1, "What is FastAPI?", top_k=5)

    assert "FastAPI is a Python API framework" in result["answer"]
    assert {source["source_type"] for source in result["sources"]} == {
        "video", "resource", "evidence",
    }
    assert all(source["excerpt"] for source in result["sources"])
    assert "[S1]" in generation_prompts[0]
    assert any(task == "RETRIEVAL_QUERY" for _, task in embedding_calls)
    assert result["index"]["sources_indexed"] == 3

    skipped = index_vault(db, 1)
    assert skipped == {
        "sources_indexed": 0,
        "sources_skipped": 3,
        "chunks_created": 0,
    }


def test_knowledge_endpoints_require_rag_api_key(monkeypatch):
    monkeypatch.setattr(settings, "rag_api_key", "test-secret")
    client = TestClient(app)

    response = client.post(
        "/knowledge/ask",
        json={"question": "What did I learn about FastAPI?"},
    )

    assert response.status_code == 401

    monkeypatch.setattr(settings, "rag_api_key", "")
    response = client.post(
        "/knowledge/ask",
        headers={"X-Vault-API-Key": "test-secret"},
        json={"question": "What did I learn about FastAPI?"},
    )
    assert response.status_code == 401


def test_knowledge_ask_returns_grounded_response_with_valid_key(monkeypatch):
    monkeypatch.setattr(settings, "rag_api_key", "test-secret")
    expected = {
        "question": "What did I learn about FastAPI?",
        "answer": "It is a Python API framework. [S1]",
        "sources": [{"id": "S1", "excerpt": "FastAPI is a framework."}],
        "index": {"sources_indexed": 0},
    }
    monkeypatch.setattr(
        knowledge_api,
        "answer_question",
        lambda db, user_id, question, top_k: expected,
    )
    app.dependency_overrides[get_current_user] = lambda: User(
        id=1, email="rag-owner@example.test", password_hash="test-hash"
    )

    response = TestClient(app).post(
        "/knowledge/ask",
        headers={"X-Vault-API-Key": "test-secret"},
        json={"question": "What did I learn about FastAPI?"},
    )

    assert response.status_code == 200
    assert response.json() == expected
    app.dependency_overrides.clear()


def test_empty_vault_needs_no_embedding_call(db, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")

    result = answer_question(db, 1, "What have I saved?")

    assert result["sources"] == []
    assert "does not contain" in result["answer"]


def test_index_is_scoped_to_the_requesting_user(db, monkeypatch):
    _vault_material(db)
    other = User(email="another-rag@example.test", password_hash="test-hash")
    db.add(other)
    db.commit()
    monkeypatch.setattr(settings, "gemini_api_key", "")

    result = index_vault(db, other.id)

    assert result == {
        "sources_indexed": 0,
        "sources_skipped": 0,
        "chunks_created": 0,
    }


def test_search_falls_back_to_saved_excerpts_without_gemini(db, monkeypatch):
    _vault_material(db)
    monkeypatch.setattr(settings, 'gemini_api_key', '')
    result = answer_question(db, 1, 'Find FastAPI')
    assert result['search_mode'] == 'keyword'
    assert result['sources'] and result['top_videos']
    assert all(source['excerpt'] for source in result['sources'])
    assert answer_question(db, 1, 'unrelatedxyz')['sources'] == []
    assert answer_question(db, 2, 'FastAPI')['sources'] == []


def test_index_removes_deleted_evidence_without_provider_access(db, monkeypatch):
    _vault_material(db)
    evidence = db.query(VerificationEvidence).one()
    db.add(KnowledgeChunk(
        user_id=1, source_type='evidence', source_id=evidence.id,
        video_id=evidence.resource.video_id, resource_id=evidence.resource_id,
        chunk_index=0, source_hash='a' * 64, label='Old evidence',
        content='Deleted evidence', embedding=[1.0] * 768,
    ))
    db.commit()
    db.delete(evidence)
    db.commit()
    # The remaining sources already have current hashes.
    for document in rag_service._source_documents(db, 1):
        db.add(KnowledgeChunk(
            user_id=1, source_type=document.source_type, source_id=document.source_id,
            video_id=document.video_id, resource_id=document.resource_id,
            chunk_index=0, source_hash=rag_service._source_hash(document),
            label=document.label, content=document.content, embedding=[1.0] * 768,
        ))
    db.commit()
    monkeypatch.setattr(settings, 'gemini_api_key', '')
    assert index_vault(db, 1)['sources_indexed'] == 0
    assert db.query(KnowledgeChunk).filter_by(source_type='evidence').count() == 0
