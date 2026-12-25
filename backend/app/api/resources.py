from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.vault import Video, Resource, Tag
from app.services.resource_service import resource_to_dict, video_to_dict

router = APIRouter(tags=["vault"])


@router.get("/resources")
def list_resources(
    type: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Resource)
    if type:
        q = q.filter(Resource.resource_type == type)
    if status:
        q = q.filter(Resource.verification_status == status)
    if tag:
        q = q.join(Resource.tags).filter(Tag.name == tag.strip().lower())
    rows = q.order_by(Resource.created_at.desc()).offset(offset).limit(limit).all()
    return [resource_to_dict(r) for r in rows]


@router.get("/resources/{resource_id}")
def get_resource(resource_id: int, db: Session = Depends(get_db)):
    r = db.get(Resource, resource_id)
    if not r:
        raise HTTPException(status_code=404, detail="Resource not found.")
    return resource_to_dict(r, with_evidence=True)


@router.get("/search")
def search(q: str = Query(..., min_length=2), db: Session = Depends(get_db)):
    like = f"%{q.strip()}%"
    rows = (
        db.query(Resource)
        .outerjoin(Resource.tags)
        .filter(or_(
            Resource.name.ilike(like),
            Resource.description.ilike(like),
            Resource.url.ilike(like),
            Resource.claim.ilike(like),
            Tag.name.ilike(like),
        ))
        .distinct()
        .order_by(Resource.created_at.desc())
        .limit(50)
        .all()
    )
    return {"query": q, "count": len(rows), "results": [resource_to_dict(r) for r in rows]}


@router.get("/videos/{video_id}")
def get_video(video_id: int, db: Session = Depends(get_db)):
    v = db.get(Video, video_id)
    if not v:
        raise HTTPException(status_code=404, detail="Video not found.")
    return video_to_dict(v)


@router.get("/videos/{video_id}/resources")
def get_video_resources(video_id: int, db: Session = Depends(get_db)):
    v = db.get(Video, video_id)
    if not v:
        raise HTTPException(status_code=404, detail="Video not found.")
    return [resource_to_dict(r) for r in v.resources]