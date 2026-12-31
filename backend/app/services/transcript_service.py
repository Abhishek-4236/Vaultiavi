from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
)
from app.config import settings


class TranscriptError(Exception):
    pass


def get_transcript_segments(video_id: str, language: str = "en") -> list[dict]:
    try:
        fetched = YouTubeTranscriptApi().fetch(video_id, languages=[language])
    except TranscriptsDisabled:
        raise TranscriptError("Subtitles are disabled for this video.")
    except NoTranscriptFound:
        raise TranscriptError(f"No '{language}' transcript found for this video.")
    except VideoUnavailable:
        raise TranscriptError("Video is unavailable or private.")
    except Exception as e:
        raise TranscriptError(f"Could not fetch transcript: {type(e).__name__}")

    segments = [{"start": float(s.start), "text": s.text} for s in fetched if s.text.strip()]
    if not segments:
        raise TranscriptError("Transcript is empty.")
    return segments


def get_transcript(video_id: str, language: str = "en") -> str:
    segments = get_transcript_segments(video_id, language)
    return " ".join(s['text'] for s in segments)[:settings.max_transcript_chars]
