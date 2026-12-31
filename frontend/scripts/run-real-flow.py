"""Run the browser demo against an isolated, temporary SQLite database.

Run with the backend virtual environment's Python from any directory.
Set PLAYWRIGHT_CHROME_PATH to use an installed Chrome instead of Playwright Chromium.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

root = Path(__file__).resolve().parents[2]
backend = root / "backend"
frontend = root / "frontend"
sys.path.insert(0, str(backend))
from app.config import settings


def wait_for(url: str, process: subprocess.Popen) -> None:
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError(f"Server exited before {url} became available")
        try:
            with urllib.request.urlopen(url, timeout=2):
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"Server did not become available at {url}")


with tempfile.TemporaryDirectory(prefix="vaultavi-test-", ignore_cleanup_errors=True) as temp:
    env = os.environ.copy()
    env["DATABASE_URL"] = "sqlite:///" + (Path(temp) / "demo.db").as_posix()
    env["CORS_ORIGINS"] = '["http://localhost:5174"]'
    env["VITE_API_URL"] = "http://127.0.0.1:8767/api/v1"
    env["PLAYWRIGHT_BASE_URL"] = "http://localhost:5174"
    ffmpeg = next((backend / ".tools" / "ffmpeg" / "unpacked").rglob("ffprobe.exe"), None)
    whisper = backend / ".tools" / "models" / "whisper-small"
    tesseract = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
    if ffmpeg:
        env["PATH"] = str(ffmpeg.parent) + os.pathsep + env["PATH"]
    if whisper.exists():
        env["WHISPER_MODEL_SIZE"] = str(whisper)
    if tesseract.exists():
        env["TESSERACT_BIN"] = str(tesseract)
    env["PLAYWRIGHT_EXTERNAL_SERVER"] = "1"
    env["VAULTA_TEST_RAG_KEY"] = settings.rag_api_key
    subprocess.run(
        [sys.executable, "-c", "from app.database import Base, engine; from app.models import vault; Base.metadata.create_all(engine)"],
        cwd=backend, env=env, check=True,
    )
    servers = []
    try:
        servers.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8767", "--no-access-log"],
            cwd=backend, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ))
        servers.append(subprocess.Popen(
            ["node", "node_modules/vite/bin/vite.js", "--host", "localhost", "--port", "5174", "--strictPort", "--bypass-lock"],
            cwd=frontend, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ))
        wait_for("http://127.0.0.1:8767/health", servers[0])
        wait_for("http://localhost:5174", servers[1])
        result = subprocess.run(["node", "node_modules/@playwright/test/cli.js", "test"], cwd=frontend, env=env)
    finally:
        for server in reversed(servers):
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
    sys.exit(result.returncode)
