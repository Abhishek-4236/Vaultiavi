from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.vault import Video, Resource, Tag
from app.services.resource_service import resource_to_dict, video_to_dict
from app.core.security import get_current_user
from app.models.vault import User
from app.services.search_service import resource_keyword_filter

router = APIRouter(
    tags=["vault"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/resources")
def list_resources(
    type: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Resource).join(Video).filter(Video.user_id == user.id)
    if type:
        q = q.filter(Resource.resource_type == type)
    if status:
        q = q.filter(Resource.verification_status == status)
    if tag:
        q = q.join(Resource.tags).filter(Tag.name == tag.strip().lower())
    rows = q.order_by(Resource.created_at.desc()).offset(offset).limit(limit).all()
    return [resource_to_dict(r) for r in rows]


@router.get("/resources/{resource_id}")
def get_resource(resource_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    r = (
        db.query(Resource)
        .join(Video)
        .filter(Resource.id == resource_id, Video.user_id == user.id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="Resource not found.")
    return resource_to_dict(r, with_evidence=True)


@router.get("/search")
def search(q: str = Query(..., min_length=2, max_length=300),
           limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
           category: str | None = None, status: str | None = None,
           user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    query = db.query(Resource).join(Video).filter(Video.user_id == user.id, resource_keyword_filter(q))
    if category:
        query = query.filter(Resource.category == category)
    if status:
        query = query.filter(Resource.verification_status == status)
    total = query.count()
    rows = query.order_by(Resource.created_at.desc(), Resource.id.desc()).offset(offset).limit(limit).all()
    return {"query": q, "count": total, "limit": limit, "offset": offset,
            "results": [resource_to_dict(r) for r in rows]}


@router.get("/videos/{video_id}")
def get_video(video_id: int, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id, Video.user_id == user.id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Video not found.")
    return video_to_dict(v, with_transcript=True)


@router.get("/videos/{video_id}/resources")
def get_video_resources(video_id: int, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    v = db.query(Video).filter(Video.id == video_id, Video.user_id == user.id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Video not found.")
    return [resource_to_dict(r) for r in v.resources]
