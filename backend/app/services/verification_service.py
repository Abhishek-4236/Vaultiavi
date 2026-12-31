import ipaddress
import re
import socket
from datetime import datetime, timezone
from urllib.parse import urlparse, urljoin

import httpx

from app.config import settings
from app.schemas.resource import ExtractedResource
from app.schemas.verification import VerificationResult
from app.utils.safe_http import SafeHTTPTransport

TIMEOUT = 8
MAX_REDIRECTS = 5
HEADERS = {"User-Agent": "VaultAviBot/0.1 (student project)"}


def _now():
    return datetime.now(timezone.utc)


def check_safety(url: str) -> tuple[bool, str, str]:
    """Returns (is_safe, status_if_not_safe, reason). Blocks private/internal addresses."""
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        return False, "blocked", "Only http and https links are allowed."
    if not p.hostname:
        return False, "blocked", "Link has no hostname."
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror:
        return False, "not_recognized", "Domain does not exist."
    for info in infos:
        if not ipaddress.ip_address(info[4][0]).is_global:
            return False, "blocked", "Link points to a private or internal address."
    return True, "", ""


def check_url(url: str) -> tuple[str, str, int | None, str]:
    """Returns (status, reason, http_code, final_url). Follows redirects safely by hand."""
    current = url
    redirects = 0
    with httpx.Client(
        timeout=TIMEOUT,
        follow_redirects=False,
        headers=HEADERS,
        transport=SafeHTTPTransport(),
    ) as client:
        while True:
            ok, status, reason = check_safety(current)
            if not ok:
                return status, reason, None, current
            try:
                with client.stream("GET", current) as r:
                    code = r.status_code
                    location = r.headers.get("location")
            except httpx.TimeoutException:
                return "needs_checking", "Request timed out.", None, current
            except httpx.HTTPError as e:
                return "needs_checking", f"Connection failed: {type(e).__name__}", None, current

            if code in (301, 302, 303, 307, 308) and location:
                redirects += 1
                if redirects > MAX_REDIRECTS:
                    return "needs_checking", "Too many redirects.", code, current
                current = urljoin(current, location)
                continue
            if 200 <= code < 400:
                return "reachable", f"Responded with HTTP {code}.", code, current
            if code in (404, 410):
                return "not_recognized", f"Page not found (HTTP {code}).", code, current
            return "needs_checking", f"Responded with HTTP {code}.", code, current


def parse_github_repo(url: str) -> tuple[str, str] | None:
    p = urlparse(url)
    if (p.hostname or "").lower().removeprefix("www.") != "github.com":
        return None
    parts = [x for x in p.path.split("/") if x]
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1].removesuffix(".git")
    if re.fullmatch(r"[A-Za-z0-9._-]+", owner) and re.fullmatch(r"[A-Za-z0-9._-]+", repo):
        return owner, repo
    return None


def check_github(owner: str, repo: str) -> tuple[str, str, dict | None]:
    headers = {"Accept": "application/vnd.github+json", **HEADERS}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    try:
        with httpx.Client(
            timeout=TIMEOUT,
            follow_redirects=True,
            headers=headers,
            transport=SafeHTTPTransport(),
        ) as client:
            r = client.get(f"https://api.github.com/repos/{owner}/{repo}")
    except httpx.HTTPError:
        return "needs_checking", "GitHub API could not be reached.", None
    if r.status_code == 404:
        return "not_recognized", "GitHub repository not found.", None
    if r.status_code in (403, 429):
        return "needs_checking", "GitHub rate limit reached. Try later.", None
    if r.status_code != 200:
        return "needs_checking", f"GitHub API returned HTTP {r.status_code}.", None
    d = r.json()
    info = {
        "stars": d.get("stargazers_count"),
        "forks": d.get("forks_count"),
        "open_issues": d.get("open_issues_count"),
        "owner": (d.get("owner") or {}).get("login"),
        "archived": d.get("archived"),
        "last_pushed": d.get("pushed_at"),
        "license": (d.get("license") or {}).get("spdx_id"),
        "description": d.get("description"),
    }
    note = "GitHub repository exists."
    if info["archived"]:
        note += " It is archived (no longer maintained)."
    return "reachable", note, info


def verify_resource(res: ExtractedResource) -> VerificationResult:
    if not res.url:
        return VerificationResult(status="no_url", reason="No URL was mentioned in the video.", checked_at=_now())

    ok, status, reason = check_safety(res.url)
    if not ok:
        return VerificationResult(status=status, reason=reason, final_url=res.url, checked_at=_now())

    repo = parse_github_repo(res.url)
    if repo:
        status, reason, info = check_github(*repo)
        return VerificationResult(status=status, reason=reason, final_url=res.url, github=info, checked_at=_now())

    status, reason, code, final_url = check_url(res.url)
    return VerificationResult(
        status=status, reason=reason, http_status=code, final_url=final_url, checked_at=_now()
    )
