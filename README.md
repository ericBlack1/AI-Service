# ScamShield Speech-to-Text Microservice

Independent FastAPI service that transcribes call recordings using **Faster-Whisper** (CTranslate2). The backend sends recording references; this service validates audio, detects language, generates timestamped transcripts, persists results in PostgreSQL, and notifies the backend on completion.

## Features

- Faster-Whisper with configurable model sizes (`tiny` → `large`)
- Async job queue with concurrency limits
- Automatic language detection with confidence scores
- Timestamped transcript segments
- PostgreSQL persistence via SQLAlchemy 2.x async
- Structured API responses (backend does not need Whisper internals)
- Optional backend webhook on completion
- Development upload endpoint for local testing

## API

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Liveness |
| `GET` | `/health/ready` | Readiness (DB + model) |
| `POST` | `/transcriptions/process` | Queue transcription for a backend recording |
| `GET` | `/transcriptions/{id}` | Fetch transcription details |
| `POST` | `/transcriptions/dev/upload` | Upload audio file (development only) |

### Process a recording

```bash
curl -X POST http://localhost:8001/transcriptions/process \
  -H "Content-Type: application/json" \
  -d '{
    "recording_id": "550e8400-e29b-41d4-a716-446655440000",
    "storage_path": "calls/2025/06/recording.wav",
    "call_id": "660e8400-e29b-41d4-a716-446655440001",
    "audio_format": "wav"
  }'
```

Response (`202 Accepted`):

```json
{
  "success": true,
  "data": {
    "transcription_id": "...",
    "recording_id": "...",
    "status": "QUEUED"
  }
}
```

Poll `GET /transcriptions/{transcription_id}` until `status` is `COMPLETED` or `FAILED`.

## Setup

```bash
cd AI-Service
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# Edit DATABASE_URL and paths

alembic upgrade head
uvicorn stt.main:app --reload --port 8001
```

Ensure the backend recording storage path is reachable (default: `../Backend/storage/recordings`).

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `WHISPER_MODEL_SIZE` | `base` | Model size: tiny, base, small, medium, large |
| `WHISPER_DEVICE` | `cpu` | `cpu` or `cuda` |
| `WHISPER_COMPUTE_TYPE` | `int8` | CTranslate2 compute type |
| `MAX_CONCURRENT_JOBS` | `2` | Parallel transcription limit |
| `RECORDING_STORAGE_ROOT` | `../Backend/storage/recordings` | Shared storage root |
| `BACKEND_WEBHOOK_URL` | — | Completion callback URL |

## Testing

```bash
pytest
pytest -m integration   # requires PostgreSQL (TEST_DATABASE_URL)
ruff check src tests
mypy src
```

Tests mock the Whisper engine by default so CI and laptops do not download models.

## Architecture

```
POST /transcriptions/process
        ↓
  Validate audio path
        ↓
  Persist QUEUED transcript
        ↓
  Background job (thread pool)
        ↓
  Faster-Whisper transcribe
        ↓
  Save COMPLETED + segments
        ↓
  Webhook → backend
```

## Out of scope (Phase 7)

- Scam detection
- NLP classification
- Risk scoring

Those consume persisted transcripts in a later phase.
