from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    source_url: str
    evidence_type: str  # page | pricing_page | github_readme | github_metadata
    evidence_text: str
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ClaimVerdict(BaseModel):
    verdict: Literal["supported", "refuted", "needs_review"]
    confidence: float = 0.0
    explanation: str = ""
    quote: str | None = ""