from google import genai
from google.genai import types

from app.config import settings


def create_gemini_client():
    # Bound provider calls so a network outage cannot leave a job running indefinitely.
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=15000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
