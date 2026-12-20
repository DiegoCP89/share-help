# Share Help API — Operational Runbook

## 1. Environment & Prerequisites

- **Runtime:** Python 3.13+ with a local virtual environment (`.venv`)
- **Database:** PostgreSQL (`share_help_db`) with async driver (`asyncpg`)
- **Configuration:** Copy `.env.example` to `.env` (if present) or configure environment variables (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_SERVER`, `POSTGRES_PORT`, `POSTGRES_DB`, `ENVIRONMENT`, `DEBUG`, `API_KEY`). Never commit `.env`.

## 2. Local Development & Database Migrations

Activate the virtual environment:

```bash
# Git Bash
source .venv/Scripts/activate
```

```powershell
# PowerShell
.venv\Scripts\Activate.ps1
```

Install dependencies, apply migrations, and start the server:

```bash
# Install runtime and development dependencies
pip install -r requirements-dev.txt

# Apply database migrations
alembic upgrade head

# Run development server
uvicorn src.main:app --reload
```

## 3. Quality Gates

Run these checks, in this order, before every commit and before opening a pull request:

```bash
ruff format .          # Apply the project's code formatting
ruff check .           # Lint: errors, likely bugs, import order, modern syntax
mypy                   # Strict static type checking of src/, tests/, and migrations/
pytest                 # Automated test suite
```

- `ruff check --fix .` applies safe automatic fixes. Review the result with `git diff` before committing.
- mypy settings live in `pyproject.toml` (`strict = true`, Pydantic plugin). Ruff settings live in `ruff.toml`.
- CI (`.github/workflows/ci.yml`) runs the same checks on every pull request, using `ruff format --check .` instead of `ruff format .`. The `main` branch ruleset blocks merging until CI passes.
