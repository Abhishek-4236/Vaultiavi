from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.utils.url_validator import extract_video_id
from app.services.transcript_service import get_transcript, TranscriptError
from app.services.extraction_service import extract_resources, ExtractionError

router = APIRouter(prefix="/videos", tags=["videos"])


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