import re

import httpx

from app.config import settings


def youtube_metadata(video_id: str) -> dict:
    if not settings.youtube_api_key or not re.fullmatch(r'[\w-]{11}', video_id):
        return {}
    try:
        response = httpx.get(
            'https://www.googleapis.com/youtube/v3/videos',
            params={'part': 'snippet,statistics', 'id': video_id},
            headers={'X-Goog-Api-Key': settings.youtube_api_key}, timeout=8,
        )
        if response.status_code == 200:
            items = response.json().get('items', [])
            if items:
                snippet, stats = items[0].get('snippet', {}), items[0].get('statistics', {})
                return {'channel': snippet.get('channelTitle'), 'published_at': snippet.get('publishedAt'),
                        'views': stats.get('viewCount'), 'likes': stats.get('likeCount')}
    except (httpx.HTTPError, ValueError, TypeError):
        pass
    return {}
