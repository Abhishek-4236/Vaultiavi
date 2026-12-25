from app.schemas.evidence import EvidenceItem, ClaimVerdict
from app.services import evidence_service
from app.services.evidence_service import html_to_text, relevant_snippets, judge_claim


def test_html_to_text_removes_scripts():
    text = html_to_text("<html><script>alert(1)</script><p>Hello free tool</p></html>")
    assert "alert" not in text
    assert "Hello free tool" in text


def test_relevant_snippets_finds_price():
    text = "x " * 500 + "Pro plan costs $10 per month." + " y" * 500
    assert "$10" in relevant_snippets(text)


def test_no_evidence_gives_needs_review():
    v = judge_claim("this is free", [])
    assert v.verdict == "needs_review"


def _fake_gemini(monkeypatch, verdict: ClaimVerdict):
    """Make judge_claim think Gemini returned this verdict, with no real API call."""
    monkeypatch.setattr(evidence_service.settings, "gemini_api_key", "fake-key")

    class FakeResponse:
        text = verdict.model_dump_json()

    class FakeModels:
        def generate_content(self, **kwargs):
            return FakeResponse()

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

    monkeypatch.setattr(evidence_service.genai, "Client", FakeClient)


EVIDENCE = [EvidenceItem(
    source_url="https://example.com/pricing",
    evidence_type="pricing_page",
    evidence_text="The Pro plan costs $10 per month. " * 10,
)]


def test_fake_quote_is_downgraded(monkeypatch):
    _fake_gemini(monkeypatch, ClaimVerdict(
        verdict="refuted", confidence=0.95,
        explanation="Paid.", quote="This quote is not in the evidence"))
    v = judge_claim("this is free", EVIDENCE)
    assert v.verdict == "needs_review"


def test_real_quote_is_accepted(monkeypatch):
    _fake_gemini(monkeypatch, ClaimVerdict(
        verdict="refuted", confidence=0.95,
        explanation="Paid.", quote="The Pro plan costs $10 per month."))
    v = judge_claim("this is free", EVIDENCE)
    assert v.verdict == "refuted"
    assert v.confidence <= 0.8  # single source cap