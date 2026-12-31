"""Find candidate source links without treating search results as verification."""
import re
from urllib.parse import urlparse

import httpx

from app.config import settings
from app.schemas.resource import ExtractedResource
from app.schemas.evidence import EvidenceItem


def _key(value: str) -> str:
    return re.sub(r'[^a-z0-9]', '', value.casefold())


def discover_sources(resources: list[ExtractedResource]) -> None:
    if not settings.brave_search_api_key:
        return
    pending = [r for r in resources if not r.url and r.resource_type != 'prompt'][:4]
    if not pending:
        return
    try:
        with httpx.Client(timeout=8, follow_redirects=False) as client:
            for resource in pending:
                response = client.get(
                    'https://api.search.brave.com/res/v1/web/search',
                    params={'q': f'"{resource.name[:150]}" official', 'count': 5},
                    headers={'X-Subscription-Token': settings.brave_search_api_key,
                             'Accept': 'application/json'},
                )
                if response.status_code != 200:
                    break
                candidates = {}
                name = _key(resource.name)
                if len(name) < 3:
                    continue
                for result in response.json().get('web', {}).get('results', []):
                    url = result.get('url', '')
                    parsed = urlparse(url)
                    host = (parsed.hostname or '').removeprefix('www.')
                    if parsed.scheme != 'https' or not host or parsed.username:
                        continue
                    if host in ('youtube.com', 'instagram.com', 'linkedin.com', 'wikipedia.org'):
                        continue
                    title_match = name in _key(result.get('title', ''))
                    domain_match = name in _key(host.split('.')[0])
                    repo_match = host == 'github.com' and name == _key(parsed.path.strip('/').split('/')[-1])
                    if title_match and (domain_match or repo_match):
                        candidates[url] = 2 if repo_match else 1
                if candidates:
                    best = max(candidates.values())
                    matches = [url for url, score in candidates.items() if score == best]
                    if len(matches) == 1:
                        resource.url = matches[0]
                        resource.source = 'discovered'
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return


def independent_evidence(name: str, primary_url: str | None) -> list[EvidenceItem]:
    if not settings.brave_search_api_key:
        return []
    from app.services.evidence_service import fetch_text
    primary_host = (urlparse(primary_url or '').hostname or '').removeprefix('www.')
    try:
        response = httpx.get(
            'https://api.search.brave.com/res/v1/web/search',
            params={'q': f'"{name[:150]}" review', 'count': 5},
            headers={'X-Subscription-Token': settings.brave_search_api_key}, timeout=8,
        )
        if response.status_code != 200:
            return []
        found = []
        seen = {primary_host}
        for result in response.json().get('web', {}).get('results', []):
            url = result.get('url', '')
            parsed = urlparse(url)
            host = (parsed.hostname or '').removeprefix('www.')
            if parsed.scheme != 'https' or not host or host in seen or parsed.username:
                continue
            text = fetch_text(url)
            if text and name.casefold() in text.casefold():
                found.append(EvidenceItem(source_url=url, evidence_type='independent_page',
                                          evidence_text=text[:2000]))
                seen.add(host)
            if len(found) == 2:
                break
        return found
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return []


def enrich_independent(items: list[dict]) -> None:
    for item in [i for i in items if i.get('claim')][:2]:
        evidence = independent_evidence(item['name'], item.get('url'))
        item.setdefault('evidence', []).extend(e.model_dump() for e in evidence)
