import re
from urllib.parse import urlparse, parse_qs


def extract_video_id(url: str) -> str | None:
    try:
        p = urlparse(url.strip())
    except ValueError:
        return None

    host = (p.hostname or "").lower().removeprefix("www.")
    vid = None

    if host == "youtu.be":
        vid = p.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "m.youtube.com", "music.youtube.com"):
        if p.path == "/watch":
            vid = parse_qs(p.query).get("v", [None])[0]
        else:
            parts = p.path.split("/")
            if len(parts) > 2 and parts[1] in ("shorts", "embed", "live"):
                vid = parts[2]

    if vid and re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        return vid
    return None