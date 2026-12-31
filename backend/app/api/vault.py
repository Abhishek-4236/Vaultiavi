import csv
import io
from pathlib import Path

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import get_current_user
from app.database import get_db
from app.models.vault import (
    Collection,
    Resource,
    Tag,
    User,
    Video,
    VerificationEvidence,
    VerificationRun,
    collection_resources,
)
from app.schemas.vault import (
    CollectionCreate,
    CollectionResponse,
    CollectionUpdate,
    JobStatusResponse,
    ResourcePage,
    ResourceUpdate,
)
from app.services.resource_service import resource_to_dict
from app.services.resource_service import _get_tag
from app.services.search_service import resource_keyword_filter
from app.schemas.evidence import EvidenceItem
from app.schemas.resource import ExtractedResource
from app.services.confidence_service import verification_confidence, scam_signals, has_strong_caution
from app.services.evidence_service import collect_evidence, judge_claim, has_official_quote
from app.services.verification_service import verify_resource
from app.services.verification_service import _now, check_safety

router = APIRouter(prefix="/api/v1", tags=["vault management"])


def _owned_resource(db: Session, user_id: int, resource_id: int) -> Resource:
    resource = (
        db.query(Resource)
        .join(Video)
        .filter(Resource.id == resource_id, Video.user_id == user_id)
        .first()
    )
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found.")
    return resource


def _owned_collection(db: Session, user_id: int, collection_id: int) -> Collection:
    collection = db.query(Collection).filter(
        Collection.id == collection_id,
        Collection.user_id == user_id,
    ).first()
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return collection


def _collection_dict(collection: Collection) -> dict:
    return {
        "id": collection.id,
        "name": collection.name,
        "created_at": collection.created_at,
        "resource_ids": [resource.id for resource in collection.resources],
    }


def _remove_private_file(raw_path: str | None) -> None:
    if not raw_path:
        return
    upload_root = Path(settings.upload_directory).resolve()
    path = Path(raw_path).resolve()
    if upload_root not in path.parents:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        raise HTTPException(status_code=500, detail="Could not remove stored video file.")


