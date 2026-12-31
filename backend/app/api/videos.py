from fastapi import Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.vault import Video
from app.services.resource_service import save_video, video_to_dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.utils.url_validator import extract_video_id
from app.services.transcript_service import get_transcript, TranscriptError
from app.services.extraction_service import extract_resources, ExtractionError
from app.services.evidence_service import collect_evidence, judge_claim
from app.services.verification_service import check_safety, verify_resource
from app.schemas.resource import ExtractedResource
from app.core.security import get_current_user
from app.models.vault import User

router = APIRouter(
    prefix="/videos",
    tags=["videos"],
    dependencies=[Depends(get_current_user)],
)


class TranscriptRequest(BaseModel):
    youtube_url: str
    language: str = "en"


@router.post("/transcript")
def transcript_test(req: TranscriptRequest):
    video_id = extract_video_id(req.youtube_url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL.")
    try:
        text = get_transcript(video_id, req.language)
    except TranscriptError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {
        "video_id": video_id,
        "characters": len(text),
        "preview": text[:300],
    }


@router.post("/extract")
def extract_test(req: TranscriptRequest):
    video_id = extract_video_id(req.youtube_url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL.")
    try:
        text = get_transcript(video_id, req.language)
        result = extract_resources(text)
    except TranscriptError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except ExtractionError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"video_id": video_id, **result.model_dump()}


@router.post("/verify")
def verify_video(req: TranscriptRequest):
    video_id = extract_video_id(req.youtube_url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL.")
    try:
        text = get_transcript(video_id, req.language)
        result = extract_resources(text)
    except TranscriptError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except ExtractionError as e:
        raise HTTPException(status_code=502, detail=str(e))

    checked = []
    for res in result.resources[:10]:  # 10 max, keeps Gemini free-tier usage low
        v = verify_resource(res)
        item = {**res.model_dump(), "verification": v.model_dump()}
        if res.claim and res.url and v.status == "reachable":
            evidence = collect_evidence(res.url)
            item["evidence"] = [e.model_dump() for e in evidence]
            item["claim_result"] = judge_claim(res.claim, evidence).model_dump()
        checked.append(item)
    return {"video_id": video_id, "summary": result.summary, "resources": checked}


class ClaimRequest(BaseModel):
    url: str
    claim: str


@router.post("/verify-claim")
def verify_claim(req: ClaimRequest):
    ok, _status, reason = check_safety(req.url)
    if not ok:
        raise HTTPException(status_code=400, detail=reason)
    evidence = collect_evidence(req.url)
    verdict = judge_claim(req.claim, evidence)
    return {"evidence": [e.model_dump() for e in evidence], "result": verdict}

class UrlRequest(BaseModel):
    url: str


@router.post("/check-url")
def check_url_test(req: UrlRequest):
    from app.schemas.resource import ExtractedResource
    return verify_resource(ExtractedResource(name="test", url=req.url))

@router.post("/process")
def process_video(req: TranscriptRequest, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    video_id = extract_video_id(req.youtube_url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL.")

    existing = db.query(Video).filter(
        Video.youtube_video_id == video_id,
        Video.user_id == user.id,
    ).first()
    if existing:
        return {"status": "already_processed", **video_to_dict(existing, with_resources=True)}

    try:
        text = get_transcript(video_id, req.language)
        result = extract_resources(text)
    except TranscriptError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except ExtractionError as e:
        raise HTTPException(status_code=502, detail=str(e))

    items = []
    for res in result.resources[:10]:
        v = verify_resource(res)
        item = {**res.model_dump(), "verification": v.model_dump()}
        if res.claim and res.url and v.status == "reachable":
            evidence = collect_evidence(res.url)
            item["evidence"] = [e.model_dump() for e in evidence]
            item["claim_result"] = judge_claim(res.claim, evidence).model_dump()
        items.append(item)

    try:
        video = save_video(
            db, video_id, req.youtube_url, req.language, text,
            result.summary, items, user_id=user.id,
        )
    except Exception:
        raise HTTPException(status_code=500, detail="Could not save to the database.")
    return {"status": "completed", **video_to_dict(video, with_resources=True)}