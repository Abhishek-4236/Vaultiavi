from datetime import datetime, timezone

from app.services.confidence_service import (
    scam_signals,
    sentiment_counts,
    verification_confidence,
)
from app.services.video_job_service import (
    allowed_public_video_url,
    extract_text_urls,
)
from app.services.evidence_service import evidence_excerpt, has_official_quote
from app.utils.safe_http import PublicOnlyNetworkBackend
import app.utils.safe_http as safe_http


def test_only_matching_primary_source_quote_can_verify():
    url = 'https://github.com/owner/project'
    evidence = [{'source_url': url, 'evidence_type': 'github_metadata', 'evidence_text': 'License: MIT'}]
    assert not has_official_quote('License: MIT', evidence, url)
    evidence[0]['evidence_type'] = 'github_readme'
    assert has_official_quote('License: MIT', evidence, url)
    assert not has_official_quote('License: MIT', evidence, 'https://github.com/other/project')


def test_evidence_excerpt_keeps_intro_and_license():
    text = "A Python web framework. " + "Details. " * 200 + "License: MIT"
    excerpt = evidence_excerpt(text)
    assert "A Python web framework." in excerpt
    assert "License: MIT" in excerpt


def test_confidence_formula_rewards_primary_quote_and_independent_evidence():
    now = datetime.now(timezone.utc)
    official = {
        "source_url": "https://official.example/pricing",
        "evidence_type": "official",
        "collected_at": now,
    }
    community = {
        "source_url": "https://news.example/item",
        "evidence_type": "hacker_news",
        "collected_at": now,
    }

    assert verification_confidence([official, community], True, now=now) > (
        verification_confidence([community], False, now=now)
    )
    assert verification_confidence([], True, now=now) == 0


def test_sentiment_aggregation_ignores_unknown_labels():
    assert sentiment_counts([
        {"sentiment": "positive"},
        {"sentiment": "negative"},
        {"sentiment": "unknown"},
    ]) == {"positive": 1, "negative": 1, "neutral": 0}


def test_scam_signals_flag_unlimited_brand_and_link_shortener():
    signals = scam_signals(
        "Free unlimited Claude access",
        "https://bit.ly/offer",
        ["Credit card required"],
    )
    assert "unlimited_claim_for_paid_ai_brand" in signals
    assert "shortened_or_link_in_bio_url" in signals
    assert "requests_sensitive_account_or_payment_details" in signals


def test_public_video_links_and_spoken_url_extraction():
    assert allowed_public_video_url(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )[0]
    assert allowed_public_video_url("https://example.com/video")[0] is False
    spoken = extract_text_urls("github dot com slash owner slash repo", "spoken")
    assert spoken == [{
        "url": "https://github.com/owner/repo",
        "source": "spoken",
    }]


def test_pinned_http_transport_rejects_dns_rebinding(monkeypatch):
    results = [
        (2, 1, 6, "", ("8.8.8.8", 443)),
        (2, 1, 6, "", ("127.0.0.1", 443)),
    ]
    monkeypatch.setattr(safe_http.socket, "getaddrinfo", lambda *args, **kwargs: results)
    connected = []
    monkeypatch.setattr(
        safe_http.socket,
        "create_connection",
        lambda *args, **kwargs: connected.append(args),
    )

    try:
        PublicOnlyNetworkBackend().connect_tcp("rebind.example", 443)
    except OSError as error:
        assert "non-public IP" in str(error)
    else:
        raise AssertionError("Private DNS answers must be blocked before connect.")
    assert connected == []


def test_pinned_http_transport_connects_to_validated_address(monkeypatch):
    calls = []
    stream = object()
    monkeypatch.setattr(safe_http.socket, "getaddrinfo", lambda *args, **kwargs: [
        (2, 1, 6, "", ("8.8.8.8", 443))
    ])
    def connect(_self, host, port, **kwargs):
        calls.append((host, port, kwargs["timeout"]))
        return stream
    monkeypatch.setattr(safe_http.httpcore.SyncBackend, "connect_tcp", connect)
    assert PublicOnlyNetworkBackend().connect_tcp("example.org", 443, timeout=3) is stream
    assert calls == [("8.8.8.8", 443, 3)]