@router.post("/collections", response_model=CollectionResponse, status_code=201)
def create_collection(payload: CollectionCreate, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    collection = Collection(user_id=user.id, name=payload.name.strip())
    if not collection.name:
        raise HTTPException(status_code=422, detail="Collection name cannot be blank.")
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return _collection_dict(collection)


@router.get("/collections", response_model=list[CollectionResponse])
def list_collections(user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    return [
        _collection_dict(item)
        for item in db.query(Collection)
        .filter(Collection.user_id == user.id)
        .order_by(Collection.name)
        .all()
    ]


@router.get("/collections/{collection_id}", response_model=CollectionResponse)
def get_collection(collection_id: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    return _collection_dict(_owned_collection(db, user.id, collection_id))


@router.patch("/collections/{collection_id}", response_model=CollectionResponse)
def rename_collection(collection_id: int, payload: CollectionUpdate,
                      user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    collection = _owned_collection(db, user.id, collection_id)
    collection.name = payload.name.strip()
    if not collection.name:
        raise HTTPException(status_code=422, detail="Collection name cannot be blank.")
    db.commit()
    db.refresh(collection)
    return _collection_dict(collection)


@router.delete("/collections/{collection_id}", status_code=204)
def delete_collection(collection_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    collection = _owned_collection(db, user.id, collection_id)
    db.delete(collection)
    db.commit()
    return Response(status_code=204)


@router.post("/collections/{collection_id}/resources/{resource_id}", status_code=204)
def add_resource_to_collection(collection_id: int, resource_id: int,
                               user: User = Depends(get_current_user),
                               db: Session = Depends(get_db)):
    collection = _owned_collection(db, user.id, collection_id)
    resource = _owned_resource(db, user.id, resource_id)
    if resource not in collection.resources:
        collection.resources.append(resource)
        db.commit()
    return Response(status_code=204)


@router.delete("/collections/{collection_id}/resources/{resource_id}", status_code=204)
def remove_resource_from_collection(collection_id: int, resource_id: int,
                                    user: User = Depends(get_current_user),
                                    db: Session = Depends(get_db)):
    collection = _owned_collection(db, user.id, collection_id)
    resource = _owned_resource(db, user.id, resource_id)
    if resource in collection.resources:
        collection.resources.remove(resource)
        db.commit()
    return Response(status_code=204)


@router.patch("/resources/{resource_id}")
def update_resource(resource_id: int, payload: ResourceUpdate,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    resource = _owned_resource(db, user.id, resource_id)
    values = payload.model_dump(exclude_unset=True)
    tags = values.pop("tags", None)
    if values.pop('confirm_source', False):
        if not resource.url:
            raise HTTPException(status_code=422, detail='No source to confirm.')
        resource.url_source = ('confirmed_discovered' if resource.url_source == 'discovered'
                               else 'confirmed_official')
        resource.verification_status = 'needs_review'
        resource.verification_notes = 'Source confirmed. Re-verify the claim.'
    if values.get('url') is not None:
        url = str(values['url'])
        from urllib.parse import urlparse
        parsed = urlparse(url)
        if parsed.username or parsed.password:
            raise HTTPException(status_code=422, detail='Links cannot contain credentials.')
        safe, _status, reason = check_safety(url)
        if not safe:
            raise HTTPException(status_code=422, detail=reason)
        values['url'] = url
    if any(key in values and values[key] != getattr(resource, key) for key in ('url', 'claim')):
        if 'url' in values and values['url'] != resource.url:
            resource.url_source = 'user' if values['url'] else None
        resource.verification_status = 'needs_review'
        resource.verification_notes = 'Source or claim changed. Re-verify this resource.'
        resource.verified_url = None
        resource.confidence_score = None
        resource.claim_verdict = None
        resource.claim_explanation = None
        resource.claim_quote = None
        resource.last_checked_at = None
    for key, value in values.items():
        setattr(resource, key, value)
    if tags is not None:
        resource.tags = []
        for name in tags:
            tag = _get_tag(db, name)
            if tag and tag not in resource.tags:
                resource.tags.append(tag)
    db.commit()
    db.refresh(resource)
    return resource_to_dict(resource, with_evidence=True)


@router.delete("/resources/{resource_id}", status_code=204)
def delete_resource(resource_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    resource = _owned_resource(db, user.id, resource_id)
    db.delete(resource)
    db.commit()
    return Response(status_code=204)


@router.get("/resources/{resource_id}/verification-runs")
def verification_runs(resource_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    resource = _owned_resource(db, user.id, resource_id)
    return [
        {
            "id": run.id,
            "label": run.label,
            "confidence": run.confidence,
            "explanation": run.explanation,
            "evidence": run.evidence_snapshot,
            "created_at": run.created_at,
        }
        for run in db.query(VerificationRun)
        .filter(VerificationRun.resource_id == resource.id)
        .order_by(VerificationRun.created_at.desc())
        .all()
    ]


@router.post("/resources/{resource_id}/reverify")
@router.post("/resources/{resource_id}/verify")
def reverify_resource(resource_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    resource = _owned_resource(db, user.id, resource_id)
    checked = verify_resource(ExtractedResource(
        name=resource.name,
        resource_type="other",
        url=resource.url,
        description=resource.description or "",
        claim=resource.claim,
    ))
    evidence = (
        collect_evidence(resource.url)
        if resource.url and checked.status == "reachable"
        else []
    )
    if resource.claim:
        from app.services.discovery_service import independent_evidence
        evidence.extend(independent_evidence(resource.name, resource.url))
    verdict = judge_claim(resource.claim, evidence) if resource.claim else None
    quote = (verdict.quote or "").strip() if verdict else ""
    from app.services.verification_service import parse_github_repo
    source_confirmed = (resource.url_source in ('confirmed_discovered', 'confirmed_official')
                        or bool(parse_github_repo(resource.url or '')))
    quote_match = source_confirmed and has_official_quote(quote, evidence, resource.url)

    if resource.url_source == 'discovered':
        label = 'needs_review'
    elif verdict and verdict.verdict == "supported" and quote_match:
        label = "verified"
    elif verdict and verdict.verdict == "refuted" and quote_match:
        label = "refuted"
    elif verdict and verdict.verdict == 'needs_review' and quote_match:
        label = 'partially_verified'
    elif checked.status == "reachable":
        label = "not_verified"
    else:
        label = "needs_review"
    signals = scam_signals(resource.claim, resource.url, [e.evidence_text for e in evidence])
    if label not in ('verified', 'refuted') and has_strong_caution(signals):
        label = 'suspected_scam'

    evidence_data = []
    for item in evidence:
        db.add(VerificationEvidence(
            resource_id=resource.id,
            source_url=item.source_url,
            evidence_type=item.evidence_type,
            evidence_text=item.evidence_text,
            collected_at=item.collected_at,
        ))
        evidence_data.append({
            "source_url": item.source_url,
            "evidence_type": item.evidence_type,
            "evidence_text": item.evidence_text,
            "collected_at": item.collected_at.isoformat(),
        })

    confidence = verification_confidence(evidence_data, quote_match)
    explanation = (
        verdict.explanation if verdict else checked.reason
    )
    resource.verification_status = label
    resource.confidence_score = confidence
    resource.claim_verdict = verdict.verdict if verdict else None
    resource.claim_explanation = explanation
    resource.claim_quote = quote if quote_match else None
    resource.verification_notes = checked.reason
    resource.last_checked_at = _now()
    db.add(VerificationRun(
        resource_id=resource.id,
        label=label,
        confidence=confidence,
        explanation=explanation,
        evidence_snapshot=evidence_data,
    ))
    db.commit()
    return {
        "resource_id": resource.id,
        "label": label,
        "confidence": confidence,
        "explanation": explanation,
        "evidence": evidence_data,
        "quote_match": quote_match,
    }


@router.delete("/videos/{video_id}", status_code=204)
def delete_video(video_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == user.id,
    ).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")
    for job in video.jobs:
        _remove_private_file(job.file_path)
    _remove_private_file(video.thumbnail_path)
    db.delete(video)
    db.commit()
    return Response(status_code=204)


@router.get("/videos/{video_id}/thumbnail")
def get_video_thumbnail(video_id: int, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    video = db.query(Video).filter(
        Video.id == video_id,
        Video.user_id == user.id,
    ).first()
    if not video or not video.thumbnail_path:
        raise HTTPException(status_code=404, detail="Thumbnail not found.")
    root = Path(settings.upload_directory).resolve()
    thumbnail = Path(video.thumbnail_path).resolve()
    if root not in thumbnail.parents or not thumbnail.is_file():
        raise HTTPException(status_code=404, detail="Thumbnail not found.")
    return FileResponse(thumbnail, media_type="image/jpeg")


@router.get("/tags", response_model=list[str])
def list_tags(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [
        name for (name,) in (
            db.query(Tag.name)
            .join(Tag.resources)
            .join(Resource.video)
            .filter(Video.user_id == user.id)
            .distinct()
            .order_by(Tag.name)
            .all()
        )
    ]


@router.get("/vault/resources", response_model=ResourcePage)
def filter_resources(
    category: str | None = None,
    label: str | None = None,
    tag: str | None = None,
    collection_id: int | None = None,
    min_confidence: float | None = Query(default=None, ge=0, le=1),
    video_id: int | None = None,
    q: str | None = Query(default=None, max_length=300),
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    sort: str = Query(default="created_at", pattern="^(created_at|confidence|name)$"),
    descending: bool = True,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Resource).join(Video).filter(Video.user_id == user.id)
    if q and q.strip():
        query = query.filter(resource_keyword_filter(q))
    if category:
        query = query.filter(Resource.category == category)
    if label:
        query = query.filter(Resource.verification_status == label)
    if tag:
        query = query.join(Resource.tags).filter(Tag.name == tag.strip().lower())
    if collection_id is not None:
        collection = _owned_collection(db, user.id, collection_id)
        query = query.join(
            collection_resources,
            collection_resources.c.resource_id == Resource.id,
        ).filter(collection_resources.c.collection_id == collection.id)
    if min_confidence is not None:
        query = query.filter(Resource.confidence_score >= min_confidence)
    if video_id is not None:
        query = query.filter(Resource.video_id == video_id)
    if created_after:
        query = query.filter(Resource.created_at >= created_after)
    if created_before:
        query = query.filter(Resource.created_at <= created_before)

    total = query.distinct().count()
    sort_column = {
        "created_at": Resource.created_at,
        "confidence": Resource.confidence_score,
        "name": Resource.name,
    }[sort]
    query = query.order_by(sort_column.desc() if descending else sort_column.asc())
    rows = query.distinct().offset(offset).limit(limit).all()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "results": [resource_to_dict(item, with_evidence=True) for item in rows],
    }


@router.get("/stats", response_model=JobStatusResponse)
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    base = db.query(Resource).join(Video).filter(Video.user_id == user.id)
    by_label = dict(
        db.query(Resource.verification_status, func.count(Resource.id))
        .join(Video)
        .filter(Video.user_id == user.id)
        .group_by(Resource.verification_status)
        .all()
    )
    by_category = dict(
        db.query(Resource.category, func.count(Resource.id))
        .join(Video)
        .filter(Video.user_id == user.id)
        .group_by(Resource.category)
        .all()
    )
    total = base.count()
    verified = by_label.get("verified", 0)
    return {
        "total_videos": db.query(Video).filter(Video.user_id == user.id).count(),
        "counts_by_status": by_label,
        "counts_by_category": by_category,
        "total_resources": total,
        "verified_percentage": round(verified * 100 / total, 2) if total else 0.0,
    }


@router.get('/videos')
def list_videos(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                platform: str | None = None, category: str | None = None,
                q: str | None = Query(default=None, max_length=300),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.resource_service import video_to_dict
    query = db.query(Video).filter(Video.user_id == user.id)
    if platform:
        query = query.filter(Video.platform == platform)
    if category:
        query = query.filter(Video.analysis_metadata['content_type'].as_string() == category)
    if q:
        from sqlalchemy import or_
        query = query.filter(or_(Video.title.icontains(q, autoescape=True),
                                 Video.summary.icontains(q, autoescape=True),
                                 Video.transcript.icontains(q, autoescape=True)))
    return {'total': query.count(), 'limit': limit, 'offset': offset,
            'results': [video_to_dict(v) for v in query.order_by(Video.created_at.desc(), Video.id.desc())
                        .offset(offset).limit(limit).all()]}


@router.get("/export.json")
def export_json(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resources = (
        db.query(Resource)
        .join(Video)
        .filter(Video.user_id == user.id)
        .order_by(Resource.id)
        .all()
    )
    return {"resources": [resource_to_dict(item, with_evidence=True) for item in resources]}


@router.get("/export.csv")
def export_csv(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resources = (
        db.query(Resource)
        .join(Video)
        .filter(Video.user_id == user.id)
        .order_by(Resource.id)
        .all()
    )
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["id", "name", "category", "url", "claim", "verification_status",
                    "confidence_score", "tags"],
    )
    writer.writeheader()
    for item in resources:
        writer.writerow({
            "id": item.id,
            "name": item.name,
            "category": item.category,
            "url": item.url,
            "claim": item.claim,
            "verification_status": item.verification_status,
            "confidence_score": item.confidence_score,
            "tags": ",".join(tag.name for tag in item.tags),
        })
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vaultiavi-export.csv"},
    )
