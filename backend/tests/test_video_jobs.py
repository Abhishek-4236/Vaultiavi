import subprocess
from types import SimpleNamespace

import pytest

from app.services.video_job_service import VideoProcessingError, validate_media_file


def test_validate_media_file_requires_video_stream(monkeypatch, tmp_path):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout='{"format":{"duration":"12.5"},"streams":[{"codec_type":"video"}]}'
        ),
    )

    assert validate_media_file(tmp_path / "sample.mp4") == 12.5


def test_validate_media_file_rejects_audio_only_file(monkeypatch, tmp_path):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout='{"format":{"duration":"12.5"},"streams":[{"codec_type":"audio"}]}'
        ),
    )

    with pytest.raises(VideoProcessingError, match="video stream"):
        validate_media_file(tmp_path / "sample.mp4")


def test_youtube_job_uses_explicit_caption_fallback(monkeypatch, tmp_path):
    from app.services import video_job_service as service

    job = SimpleNamespace(id=12, status='queued', input_url='https://youtube.com/shorts/abcdefghijk', analyze_visuals=True, language='en')
    db = SimpleNamespace(get=lambda *args: job, close=lambda: None)
    monkeypatch.setattr(service, 'SessionLocal', lambda: db)
    monkeypatch.setattr(service.settings, 'upload_directory', str(tmp_path))
    monkeypatch.setattr(service, '_update_job', lambda *args: None)
    def failed_download(*args):
        raise VideoProcessingError('download failed')
    monkeypatch.setattr(service, '_download_public_link', failed_download)
    metadata = {'id': 'abcdefghijk', '_captions': 'Public captions'}
    monkeypatch.setattr(service, '_youtube_caption_fallback', lambda *args: metadata)
    calls = []
    monkeypatch.setattr(service, '_run_analysis', lambda *args: calls.append(args))
    service._process_job(12)
    assert calls[0][2] is None
    assert calls[0][3] == metadata
    assert calls[0][4] == 'youtube'


def test_youtube_prefers_captions_without_download(monkeypatch, tmp_path):
    from app.services import video_job_service as service
    job = SimpleNamespace(id=13, status='queued', input_url='https://youtube.com/shorts/abcdefghijk', analyze_visuals=False, language='en')
    db = SimpleNamespace(get=lambda *args: job, close=lambda: None)
    monkeypatch.setattr(service, 'SessionLocal', lambda: db)
    monkeypatch.setattr(service.settings, 'upload_directory', str(tmp_path))
    monkeypatch.setattr(service, '_update_job', lambda *args: None)
    monkeypatch.setattr(service, '_youtube_caption_fallback', lambda *args: {'id': 'abcdefghijk', '_captions': 'Public captions'})
    def unexpected_download(*args):
        raise AssertionError('Caption-first jobs should not download media')
    monkeypatch.setattr(service, '_download_public_link', unexpected_download)
    calls = []
    monkeypatch.setattr(service, '_run_analysis', lambda *args: calls.append(args))
    service._process_job(13)
    assert calls[0][2] is None
    assert calls[0][3]['_transcript_first'] is True


def test_silent_video_checks_visible_links_without_inventing_cover(monkeypatch, tmp_path):
    from datetime import datetime, timezone
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.database import Base
    from app.models.vault import User, VideoJob
    from app.schemas.resource import ExtractionResult, VisualReview, VisibleLink
    from app.services import video_job_service as service

    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    monkeypatch.setattr(service, '_transcribe_audio_with_segments',
                        lambda *args: (_ for _ in ()).throw(VideoProcessingError('No audio')))
    monkeypatch.setattr(service, '_sample_visual_frames', lambda *args: [(0.0, b'image')])
    monkeypatch.setattr(service, '_ocr_keyframes', lambda *args: (
        'https://github.com/owner/repo', None, []))
    monkeypatch.setattr(service, 'extract_resources', lambda *args: ExtractionResult(
        link_request='follow_or_comment',
        visual_review=VisualReview(
            cover_vs_video='consistent', speech_vs_captions='consistent',
            visible_links=[VisibleLink(timestamp_seconds=0, url='https://example.org'),
                           VisibleLink(timestamp_seconds=99, url='https://example.com')],
        )))
    def collect(item):
        return {**item.model_dump(), 'verification': {
            'status': 'reachable', 'reason': 'test', 'checked_at': datetime.now(timezone.utc)}}
    monkeypatch.setattr(service, '_collect_resource', collect)
    with Session(engine) as db:
        user = User(email='test@example.test', password_hash='test')
        db.add(user)
        db.flush()
        job = VideoJob(user_id=user.id, file_sha256='test')
        db.add(job)
        db.commit()
        service._run_analysis(db, job, tmp_path / 'silent.mp4', {}, 'upload', tmp_path)
        metadata = job.video.analysis_metadata
        assert metadata['visual_review']['cover_vs_video'] == 'not_checked'
        assert metadata['visual_review']['speech_vs_captions'] == 'not_checked'
        assert metadata['link_request'] == 'follow_or_comment'
        assert metadata['detected_link_count'] == 2
        assert job.video.resources[0].url_source == 'on_screen'
        assert job.video.resources[0].verification_status == 'not_verified'
        assert job.video.resources[1].claim is None
        assert len(metadata['visual_review']['visible_links']) == 1
    engine.dispose()
