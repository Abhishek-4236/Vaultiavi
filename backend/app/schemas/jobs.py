from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl


class LinkIntakeRequest(BaseModel):
    url: HttpUrl
    save_to_collection: int | None = None
    custom_name: str | None = Field(default=None, max_length=200)
    analyze_visuals: bool = True
    language: str = Field(default='en', pattern=r'^[a-zA-Z]{2,3}(-[a-zA-Z]{2,4})?$', max_length=10)


class JobResponse(BaseModel):
    job_id: int
    status: Literal["queued", "running", "completed", "failed"]
    current_step: str
    percent: int
    video_id: int | None = None
    error: str | None = None
    created_at: datetime


class IntakeResponse(BaseModel):
    job_id: int
    status: Literal["queued", "completed"]
    duplicate: bool = False
