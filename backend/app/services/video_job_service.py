import hashlib
import difflib
import json
import logging
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlparse, urljoin

import httpx

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.database import SessionLocal
from app.models.vault import Collection, Video, VideoJob
from app.utils.url_validator import extract_video_id
from app.services.transcript_service import TranscriptError, get_transcript_segments
from app.services.extraction_service import ExtractionError, extract_resources, analysis_details
from app.services.evidence_service import collect_evidence, judge_claim
from app.services.verification_service import verify_resource
from app.schemas.resource import ExtractedResource
from app.services.resource_service import save_video
from app.utils.safe_http import SafeHTTPTransport

logger = logging.getLogger(__name__)


class VideoProcessingError(Exception):
    pass


def allowed_public_video_url(url: str) -> tuple[bool, str, str]:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return False, "", ""
    host = parsed.hostname.lower().removeprefix("www.")
    if host in {"youtube.com", "m.youtube.com", "youtu.be"}:
        return True, "youtube", host
    if host == "instagram.com" and (
        parsed.path.startswith("/reel/") or parsed.path.startswith("/reels/")
    ):
        return True, "instagram", host
    return False, "", ""


def validate_media_file(path: Path) -> float:
    try:
        result = subprocess.run(
            [
                settings.ffprobe_bin,
                "-v", "error",
                "-show_entries", "format=duration:stream=codec_type",
                "-of", "json",
                str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except FileNotFoundError as exc:
        raise VideoProcessingError("ffprobe is not installed or is not on PATH.") from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise VideoProcessingError("The uploaded file is not a readable video.") from exc

    try:
        media_info = json.loads(result.stdout)
        duration = float(media_info["format"]["duration"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise VideoProcessingError("Could not read the video's duration.") from exc
    if not any(stream.get("codec_type") == "video"
               for stream in media_info.get("streams", [])):
        raise VideoProcessingError("Uploaded file does not contain a video stream.")
    if duration <= 0 or duration > settings.max_video_duration_seconds:
        raise VideoProcessingError(
            f"Video duration must be between 1 and "
            f"{settings.max_video_duration_seconds} seconds."
        )
    return duration


def _update_job(db: Session, job: VideoJob, status: str, step: str,
                progress: int, error: str | None = None) -> None:
    job.status = status
    job.current_step = step
    job.progress = progress
    job.error_message = error
    db.commit()


def _download_public_link(url: str, job_id: int, destination: Path) -> tuple[Path, dict]:
    allowed, platform, _host = allowed_public_video_url(url)
    if not allowed:
        raise VideoProcessingError("Only public YouTube or Instagram Reels links are supported.")
    try:
        import yt_dlp
    except ImportError as exc:
        raise VideoProcessingError(
            "yt-dlp is not installed; install it to process public video links."
        ) from exc

    output = str(destination / f"{job_id}.%(ext)s")
    options = {
        "format": "bv*+ba/b",
        "js_runtimes": {"node": {}},
        "outtmpl": output,
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "ignoreconfig": True,
        "noplaylist": True,
        "max_filesize": settings.max_upload_bytes,
        "socket_timeout": 20,
        "retries": 1,
        "skip_unavailable_fragments": True,
        "match_filter": lambda info, incomplete: (
            f"Video exceeds the {settings.max_video_duration_seconds}-second limit."
            if info.get("duration")
            and info["duration"] > settings.max_video_duration_seconds
            else None
        ),
    }
    try:
        def download(download_options):
            with yt_dlp.YoutubeDL(download_options) as downloader:
                info = downloader.extract_info(url, download=True)
                if not info:
                    raise VideoProcessingError("The public link did not return video metadata.")
                return info, Path(downloader.prepare_filename(info))

        try:
            info, video_path = download(options)
        except Exception as exc:
            # Windows native HTTP downloads can fail with EINVAL in a background process.
            if type(exc).__name__ != 'UnavailableVideoError' or not re.search(r'\[(?:WinError|Errno) 22\]', str(exc), re.I):
                raise
            logger.info('Retrying video download with FFmpeg (job_id=%s)', job_id)
            info, video_path = download({**options, 'external_downloader': 'ffmpeg'})
        if info.get("duration") and info["duration"] > settings.max_video_duration_seconds:
            raise VideoProcessingError(
                f"Video exceeds the {settings.max_video_duration_seconds}-second limit."
            )
        if video_path.is_file() and video_path.stat().st_size > settings.max_upload_bytes:
            video_path.unlink()
            raise VideoProcessingError('Downloaded video exceeds the size limit.')
    except VideoProcessingError:
        raise
    except Exception as exc:
        detail = str(exc).lower()
        if type(exc).__name__ == 'UnavailableVideoError':
            import re
            code = re.search(r'\[(?:winerror|errno)\s+(\d+)\]', detail)
            if code:
                logger.warning('Video download OS error (job_id=%s, code=%s)', job_id, code.group(1))
                raise VideoProcessingError(
                    f'The server could not write or download the video (system error {code.group(1)}). '
                    'Check the backend download directory.'
                ) from exc
        if "requested format is not available" in detail:
            raise VideoProcessingError(
                "YouTube did not provide a downloadable format for this video. "
                "Retry later or upload a local copy."
            ) from exc
        if "403" in detail or "forbidden" in detail:
            raise VideoProcessingError(
                "YouTube denied access to the selected stream (HTTP 403). "
                "Retry later or upload a local copy."
            ) from exc
        if "sign in" in detail or "login" in detail or "age-restricted" in detail:
            raise VideoProcessingError(
                "YouTube requires sign-in for this video. Upload a local copy you are authorized to use."
            ) from exc
        logger.warning("Video link download failed (job_id=%s, error_type=%s)",
                       job_id, type(exc).__name__)
        raise VideoProcessingError(
            "Could not fetch this public video. If it is private, blocked, or "
            "rate-limited, upload a downloaded copy instead."
        ) from exc
    if not video_path.is_file():
        candidates = list(destination.glob(f"{job_id}.*"))
        if not candidates:
            raise VideoProcessingError("Video download completed without a local file.")
        video_path = candidates[0]
    return video_path, {"platform": platform, **info}


def _transcribe_audio_with_segments(video_path: Path, work_dir: Path) -> tuple[str, list[dict]]:
    audio_path = work_dir / f"{video_path.stem}.wav"
    try:
        subprocess.run(
            [
                settings.ffmpeg_bin, "-y", "-i", str(video_path),
                "-vn", "-ac", "1", "-ar", "16000", str(audio_path),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
    except FileNotFoundError as exc:
        raise VideoProcessingError("ffmpeg is not installed or is not on PATH.") from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise VideoProcessingError("Could not extract audio from the video.") from exc

    try:
        model = _get_whisper_model()
        segments, _info = model.transcribe(
            str(audio_path), language=None, vad_filter=True
        )
        timed = [
            {'start': float(segment.start), 'text': segment.text.strip()}
            for segment in segments if segment.text.strip()
        ]
        return " ".join(segment['text'] for segment in timed).strip(), timed
    except VideoProcessingError:
        raise
    except Exception as exc:
        raise VideoProcessingError(
            "Whisper model is unavailable. Check network access for its first download."
        ) from exc


def _transcribe_audio(video_path: Path, work_dir: Path) -> str:
    return _transcribe_audio_with_segments(video_path, work_dir)[0]


@lru_cache(maxsize=1)
def _get_whisper_model():
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise VideoProcessingError(
            "faster-whisper is not installed; install it to transcribe uploaded video."
        ) from exc
    return WhisperModel(settings.whisper_model_size, device="cpu", compute_type="int8")


def extract_text_urls(text: str, source: str) -> list[dict[str, str]]:
    normalized = re.sub(
        r"\b(dot|point)\b", ".", text, flags=re.IGNORECASE
    )
    normalized = re.sub(r"\bslash\b", "/", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\s*\.\s*", ".", normalized)
    normalized = re.sub(r"\s*/\s*", "/", normalized)
    found = []
    seen = set()
    for candidate in re.findall(
        r"(?i)\b(?:https?://)?(?:www\.)?[a-z0-9][a-z0-9.-]*\."
        r"(?:com|org|net|io|ai|dev|app|edu|gov|co|in|xyz|sh|so|me|gg|ly|tech|tools)(?:/[^\s<>\"']*)?",
        normalized,
    ):
        url = candidate.rstrip(".,;:!?)]}")
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        if url not in seen:
            seen.add(url)
            found.append({"url": url, "source": source})
    return found


def _ocr_keyframes(video_path: Path, work_dir: Path) -> tuple[str, Path | None, list[str]]:
    warnings = []
    frames_dir = work_dir / f"frames-{video_path.stem}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                settings.ffmpeg_bin, "-y", "-i", str(video_path),
                "-vf", "select='eq(n,0)+gt(scene,0.25)',scale=960:-1",
                "-fps_mode", "vfr", "-frames:v", str(settings.max_keyframes),
                str(frames_dir / "frame-%03d.jpg"),
            ],
            check=True,
            capture_output=True,
            timeout=90,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return "", None, ["Keyframe extraction unavailable."]

    frames = sorted(frames_dir.glob("frame-*.jpg"))
    if not frames:
        return "", None, ["No scene-change keyframes were extracted."]
    thumbnail = work_dir / f"{video_path.stem}-thumbnail.jpg"
    thumbnail.write_bytes(frames[0].read_bytes())
    frames.extend(sorted(work_dir.glob('visual-*.jpg')))
    try:
        subprocess.run(
            [settings.tesseract_bin, "--version"],
            check=True,
            capture_output=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return "", thumbnail, ["Tesseract OCR unavailable."]
    text = []
    for frame in frames:
        try:
            result = subprocess.run(
                [settings.tesseract_bin, str(frame), "stdout", "-l", settings.ocr_languages],
                check=True,
                capture_output=True,
                text=True,
                timeout=20,
            )
            if result.stdout.strip():
                text.append(result.stdout.strip())
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            warnings.append("OCR failed for one or more keyframes.")
    return "\n".join(text), thumbnail, warnings


def _sample_visual_frames(video_path: Path, work_dir: Path) -> list[tuple[float, bytes]]:
    """Sample the actual video at several points, including its beginning."""
    try:
        duration = validate_media_file(video_path)
        count = min(8, max(1, int(duration)))
        frames = []
        for index in range(count):
            timestamp = round(duration * index / count, 2)
            output = work_dir / f"visual-{index}.jpg"
            subprocess.run(
                [settings.ffmpeg_bin, "-y", "-ss", str(timestamp), "-i", str(video_path),
                 "-frames:v", "1", "-vf", "scale=768:768:force_original_aspect_ratio=decrease",
                 "-q:v", "3", str(output)],
                check=True, capture_output=True, timeout=30,
            )
            if output.is_file() and output.stat().st_size <= 2_000_000:
                frames.append((timestamp, output.read_bytes()))
        return frames
    except (VideoProcessingError, OSError, subprocess.SubprocessError):
        return []


def _fetch_cover(url: str | None) -> tuple[str, bytes] | None:
    """Fetch a bounded public thumbnail using the same SSRF protection as evidence."""
    if not url:
        return None
    try:
        with httpx.Client(transport=SafeHTTPTransport(), timeout=8, follow_redirects=False) as client:
            for _ in range(4):
                parsed = urlparse(url)
                if parsed.scheme != 'https' or not parsed.hostname or parsed.username:
                    return None
                with client.stream('GET', url) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get('location')
                        if not location:
                            return None
                        url = urljoin(url, location)
                        continue
                    mime = response.headers.get('content-type', '').split(';')[0].lower()
                    if response.status_code != 200 or mime not in ('image/jpeg', 'image/png', 'image/webp'):
                        return None
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            return None
                    return (mime, bytes(data)) if data else None
    except (httpx.HTTPError, OSError, ValueError):
        return None
    return None


def _collect_resource(item: ExtractedResource) -> dict:
    verification = verify_resource(item)
    evidence = (
        collect_evidence(item.url)
        if item.url and verification.status == "reachable"
        else []
    )
    verdict = judge_claim(item.claim, evidence) if item.claim else None
    result = {
        **item.model_dump(),
        "verification": verification.model_dump(),
        "evidence": [entry.model_dump() for entry in evidence],
    }
    if verdict:
        result["claim_result"] = verdict.model_dump()
    return result


def _run_analysis(db: Session, job: VideoJob, video_path: Path | None,
                  metadata: dict, platform: str, work_dir: Path) -> None:
    warnings = []
    captions = ""
    segments = metadata.get('_segments', [])
    video_key = str(metadata.get("id") or (video_path.stem if video_path else ""))
    if platform == "youtube":
        captions = metadata.get('_captions', '')
        if not captions:
            try:
                segments = get_transcript_segments(video_key, getattr(job, 'language', 'en'))
                captions = ' '.join(s['text'] for s in segments)[:settings.max_transcript_chars]
            except TranscriptError:
                warnings.append("Public captions were not available.")

    whisper_text = ""
    whisper_segments = []
    if video_path:
        try:
            whisper_text, whisper_segments = _transcribe_audio_with_segments(video_path, work_dir)
        except VideoProcessingError as exc:
            warnings.append(str(exc))
    else:
        warnings.append("Analysis uses public captions only; audio and on-screen text were not checked.")
    frames = _sample_visual_frames(video_path, work_dir) if video_path else []
    cover = _fetch_cover(metadata.get('thumbnail')) if frames and job.input_url else None
    if not whisper_text and not captions and not frames:
        raise VideoProcessingError(
            "Could not transcribe this video. Install faster-whisper and ffmpeg, "
            "or upload a video with available public captions."
        )

    caption_match = None
    caption_similarity = None
    transcript = whisper_text or captions
    if captions and whisper_text:
        caption_similarity = difflib.SequenceMatcher(
            None, captions.casefold(), whisper_text.casefold()
        ).ratio()
        caption_match = caption_similarity >= 0.75
        if caption_match:
            transcript = captions
        else:
            warnings.append("caption differs from what is actually said")

    ocr_text, thumbnail, ocr_warnings = (
        _ocr_keyframes(video_path, work_dir) if video_path else ("", None, [])
    )
    warnings.extend(ocr_warnings)
    description = str(metadata.get("description") or "")[:12000]
    urls = (
        extract_text_urls(whisper_text, "spoken")
        + extract_text_urls(captions, "caption")
        + extract_text_urls(description, "description")
        + extract_text_urls(ocr_text, "on_screen")
    )
    prompt_content = (
        f"VIDEO DESCRIPTION (untrusted data):\n{description}\n\n"
        f"WHISPER TRANSCRIPT (untrusted data):\n{whisper_text}\n\n"
        f"PLATFORM CAPTIONS (untrusted data):\n{captions}\n\n"
        f"TIMED CAPTION SEGMENTS (untrusted data):\n{json.dumps(segments, ensure_ascii=False)[:settings.max_transcript_chars]}\n\n"
        f"TIMED WHISPER SEGMENTS (untrusted data):\n{json.dumps(whisper_segments, ensure_ascii=False)[:settings.max_transcript_chars]}\n\n"
        f"ON-SCREEN OCR (untrusted data):\n{ocr_text}\n\n"
        f"DETECTED URLS WITH SOURCE (untrusted data):\n{urls}"
    )
    images = [(f'Actual video frame at {time:.2f} seconds', 'image/jpeg', data)
              for time, data in frames]
    if cover:
        images.append(('Platform cover image, separate from the video', cover[0], cover[1]))
    try:
        try:
            extraction = extract_resources(prompt_content, images) if images else extract_resources(prompt_content)
        except ExtractionError:
            if not images or not (whisper_text or captions):
                raise
            warnings.append('Visual model analysis was unavailable. Only text was analyzed.')
            extraction = extract_resources(prompt_content)
            images = []
    except ExtractionError as exc:
        raise VideoProcessingError(str(exc)) from exc

    review = extraction.visual_review if images else None
    if review:
        valid_times = [time for time, _data in frames]
        review.frame_observations = [
            observation for observation in review.frame_observations
            if any(abs(observation.timestamp_seconds - time) < 0.02 for time in valid_times)
        ][:8]
        review.visible_links = [
            link for link in review.visible_links
            if any(abs(link.timestamp_seconds - time) < 0.02 for time in valid_times)
        ][:8]
        if not cover:
            review.cover_vs_video = 'not_checked'
            review.cover_notes = 'The platform cover was unavailable.'
        if not (whisper_text and captions):
            review.speech_vs_captions = 'not_checked'
            review.speech_notes = 'Both speech and platform captions are required.'
        if not description:
            review.post_caption_vs_video = 'not_checked'
            review.post_caption_notes = 'The post description was unavailable.'
    elif frames:
        warnings.append('Visual comparison was not returned by the model.')

    for item in extraction.resources:
        if item.url:
            matches = [u for u in urls if u['url'].rstrip('/') == item.url.rstrip('/')]
            if matches:
                item.source = matches[0]['source']
            else:
                item.url = None
                item.source = None
        if item.extraction_source == 'on_screen' and not ocr_text:
            item.extraction_source = None
        # Never persist a model-invented timestamp. Require a matching timed segment.
        if item.timestamp_seconds is not None:
            name = item.name.casefold().strip()
            if not any(abs(s['start'] - item.timestamp_seconds) < 0.01 and name
                       and name in s['text'].casefold() for s in segments + whisper_segments):
                item.timestamp_seconds = None

    # A model-read link is a candidate. Check reachability separately and do not
    # attach a claim to it without corroborating OCR or speech.
    model_read_urls = set()
    if review:
        accepted_links = []
        for link in review.visible_links:
            matches = extract_text_urls(link.url, 'on_screen')
            if (not link.url.startswith(('https://', 'http://')) or len(link.url) > 2000
                    or not matches or matches[0]['url'].rstrip('/') != link.url.rstrip('/')):
                continue
            accepted_links.append(link)
            if not any(u['url'].rstrip('/') == link.url.rstrip('/') for u in urls):
                urls.append(matches[0])
                model_read_urls.add(link.url.rstrip('/').casefold())
        review.visible_links = accepted_links

    # Keep detected links even when the model cannot identify a resource.
    used_urls = {item.url.rstrip('/').casefold() for item in extraction.resources if item.url}
    for link in sorted(urls, key=lambda item: item['source'] not in ('spoken', 'on_screen')):
        normalized = link['url'].rstrip('/').casefold()
        if normalized in used_urls or len(extraction.resources) >= 10:
            continue
        extraction.resources.append(ExtractedResource(
            name=urlparse(link['url']).hostname or link['url'],
            url=link['url'], source=link['source'], extraction_source=link['source'],
            description=('Link read from a sampled frame by the model. Check its spelling.'
                         if normalized in model_read_urls else 'Link detected in the video material.'),
        ))
        used_urls.add(normalized)

    from app.services.discovery_service import discover_sources
    discover_sources(extraction.resources[:10])
    with ThreadPoolExecutor(max_workers=5) as executor:
        items = list(executor.map(_collect_resource, extraction.resources[:10]))
    from app.services.discovery_service import enrich_independent
    enrich_independent(items)

    if platform == "youtube":
        youtube_id = video_key
    elif platform == "upload":
        youtube_id = f"upload:{job.file_sha256 or video_key}"
    else:
        youtube_id = f"instagram:{video_key}"
    from app.services.platform_metadata import youtube_metadata
    platform_details = youtube_metadata(video_key) if platform == 'youtube' else {}
    video = save_video(
        db,
        youtube_id,
        job.input_url or "",
        "auto",
        transcript,
        extraction.summary,
        items,
        user_id=job.user_id,
        platform=platform,
        title=job.custom_name or str(metadata.get("title") or ("Uploaded video" if platform == "upload" else "")),
        file_sha256=job.file_sha256,
        caption_match=caption_match,
        caption_similarity=caption_similarity,
        analysis_metadata={**analysis_details(extraction), 'platform_details': platform_details,
                           'detected_link_count': len({link['url'] for link in urls}),
                           'visual_review': review.model_dump() if review else None},
        commit=False,
        processing_steps={
            'download': 'completed' if video_path and job.input_url else 'skipped' if metadata.get('_transcript_first') else 'unavailable' if job.input_url else 'not_applicable',
            'whisper': 'completed' if whisper_text else 'skipped' if not video_path else 'unavailable',
            'ocr': 'completed' if ocr_text else 'no_text' if video_path and not ocr_warnings else 'unavailable' if video_path else 'skipped',
            'gemini': 'completed',
            'captions': 'available' if captions else 'unavailable',
            'visual_review': 'completed' if review else 'unavailable' if video_path else 'skipped',
        },
        warnings=warnings,
    )
    if thumbnail:
        persistent_thumbnail = Path(settings.upload_directory).resolve() / (
            f"thumbnail-{job.id}.jpg"
        )
        persistent_thumbnail.write_bytes(thumbnail.read_bytes())
        video.thumbnail_path = str(persistent_thumbnail)

    if job.collection_id:
        collection = db.query(Collection).filter(
            Collection.id == job.collection_id,
            Collection.user_id == job.user_id,
        ).first()
        if collection:
            for resource in video.resources:
                collection.resources.append(resource)
    job.video_id = video.id
    db.commit()


def _youtube_caption_fallback(url: str, language: str = 'en') -> dict | None:
    """Use public captions when the media stream cannot be saved."""
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL({
            'quiet': True, 'no_warnings': True, 'skip_download': True,
            'noplaylist': True, 'js_runtimes': {'node': {}}, 'ignore_no_formats_error': True,
            'socket_timeout': 20, 'retries': 1,
        }) as downloader:
            info = downloader.extract_info(url, download=False)
        duration = info.get('duration') if info else None
        if not duration or duration > settings.max_video_duration_seconds or not info.get('id'):
            return None
        segments = get_transcript_segments(str(info['id']), language)
        captions = ' '.join(s['text'] for s in segments)[:settings.max_transcript_chars]
        return {'id': info['id'], 'title': info.get('title'),
                'description': info.get('description'), '_captions': captions, '_segments': segments}
    except Exception as exc:
        logger.warning('Caption fallback unavailable (error_type=%s)', type(exc).__name__)
        return None


def _process_job(job_id: int) -> None:
    db = SessionLocal()
    job = None
    stored_path: Path | None = None
    work_dir: Path | None = None
    try:
        job = db.get(VideoJob, job_id)
        if not job or job.status != "queued":
            return
        _update_job(db, job, "running", "downloading" if job.input_url else "validating", 10)
        upload_root = Path(settings.upload_directory).resolve()
        upload_root.mkdir(parents=True, exist_ok=True)
        work_dir = upload_root / f"job-{job.id}"
        work_dir.mkdir(parents=True, exist_ok=True)

        metadata = {}
        platform = "upload"
        if job.input_url:
            allowed, link_platform, _ = allowed_public_video_url(job.input_url)
            if not allowed:
                from app.services.web_content_service import run_web_analysis
                _update_job(db, job, 'running', 'reading_public_page', 30)
                run_web_analysis(db, job, work_dir)
                _update_job(db, job, 'completed', 'completed', 100)
                return
            if allowed and link_platform == 'youtube' and not job.analyze_visuals:
                captions = _youtube_caption_fallback(job.input_url, job.language)
                if captions:
                    captions['_transcript_first'] = True
                    _update_job(db, job, 'running', 'analyzing_public_captions', 45)
                    _run_analysis(db, job, None, captions, 'youtube', work_dir)
                    _update_job(db, job, 'completed', 'completed', 100)
                    return
            try:
                stored_path, metadata = _download_public_link(job.input_url, job.id, work_dir)
            except VideoProcessingError:
                allowed, link_platform, _ = allowed_public_video_url(job.input_url)
                fallback = _youtube_caption_fallback(job.input_url, job.language) if allowed and link_platform == 'youtube' else None
                if not fallback:
                    raise
                _update_job(db, job, 'running', 'analyzing_public_captions', 45)
                _run_analysis(db, job, None, fallback, 'youtube', work_dir)
                _update_job(db, job, 'completed', 'completed', 100)
                return
            platform = metadata["platform"]
        elif job.file_path:
            stored_path = Path(job.file_path)
        else:
            raise VideoProcessingError("Video job has no input file or URL.")

        _update_job(db, job, "running", "validating_video", 25)
        validate_media_file(stored_path)
        _update_job(db, job, "running", "analyzing_video", 45)
        _run_analysis(db, job, stored_path, metadata, platform, work_dir)
        _update_job(db, job, "completed", "completed", 100)
    except VideoProcessingError as exc:
        if job:
            db.rollback()
            _update_job(db, job, "failed", "failed", 100, str(exc))
    except IntegrityError:
        if job:
            db.rollback()
            duplicate = None
            if job.file_sha256:
                duplicate = db.query(Video).filter(
                    Video.user_id == job.user_id, Video.file_sha256 == job.file_sha256
                ).first()
            elif job.input_url:
                allowed, platform, _ = allowed_public_video_url(job.input_url)
                video_id = (urlparse(job.input_url).path.rstrip('/').split('/')[-1]
                            if platform == 'instagram' else extract_video_id(job.input_url))
                if platform == 'instagram' and video_id:
                    video_id = f'instagram:{video_id}'
                if allowed and video_id:
                    duplicate = db.query(Video).filter(
                        Video.user_id == job.user_id, Video.platform == platform,
                        Video.youtube_video_id == video_id,
                    ).first()
            if duplicate:
                job.video_id = duplicate.id
                _update_job(db, job, 'completed', 'duplicate_found', 100)
            else:
                _update_job(db, job, 'failed', 'failed', 100,
                            'Video could not be saved. Please retry.')
        logger.warning('Video save encountered a constraint (job_id=%s)', job_id)
    except Exception as exc:
        if job:
            db.rollback()
            _update_job(
                db, job, "failed", "failed", 100,
                "Video processing failed. Retry or upload another copy.",
            )
        logger.error("Video job failed (job_id=%s, error_type=%s)", job_id, type(exc).__name__)
    finally:
        if stored_path:
            try:
                stored_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not remove temporary video (job_id=%s)", job_id)
        if work_dir and work_dir.exists():
            try:
                shutil.rmtree(work_dir)
            except OSError:
                logger.warning("Could not remove job workspace (job_id=%s)", job_id)
        db.close()


def process_video_job(job_id: int) -> None:
    _process_job(job_id)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
