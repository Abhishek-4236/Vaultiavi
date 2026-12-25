from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"
    max_transcript_chars: int = 120000
    github_token: str = ""


settings = Settings()