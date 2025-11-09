Dental Chat - Flat-file MVP

Lightweight prototype of a dental insurance chatbot using flat JSON files and a local LLM (LM Studio) or a mock LLM for development.

Quickstart

Prereqs: Python 3.11+, Git

Windows (PowerShell):

1. python -m venv .venv; .\.venv\Scripts\Activate.ps1
2. pip install -r requirements.txt
3. python src/seeder/seed.py (creates JSON under data/)
4. uvicorn src.api.main:app --reload --port 8000
5. Open http://localhost:8000/web

Notes

- By default the app uses the MockLlmClient. To point to a local LM Studio, set environment variable `LM_STUDIO_ENDPOINT` and `LLM_USE_MOCK=false`.
- All authoritative numeric fields (allowed_amount, paid_amount, patient_responsibility) come from the JSON claim records and are returned in the `ChatResponse.fields` structure.
- Flat-file storage is suitable for local development only.

Files of interest

- `src/seeder/seed.py` — generate sample data in `data/`
- `src/api/main.py` — FastAPI app starter
- `src/api/services/orchestrator.py` — chat orchestration logic
- `src/web/index.html` + `src/web/app.js` — minimal SPA UI
- `src/api/utils/logging_utils.py` — structured logging helpers (JSON-like)

Logging & Traceability

Set `LOG_LEVEL` (e.g. DEBUG, INFO) to control verbosity. Each request is tagged with an `X-Request-ID` header (added automatically if absent) and emitted in start/end logs plus internal orchestration steps:

- request.start / request.end (path, method, status, duration_ms)
- intent.detected (intent classification)
- llm.ask / llm.response (model, item count, latency)
- chat.handle.complete (total latency)
- repo.\* debug events with item counts

Front-end emits `console.time('loadMembers')` and `chat.request.start/end` with durations. Correlate UI console events with backend logs via chronological ordering; for deeper correlation you can inject the request ID into front-end headers.

To reduce noise in development set `LOG_LEVEL=INFO`; for troubleshooting use `LOG_LEVEL=DEBUG`.

Running tests

1. pip install -r requirements.txt
2. python src/seeder/seed.py # ensure data exists
3. pytest -q
