from app.services.verification_service import check_safety, parse_github_repo, verify_resource
from app.schemas.resource import ExtractedResource


def test_blocks_localhost():
    ok, status, _ = check_safety("http://127.0.0.1:8000/health")
    assert not ok and status == "blocked"


def test_blocks_cloud_metadata_ip():
    ok, status, _ = check_safety("http://169.254.169.254")
    assert not ok and status == "blocked"


def test_blocks_non_http():
    ok, status, _ = check_safety("ftp://example.com")
    assert not ok and status == "blocked"


def test_parse_github():
    assert parse_github_repo("https://github.com/tiangolo/fastapi") == ("tiangolo", "fastapi")
    assert parse_github_repo("https://github.com/tiangolo/fastapi.git") == ("tiangolo", "fastapi")
    assert parse_github_repo("https://github.com/tiangolo") is None
    assert parse_github_repo("https://example.com/a/b") is None


def test_no_url_resource():
    r = verify_resource(ExtractedResource(name="Something"))
    assert r.status == "no_url"