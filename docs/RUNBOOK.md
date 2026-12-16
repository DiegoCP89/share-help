# Share Help API — Operational Runbook

## 1. Environment & Prerequisites

- **Runtime:** Python 3.13+ with a local virtual environment (`.venv`)
- **Database:** PostgreSQL (`share_help_db`) with async driver (`asyncpg`)
- **Configuration:** Copy `.env.example` to `.env` (if present) or configure environment variables (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_SERVER`, `POSTGRES_PORT`, `POSTGRES_DB`, `ENVIRONMENT`, `DEBUG`, `API_KEY`). Never commit `.env`.

## 2. Local Development & Database Migrations

```bash
# Activate virtual environment (Git Bash on Windows)
source .venv/Scripts/activate

# Apply database migrations
alembic upgrade head

# Run development server
uvicorn src.main:app --reload
```
