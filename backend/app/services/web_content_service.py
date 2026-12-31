import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.orm import Session

from app.models.vault import Collection, VideoJob
from app.schemas.resource import ExtractedResource, ExtractionResult
from app.services.discovery_service import discover_sources, enrich_independent
from app.services.evidence_service import collect_evidence, fetch_text
from app.services.extraction_service import ExtractionError, analysis_details, extract_resources
from app.services.resource_service import save_video
from app.services.verification_service import parse_github_repo


def canonical_url(url: str) -> str:
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid')]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or '/',
                       urlencode(query), ''))


def web_id(url: str) -> str:
    return 'web:' + hashlib.sha256(canonical_url(url).encode()).hexdigest()


def run_web_analysis(db: Session, job: VideoJob, work_dir) -> None:
    from app.services.video_job_service import VideoProcessingError, _collect_resource

    url = job.input_url
    repo = parse_github_repo(url)
    excerpt_source = ''
    if repo:
        evidence = collect_evidence(url)
        text = '\n\n'.join(e.evidence_text for e in evidence)
        excerpt_source = next((e.evidence_text for e in evidence if e.evidence_type == 'github_readme'), '')
        platform = 'github'
    else:
        text = fetch_text(url, include_links=True)
        platform = 'website'
    if not text or len(text.strip()) < 30:
        raise VideoProcessingError(
            'The public page could not be read. It may require sign-in, block automated access, '
            'or render content only in a browser.'
        )
    text = text[:40000]
    warnings = []
    try:
        result = extract_resources(
            f'PUBLIC PAGE URL: {url}\nPAGE CONTENT AND LINKS (untrusted data):\n{text}\n'
            'Analyze this page and its claims. Use the supplied page URL for the primary resource.'
        )
    except ExtractionError:
        # Preserve accessible source text without claiming that AI analysis occurred.
        excerpt = (excerpt_source or text).strip()
        title = f'{repo[0]}/{repo[1]}' if repo else urlsplit(url).hostname or url
        result = ExtractionResult(title=title, summary=excerpt[:600],
                                  content_type='repository' if repo else 'unclear')
        warnings.append('Gemini analysis was unavailable. This summary is a source excerpt. '
                        'Remove this saved item and submit the URL again to retry AI analysis.')
    observed = {url, *(m.rstrip('.,;:!?)]}') for m in re.findall(r'https?://[^\s<>"\']+', text))}
    for item in result.resources:
        if item.url in observed:
            item.source = 'provided' if item.url == url else 'description'
        else:
            item.url = None
            item.source = None
    if not any(item.url == url for item in result.resources):
        result.resources.insert(0, ExtractedResource(
            name=job.custom_name or result.title or (f'{repo[0]}/{repo[1]}' if repo else url),
            resource_type='github_repo' if repo else 'website', url=url, source='provided',
            description=result.summary,
        ))
    result.resources = result.resources[:10]
    discover_sources(result.resources)
    items = [_collect_resource(item) for item in result.resources]
    enrich_independent(items)
    video = save_video(
        db, web_id(url), url, 'auto', text, result.summary, items, user_id=job.user_id,
        platform=platform, title=(job.custom_name or result.title or url)[:500], commit=False,
        analysis_metadata=analysis_details(result),
        processing_steps={'page': 'completed', 'gemini': 'unavailable' if warnings else 'completed'},
        warnings=warnings,
    )
    if job.collection_id:
        collection = db.query(Collection).filter(
            Collection.id == job.collection_id, Collection.user_id == job.user_id
        ).first()
        if collection:
            collection.resources.extend(video.resources)
    job.video_id = video.id
    db.commit()
