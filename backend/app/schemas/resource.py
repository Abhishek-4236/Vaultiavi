from typing import Literal
from pydantic import BaseModel

ResourceType = Literal[
    "github", "tool", "website", "course", "internship", "prompt", "other"
]


class ExtractedResource(BaseModel):
    name: str
    resource_type: ResourceType = "other"
    url: str | None = None
    description: str = ""
    claim: str | None = None  # e.g. "this tool is free"
    tags: list[str] = []


class ExtractionResult(BaseModel):
    summary: str = ""
    resources: list[ExtractedResource] = []