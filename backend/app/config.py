from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    max_transcript_chars: int = 120000
    github_token: str = ""

    class Config:
        env_file = ".env"


settings = Settings()