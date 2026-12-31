# VaultAvi demo frontend

The React demo connects to the real FastAPI service. See [the execution report](../docs/EXECUTION_REPORT.md) for architecture, verification results and limitations.

## Start

From the repository root, start the configured backend in one PowerShell window

~~~powershell
& .\backend\scripts\run-media.ps1
~~~

This script uses the already provisioned local Python 3.12, FFmpeg and Whisper tools. Fresh installations can follow the setup in the execution report.

In another window

~~~powershell
Set-Location frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd install
npm.cmd run dev
~~~

Open http://localhost:5173. Set VITE_API_URL in frontend/.env to change the API address. The backend must allow the frontend origin in CORS_ORIGINS.

## Checks

~~~powershell
npm.cmd run build
npm.cmd run lint
~~~

From the repository root, run the isolated browser flow with the backend Python environment

~~~powershell
.\backend\.venv312\Scripts\python.exe frontend/scripts/run-real-flow.py
~~~

Install Playwright Chromium with npx.cmd playwright install chromium in frontend, or set PLAYWRIGHT_CHROME_PATH to Chrome. Set VAULTA_TEST_VIDEO_URL and VAULTA_TEST_UPLOAD_PATH to require successful real processing. The upload must be an authorized local clip. These options use the configured Gemini service. Screenshots are saved under docs/frontend-screenshots/real-flow.

See PROGRESS_CHECKLIST.md for page status.
