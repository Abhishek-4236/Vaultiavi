from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models.vault import User, VideoJob
from app.schemas.resource import ExtractedResource, ExtractionResult, clean_conclusion
from app.services.web_content_service import canonical_url, web_id, run_web_analysis
from app.services import web_content_service
from app.services import video_job_service
from app.services.extraction_service import ExtractionError


def test_conclusion_cleanup_removes_sentence_and_phrase_loops():
    sentence = 'The source describes a startup credit program.'
    assert clean_conclusion(f'{sentence} {sentence}') == sentence
    loop = 'Eligible startups can apply after reviewing the program terms carefully'
    cleaned = clean_conclusion(f'{loop} {loop} {loop}')
    assert cleaned == loop
    assert ExtractionResult(conclusion=f'{loop} {loop}').conclusion == loop


def test_conclusion_cleanup_preserves_normal_text_and_caps_length():
    normal = 'The video explains how to apply. Eligibility still needs confirmation.'
    assert clean_conclusion(normal) == normal
    cleaned = clean_conclusion('word ' * 500)
    assert len(cleaned.split()) <= 35
    assert cleaned.endswith('…')


def test_web_identity_removes_tracking():
    a = 'https://example.org/article?utm_source=mail&part=2#section'
    b = 'https://example.org/article?part=2'
    assert canonical_url(a) == b
    assert web_id(a) == web_id(b)
    assert web_id(b) != web_id('https://example.org/article?part=3')


def test_web_analysis_saves_primary_source_and_structured_summary(monkeypatch, tmp_path):
    monkeypatch.setattr(web_content_service, 'fetch_text', lambda *a, **k: 'A public article about useful tools.')
    monkeypatch.setattr(web_content_service, 'extract_resources', lambda *a: ExtractionResult(
        title='Public article', summary='Useful tools explained.', purpose='Explain tools',
        steps=['Read the guide'], content_type='article',
        resources=[ExtractedResource(name='Invented', url='https://invented.example/')]))
    monkeypatch.setattr(web_content_service, 'discover_sources', lambda *a: None)
    monkeypatch.setattr(web_content_service, 'enrich_independent', lambda *a: None)
    def collect(item):
        return {**item.model_dump(), 'verification': {
            'status': 'reachable' if item.url else 'no_url', 'reason': 'test',
            'checked_at': datetime.now(timezone.utc)}}
    monkeypatch.setattr(video_job_service, '_collect_resource', collect)
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = User(email='test@example.test', password_hash='test')
        db.add(user)
        db.flush()
        job = VideoJob(user_id=user.id, input_url='https://example.org/article')
        db.add(job)
        db.commit()
        run_web_analysis(db, job, tmp_path)
        assert job.video.platform == 'website'
        assert job.video.analysis_metadata['purpose'] == 'Explain tools'
        assert job.video.resources[0].url == job.input_url
        assert job.video.resources[1].url is None
    engine.dispose()


def test_unavailable_ai_preserves_only_real_page_text(monkeypatch, tmp_path):
    monkeypatch.setattr(web_content_service, 'fetch_text', lambda *a, **k: 'A public guide to Python packaging and tools.')
    def unavailable(*args):
        raise ExtractionError('unavailable')
    monkeypatch.setattr(web_content_service, 'extract_resources', unavailable)
    monkeypatch.setattr(web_content_service, 'discover_sources', lambda *a: None)
    monkeypatch.setattr(web_content_service, 'enrich_independent', lambda *a: None)
    monkeypatch.setattr(video_job_service, '_collect_resource', lambda item: {
        **item.model_dump(), 'verification': {'status': 'reachable', 'reason': 'test',
                                               'checked_at': datetime.now(timezone.utc)}})
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = User(email='fallback@example.test', password_hash='test')
        db.add(user); db.flush()
        job = VideoJob(user_id=user.id, input_url='https://example.org/guide')
        db.add(job); db.commit()
        run_web_analysis(db, job, tmp_path)
        assert job.video.summary == 'A public guide to Python packaging and tools.'
        assert job.video.processing_steps['gemini'] == 'unavailable'
        assert job.video.warnings and len(job.video.resources) == 1
        assert job.video.resources[0].claim is None
    engine.dispose()
