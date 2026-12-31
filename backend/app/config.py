from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env"
    )

    database_url: str
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    rag_api_key: str = ""
    rag_max_output_tokens: int = 512
    jwt_secret_key: str = ""
    jwt_access_minutes: int = 15
    refresh_token_days: int = 30
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_request_bytes: int = 115343360
    max_upload_bytes: int = 104857600
    max_video_duration_seconds: int = 180
    whisper_model_size: str = "small"
    max_keyframes: int = 12
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    tesseract_bin: str = "tesseract"
    ocr_languages: str = "eng"
    upload_directory: str = "private_uploads"
    login_lockout_attempts: int = 5
    login_lockout_minutes: int = 15
    max_transcript_chars: int = 120000
    github_token: str = ""
    brave_search_api_key: str = ""
    youtube_api_key: str = ""


settings = Settings()
