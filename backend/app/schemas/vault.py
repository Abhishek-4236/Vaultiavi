from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class CollectionUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class CollectionResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    resource_ids: list[int] = []


class ResourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=300)
    url: HttpUrl | None = None
    claim: str | None = Field(default=None, max_length=2000)
    confirm_source: bool = False
    category: Literal[
        "github_repo", "ai_tool", "api", "course", "internship",
        "prompt", "website", "other", "documentation", "project_idea", "learning_platform", "competition", "product",
    ] | None = None
    notes: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = Field(default=None, max_length=20)
    is_favorite: bool | None = None
    is_archived: bool | None = None


class JobStatusResponse(BaseModel):
    total_videos: int = 0
    counts_by_status: dict[str, int]
    counts_by_category: dict[str, int]
    total_resources: int
    verified_percentage: float


class ResourcePage(BaseModel):
    total: int
    limit: int
    offset: int
    results: list[dict]
