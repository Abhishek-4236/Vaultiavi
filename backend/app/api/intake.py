import hashlib
import secrets
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.auth import limiter
from app.config import settings
from app.core.security import get_current_user
from app.database import get_db
from app.models.vault import Collection, User, Video, VideoJob
from app.schemas.jobs import IntakeResponse, JobResponse, LinkIntakeRequest
from app.services.video_job_service import (
    allowed_public_video_url,
    process_video_job,
)
from app.utils.url_validator import extract_video_id

router = APIRouter(prefix="/api/v1", tags=["video intake"])
_ALLOWED_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
}


def _job_response(job: VideoJob) -> JobResponse:
    return JobResponse(
        job_id=job.id,
        status=job.status,
        current_step=job.current_step,
        percent=job.progress,
        video_id=job.video_id,
        error=job.error_message,
        created_at=job.created_at,
    )


@router.post("/videos/upload", response_model=IntakeResponse, status_code=202)
@limiter.limit("3/minute")
async def upload_video(request: Request, response: Response,
                       background_tasks: BackgroundTasks,
                       file: UploadFile = File(...),
                       save_to_collection: int | None = None,
                       custom_name: str | None = None,
                       user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    if save_to_collection is not None:
        collection = db.query(Collection).filter(
            Collection.id == save_to_collection,
            Collection.user_id == user.id,
        ).first()
        if not collection:
            raise HTTPException(status_code=404, detail="Collection not found.")
    suffix = Path(file.filename or "").suffix.lower()
    expected_type = _ALLOWED_TYPES.get(suffix)
    if not expected_type or file.content_type != expected_type:
        raise HTTPException(
            status_code=415,
            detail="Upload must be an MP4, MOV, or WebM video with a matching content type.",
        )

    destination = Path(settings.upload_directory).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / f"{secrets.token_hex(24)}{suffix}"
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("xb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise HTTPException(status_code=413, detail="Uploaded video exceeds the size limit.")
                digest.update(chunk)
                output.write(chunk)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="Uploaded video is empty.")

    file_hash = digest.hexdigest()
    duplicate = db.query(Video).filter(
        Video.user_id == user.id,
        Video.file_sha256 == file_hash,
    ).first()
    job = VideoJob(
        user_id=user.id,
        collection_id=save_to_collection,
        custom_name=custom_name or Path(file.filename or "Uploaded video").stem[:200],
        file_path=None if duplicate else str(path),
        file_sha256=file_hash,
        status="completed" if duplicate else "queued",
        current_step="duplicate_found" if duplicate else "queued",
        progress=100 if duplicate else 0,
        video_id=duplicate.id if duplicate else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    if duplicate:
        path.unlink(missing_ok=True)
    else:
        background_tasks.add_task(process_video_job, job.id)
    return IntakeResponse(job_id=job.id, status=job.status, duplicate=bool(duplicate))


@router.post("/videos/link", response_model=IntakeResponse, status_code=202)
@limiter.limit("3/minute")
def submit_video_link(request: Request, response: Response,
                      payload: LinkIntakeRequest,
                      background_tasks: BackgroundTasks,
                      user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    return queue_video_link(payload, background_tasks, user, db)


def queue_video_link(payload: LinkIntakeRequest, background_tasks: BackgroundTasks,
                     user: User, db: Session):
    normalized_url = str(payload.url)
    allowed, platform, _host = allowed_public_video_url(normalized_url)
    if not allowed:
        raise HTTPException(
            status_code=422,
            detail="Only public YouTube videos/Shorts and Instagram Reels links are supported.",
        )
    if payload.save_to_collection is not None:
        collection = db.query(Collection).filter(
            Collection.id == payload.save_to_collection,
            Collection.user_id == user.id,
        ).first()
        if not collection:
            raise HTTPException(status_code=404, detail="Collection not found.")
    parsed = urlparse(normalized_url)
    platform_id = (
        parsed.path.rstrip("/").split("/")[-1]
        if platform == "instagram"
        else extract_video_id(normalized_url)
    )
    if not platform_id:
        raise HTTPException(status_code=422, detail="Could not identify the video in this link.")
    if platform == 'instagram':
        platform_id = f'instagram:{platform_id}'

    duplicate = db.query(Video).filter(
        Video.user_id == user.id,
        Video.platform == platform,
        Video.youtube_video_id == platform_id,
    ).first()
    job = VideoJob(
        user_id=user.id,
        collection_id=payload.save_to_collection,
        custom_name=payload.custom_name,
        analyze_visuals=payload.analyze_visuals,
        language=payload.language,
        input_url=normalized_url,
        status="completed" if duplicate else "queued",
        current_step="duplicate_found" if duplicate else "queued",
        progress=100 if duplicate else 0,
        video_id=duplicate.id if duplicate else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    if not duplicate:
        background_tasks.add_task(process_video_job, job.id)
    return IntakeResponse(job_id=job.id, status=job.status, duplicate=bool(duplicate))


@router.post('/content/analyze', response_model=IntakeResponse, status_code=202)
@limiter.limit("3/minute")
def analyze_content(request: Request, response: Response, payload: LinkIntakeRequest,
                    background_tasks: BackgroundTasks,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.web_content_service import canonical_url, web_id
    from app.services.verification_service import check_safety

    url = canonical_url(str(payload.url))
    allowed, _, _ = allowed_public_video_url(url)
    if allowed:
        return queue_video_link(payload, background_tasks, user, db)
    parsed = urlparse(url)
    if parsed.username or parsed.password or parsed.port not in (None, 80, 443):
        raise HTTPException(status_code=422, detail='Use a public HTTP or HTTPS URL without credentials.')
    safe, _status, reason = check_safety(url)
    if not safe:
        raise HTTPException(status_code=422, detail=reason)
    if payload.save_to_collection is not None and not db.query(Collection).filter(
        Collection.id == payload.save_to_collection, Collection.user_id == user.id
    ).first():
        raise HTTPException(status_code=404, detail='Collection not found.')
    duplicate = db.query(Video).filter(
        Video.user_id == user.id, Video.youtube_video_id == web_id(url)
    ).first()
    job = VideoJob(user_id=user.id, input_url=url, custom_name=payload.custom_name,
                   collection_id=payload.save_to_collection, status='completed' if duplicate else 'queued',
                   current_step='duplicate_found' if duplicate else 'queued',
                   progress=100 if duplicate else 0, video_id=duplicate.id if duplicate else None)
    db.add(job)
    db.commit()
    db.refresh(job)
    if not duplicate:
        background_tasks.add_task(process_video_job, job.id)
    return IntakeResponse(job_id=job.id, status=job.status, duplicate=bool(duplicate))


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: int, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    job = db.query(VideoJob).filter(
        VideoJob.id == job_id,
        VideoJob.user_id == user.id,
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return _job_response(job)
