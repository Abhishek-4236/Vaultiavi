from sqlalchemy.orm import Session
from app.services.evidence_service import has_official_quote
from app.services.confidence_service import scam_signals, has_strong_caution
from app.schemas.resource import clean_conclusion
from app.models.vault import (
    Video,
    Resource,
    Tag,
    VerificationEvidence,
    VerificationRun,
)

_CATEGORY_BY_TYPE = {
    "github": "github_repo",
    "github_repo": "github_repo",
    "tool": "ai_tool",
    "ai_tool": "ai_tool",
    "api": "api",
    "course": "course",
    "internship": "internship",
    "competition": "competition",
    "product": "product",
    "prompt": "prompt",
    "website": "website",
    "documentation": "documentation",
    "project_idea": "project_idea",
    "learning_platform": "learning_platform",
}


def _get_tag(db: Session, name: str) -> Tag | None:
    name = name.strip().lower()[:50]
    if not name:
        return None
    tag = db.query(Tag).filter(Tag.name == name).first()
    if not tag:
        tag = Tag(name=name)
        db.add(tag)
        db.flush()
    return tag


def save_video(db: Session, youtube_video_id: str, url: str, language: str,
               transcript: str, summary: str, items: list[dict],
               user_id: int, platform: str = "youtube", title: str = "",
               file_sha256: str | None = None,
               caption_match: bool | None = None,
               caption_similarity: float | None = None,
               processing_steps: dict | None = None,
               analysis_metadata: dict | None = None,
               commit: bool = True,
               warnings: list[str] | None = None) -> Video:
    try:
        video = Video(user_id=user_id, youtube_video_id=youtube_video_id,
                      url=url, platform=platform, language=language,
                      title=title, file_sha256=file_sha256,
                      caption_match=caption_match,
                      caption_similarity=caption_similarity,
                      processing_steps=processing_steps,
                      analysis_metadata=analysis_metadata,
                      warnings=warnings or [],
                      transcript=transcript, summary=summary)
        db.add(video)
        db.flush()

        for it in items:
            v = it["verification"]
            cr = it.get("claim_result")
            status = "not_verified" if v["status"] == "reachable" else "needs_review"
            quote = (cr.get("quote") or "").strip() if cr else ""
            from app.services.verification_service import parse_github_repo
            exact_quote_found = bool(parse_github_repo(it.get('url') or '')) and has_official_quote(
                quote, it.get('evidence', []), it.get('url'))
            if cr and cr["verdict"] in ("supported", "refuted") and exact_quote_found:
                status = "verified" if cr["verdict"] == "supported" else "refuted"
            elif cr and cr["verdict"] in ("supported", "refuted"):
                status = "needs_review"
            if it.get('source') == 'discovered':
                status = 'needs_review'
            elif cr and cr['verdict'] == 'needs_review' and exact_quote_found:
                status = 'partially_verified'
            signals = scam_signals(it.get('claim'), it.get('url'),
                                   [e.get('evidence_text', '') for e in it.get('evidence', [])])
            if status not in ('verified', 'refuted') and has_strong_caution(signals):
                status = 'suspected_scam'

            res = Resource(
                video_id=video.id,
                resource_type=it["resource_type"],
                category=_CATEGORY_BY_TYPE.get(it["resource_type"], "other"),
                name=it["name"],
                url=it.get("url"),
                description=it.get("description", ""),
                claim=it.get("claim"),
                claim_type=it.get("claim_type", "other"),
                timestamp_seconds=it.get('timestamp_seconds'),
                extraction_source=it.get('extraction_source') or it.get('source'),
                extraction_confidence=it.get('extraction_confidence'),
                url_source=it.get("source"),
                verification_status=status,
                verification_notes=v["reason"],
                verified_url=v.get("final_url"),
                confidence_score=cr["confidence"] if cr else None,
                claim_verdict=cr["verdict"] if cr else None,
                claim_explanation=cr["explanation"] if cr else None,
                claim_quote=cr.get("quote") if cr else None,
                last_checked_at=v["checked_at"],
            )
            db.add(res)
            for t in it.get("tags", [])[:10]:
                tag = _get_tag(db, t)
                if tag and tag not in res.tags:
                    res.tags.append(tag)
            for e in it.get("evidence", []):
                res.evidence.append(VerificationEvidence(
                    source_url=e["source_url"], evidence_type=e["evidence_type"],
                    evidence_text=e["evidence_text"], collected_at=e["collected_at"]))
            db.add(VerificationRun(
                resource=res,
                label=status,
                confidence=cr["confidence"] if cr else 0.0,
                explanation=(
                    cr.get("explanation", "") if cr else v.get("reason", "")
                ),
                evidence_snapshot=[
                    {
                        "source_url": evidence.get("source_url"),
                        "evidence_type": evidence.get("evidence_type"),
                        "evidence_text": evidence.get("evidence_text"),
                    }
                    for evidence in it.get("evidence", [])
                ],
            ))
            db.add(res)

        if commit:
            db.commit()
        else:
            db.flush()
        db.refresh(video)
        return video
    except Exception:
        db.rollback()
        raise


def resource_to_dict(r: Resource, with_evidence: bool = False) -> dict:
    d = {
        "id": r.id, "video_id": r.video_id, "resource_type": r.resource_type,
        "name": r.name, "url": r.url, "description": r.description,
        "claim": r.claim, "verification_status": r.verification_status,
        "claim_type": r.claim_type, "url_source": r.url_source,
        "timestamp_seconds": r.timestamp_seconds, "extraction_source": r.extraction_source,
        "extraction_confidence": r.extraction_confidence, "updated_at": r.updated_at,
        "created_at": r.created_at,
        "verification_notes": r.verification_notes, "confidence_score": r.confidence_score,
        "claim_verdict": r.claim_verdict, "claim_explanation": r.claim_explanation,
        "claim_quote": r.claim_quote, "last_checked_at": r.last_checked_at,
        "category": r.category, "notes": r.notes,
        "is_favorite": r.is_favorite, "is_archived": r.is_archived,
        "tags": [t.name for t in r.tags],
        "scam_signals": scam_signals(r.claim, r.url,
                                    [e.evidence_text or '' for e in r.evidence] if with_evidence else []),
    }
    if with_evidence:
        d["evidence"] = [
            {"source_url": e.source_url, "evidence_type": e.evidence_type,
             "evidence_text": e.evidence_text, "collected_at": e.collected_at}
            for e in r.evidence
        ]
    return d


def video_to_dict(v: Video, with_resources: bool = False, with_transcript: bool = False) -> dict:
    analysis_metadata = dict(v.analysis_metadata or {})
    if "conclusion" in analysis_metadata:
        analysis_metadata["conclusion"] = clean_conclusion(analysis_metadata["conclusion"])
    d = {"video_id": v.id, "youtube_video_id": v.youtube_video_id,
         "url": v.url, "title": v.title, "summary": v.summary,
         "platform": v.platform, "warnings": v.warnings or [],
         "caption_match": v.caption_match,
         "caption_similarity": v.caption_similarity,
         "processing_steps": v.processing_steps or {},
         "analysis_metadata": analysis_metadata,
         "created_at": v.created_at}
    if with_resources:
        d["resources"] = [resource_to_dict(r) for r in v.resources]
    if with_transcript:
        d['transcript'] = v.transcript
    return d
