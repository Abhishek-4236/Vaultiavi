from sqlalchemy.orm import Session
from app.models.vault import Video, Resource, Tag, VerificationEvidence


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
               transcript: str, summary: str, items: list[dict]) -> Video:
    try:
        video = Video(youtube_video_id=youtube_video_id, url=url, language=language,
                      transcript=transcript, summary=summary)
        db.add(video)
        db.flush()

        for it in items:
            v = it["verification"]
            cr = it.get("claim_result")
            status = v["status"]
            if cr and cr["verdict"] == "supported":
                status = "verified"
            elif cr and cr["verdict"] == "refuted":
                status = "refuted"

            res = Resource(
                video_id=video.id,
                resource_type=it["resource_type"],
                name=it["name"],
                url=it.get("url"),
                description=it.get("description", ""),
                claim=it.get("claim"),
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
            db.add(res)

        db.commit()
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
        "verification_notes": r.verification_notes, "confidence_score": r.confidence_score,
        "claim_verdict": r.claim_verdict, "claim_explanation": r.claim_explanation,
        "claim_quote": r.claim_quote, "last_checked_at": r.last_checked_at,
        "tags": [t.name for t in r.tags],
    }
    if with_evidence:
        d["evidence"] = [
            {"source_url": e.source_url, "evidence_type": e.evidence_type,
             "evidence_text": e.evidence_text, "collected_at": e.collected_at}
            for e in r.evidence
        ]
    return d


def video_to_dict(v: Video, with_resources: bool = False) -> dict:
    d = {"video_id": v.id, "youtube_video_id": v.youtube_video_id,
         "url": v.url, "summary": v.summary, "created_at": v.created_at}
    if with_resources:
        d["resources"] = [resource_to_dict(r) for r in v.resources]
    return d