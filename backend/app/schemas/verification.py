from datetime import datetime
from pydantic import BaseModel


class VerificationResult(BaseModel):
    status: str  # reachable | needs_checking | not_recognized | blocked | no_url
    reason: str
    http_status: int | None = None
    final_url: str | None = None
    github: dict | None = None
    checked_at: datetime