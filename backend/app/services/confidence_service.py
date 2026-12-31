from datetime import datetime, timezone
from urllib.parse import urlparse


_AUTHORITY = {
    "official": 1.0,
    "page": 0.9,
    "pricing_page": 1.0,
    "terms": 1.0,
    "github_metadata": 0.85,
    "github_readme": 0.85,
    "reddit": 0.55,
    "hacker_news": 0.55,
    "github_issue": 0.7,
}


def sentiment_counts(items: list[dict]) -> dict[str, int]:
    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for item in items:
        sentiment = item.get("sentiment")
        if sentiment in counts:
            counts[sentiment] += 1
    return counts


def verification_confidence(
    evidence: list[dict],
    quote_match: bool,
    positive_count: int = 0,
    negative_count: int = 0,
    now: datetime | None = None,
) -> float:
    """Weighted confidence: authority .35, independence .20, quote .30,
    recency .10, community balance .05. Community cannot satisfy quote evidence.
    """
    now = now or datetime.now(timezone.utc)
    if not evidence:
        return 0.0

    authority = max(
        (_AUTHORITY.get(item.get("evidence_type", ""), 0.4) for item in evidence),
        default=0.0,
    )
    domains = {
        urlparse(item.get("source_url") or "").hostname
        for item in evidence
        if urlparse(item.get("source_url") or "").hostname
    }
    independence = min(1.0, len(domains) / 3)
    recent_scores = []
    for item in evidence:
        collected = item.get("collected_at")
        if isinstance(collected, str):
            try:
                collected = datetime.fromisoformat(collected.replace("Z", "+00:00"))
            except ValueError:
                collected = None
        if not isinstance(collected, datetime):
            continue
        if collected.tzinfo is None:
            collected = collected.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (now - collected).total_seconds() / 86400)
        recent_scores.append(max(0.0, 1.0 - age_days / 90))
    recency = max(recent_scores, default=0.0)
    total_sentiment = positive_count + negative_count
    balance = (
        (positive_count - negative_count) / total_sentiment
        if total_sentiment else 0.0
    )
    sentiment_score = (balance + 1) / 2 if total_sentiment else 0.5

    score = (
        authority * 0.35
        + independence * 0.20
        + float(quote_match) * 0.30
        + recency * 0.10
        + sentiment_score * 0.05
    )
    return round(max(0.0, min(1.0, score)), 2)


def scam_signals(claim: str | None, url: str | None,
                 evidence_texts: list[str]) -> list[str]:
    signals = []
    lowered_claim = (claim or "").casefold()
    lowered_evidence = " ".join(evidence_texts).casefold()
    host = (urlparse(url or "").hostname or "").casefold()

    if "unlimited" in lowered_claim and any(
        brand in lowered_claim for brand in ("claude", "gemini", "chatgpt")
    ):
        signals.append("unlimited_claim_for_paid_ai_brand")
    if host in {"bit.ly", "tinyurl.com", "t.co", "linktr.ee"}:
        signals.append("shortened_or_link_in_bio_url")
    if not url:
        signals.append("no_direct_official_url")
    if any(term in lowered_evidence for term in (
        "enter your password", "credit card required", "send your login",
    )):
        signals.append("requests_sensitive_account_or_payment_details")
    return signals


def has_strong_caution(signals: list[str]) -> bool:
    return ('requests_sensitive_account_or_payment_details' in signals
            and any(s in signals for s in (
                'unlimited_claim_for_paid_ai_brand', 'shortened_or_link_in_bio_url'
            )))
