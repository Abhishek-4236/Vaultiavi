import re
from typing import Literal
from pydantic import BaseModel
from pydantic import Field, field_validator

ResourceType = Literal[
    "github", "github_repo", "tool", "ai_tool", "api", "website",
    "course", "internship", "prompt", "other", "documentation",
    "project_idea", "learning_platform", "competition", "product",
]
ClaimType = Literal[
    "free", "unlimited", "discount", "giveaway", "feature", "other"
]
URLSource = Literal["spoken", "caption", "on_screen", "description", "discovered", "provided"]


def clean_conclusion(value: object) -> str:
    """Keep generated conclusions concise and remove obvious model repetition."""
    if not isinstance(value, str):
        return ""
    text = re.sub(r"\s+", " ", value).strip()
    if not text:
        return ""
    text = text[:4000]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    unique: list[str] = []
    seen: set[str] = set()
    for sentence in sentences:
        key = re.sub(r"[^\w]+", " ", sentence).strip().casefold()
        if key and key not in seen:
            unique.append(sentence)
            seen.add(key)
    text = " ".join(unique)
    words = text.split()
    normalized = [re.sub(r"\W+", "", word).casefold() for word in words]
    cutoff = None
    for size in range(min(40, len(words) // 2), 7, -1):
        for start in range(0, len(words) - size * 2 + 1):
            if normalized[start:start + size] == normalized[start + size:start + size * 2]:
                cutoff = start + size
                break
        if cutoff is not None:
            break
    if cutoff is not None:
        text = " ".join(words[:cutoff]).rstrip(" ,;:-")
    words = text.split()
    if len(words) > 35:
        text = " ".join(words[:34]).rstrip(" ,;:-") + "…"
    return text


class ExtractedResource(BaseModel):
    name: str
    resource_type: ResourceType = "other"
    url: str | None = None
    description: str = ""
    claim: str | None = None  # e.g. "this tool is free"
    claim_type: ClaimType = "other"
    source: URLSource | None = None
    tags: list[str] = Field(default_factory=list)
    timestamp_seconds: float | None = Field(default=None, ge=0)
    extraction_source: URLSource | None = None
    extraction_confidence: float | None = Field(default=None, ge=0, le=1)


class FrameObservation(BaseModel):
    timestamp_seconds: float = Field(ge=0)
    observation: str


class VisibleLink(BaseModel):
    timestamp_seconds: float = Field(ge=0)
    url: str


class VisualReview(BaseModel):
    visual_style: Literal["animation", "screen_recording", "live_action", "mixed", "unclear"] = "unclear"
    frame_observations: list[FrameObservation] = Field(default_factory=list)
    visible_links: list[VisibleLink] = Field(default_factory=list)
    cover_vs_video: Literal["consistent", "different", "unclear", "not_checked"] = "not_checked"
    cover_notes: str = ""
    speech_vs_captions: Literal["consistent", "different", "unclear", "not_checked"] = "not_checked"
    speech_notes: str = ""
    post_caption_vs_video: Literal["consistent", "different", "unclear", "not_checked"] = "not_checked"
    post_caption_notes: str = ""
    discrepancies: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    @field_validator('discrepancies', 'limitations', mode='before')
    @classmethod
    def normalize_notes(cls, value):
        if isinstance(value, str):
            return [] if value.strip().lower() in ('', 'none') else [value]
        return value


class ExtractionResult(BaseModel):
    title: str = ""
    summary: str = ""
    key_points: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    resources: list[ExtractedResource] = Field(default_factory=list)
    visual_review: VisualReview | None = None
    content_type: Literal["tutorial", "demo", "promotion", "commentary", "article", "repository",
                          "internship", "competition", "product", "other", "unclear"] = "unclear"
    link_request: Literal["follow_or_comment", "none", "unclear"] = "unclear"
    purpose: str = ""
    steps: list[str] = Field(default_factory=list)
    advantages: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    conclusion: str = ""

    @field_validator("conclusion", mode="before")
    @classmethod
    def normalize_conclusion(cls, value):
        return clean_conclusion(value)
