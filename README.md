# English AI Teacher Platform

An AI-powered English learning platform with adaptive CEFR-based pedagogy,
multi-channel support (Web + Telegram), and a teacher dashboard.

## Architecture

- **Backend:** FastAPI (Python 3.11+) with async SQLAlchemy, Celery workers
- **Frontend:** React 18 + TypeScript + Tailwind CSS + Vite
- **Database:** PostgreSQL 16 + Redis 7 + MinIO (audio storage)
- **AI:** OpenRouter for LLM routing, OpenAI Whisper (STT), OpenAI TTS
- **Bot:** Telegram via python-telegram-bot v21

## Quick Start

### Prerequisites

- Docker & Docker Compose v2+
- (Optional) Python 3.11+ for local development

### 1. Clone & configure

```bash
git clone <repo-url> && cd EnglishTeacher
cp .env.example .env
# Edit .env with real API keys and passwords
```

### 2. Run with Docker

```bash
docker compose up --build -d
```

The platform will be available at `http://localhost` (nginx reverse proxy).

### 3. Local development (backend only)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Run tests

```bash
cd backend
source .venv/bin/activate
pytest -v
```

## Project Structure

```
EnglishTeacher/
├── backend/           # FastAPI application
│   ├── app/           # Source code
│   ├── alembic/       # Database migrations
│   ├── tests/         # Unit & integration tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/          # React + TypeScript + Vite
├── telegram_bot/      # Telegram bot adapter
├── nginx/             # Nginx configuration
├── docker-compose.yml
├── .env.example
└── README.md
```

## License

Proprietary — All rights reserved.
