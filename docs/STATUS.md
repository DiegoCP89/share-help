# Share Help — Project Status

- **Current Phase:** Gate 8 baseline delivered; Gate 4 partially open (no type checker, no pre-commit)
- **Last Verified Gate:** Gate 8 — Integration, Hardening, and Operational Readiness
- **Last Verified Suite:** 30 automated tests passing (`1 health + 6 users + 6 resources + 5 requests + 7 allocations + 3 security`), all against in-memory service fakes; no test exercises the real PostgreSQL database yet
- **Last Verified CI:** GitHub Actions green on `main` at `bf467b3`

## Completed Vertical Slices

1. **Users (`src/api/v1/users.py`, `src/schemas/user.py`, `src/services/user_service.py`, `tests/test_users.py`)**
   - User registration (`201 Created`), duplicate email conflict (`409 Conflict`), lookup by ID (`200 OK` / `404 Not Found`), and paginated active user listing.
2. **Resources (`src/api/v1/resources.py`, `src/schemas/resource.py`, `src/services/resource_service.py`, `tests/test_resources.py`)**
   - Relief supply/asset registration with `Decimal` precision, initial `AVAILABLE` status and `available_quantity == total_quantity`, active donor check (`404 Not Found`), boundary validation (`422 Unprocessable Content`), and category/status filtering.
3. **Assistance Requests (`src/api/v1/requests.py`, `src/schemas/request.py`, `src/services/request_service.py`, `tests/test_requests.py`)**
   - Emergency aid request submission defaulting `urgency` to `MEDIUM` and forcing initial `status` to `PENDING`, active requester check (`404 Not Found`), schema/pagination guards (`422 Unprocessable Content`), and filtering by category/urgency/status.
4. **Allocations (`src/api/v1/allocations.py`, `src/schemas/allocation.py`, `src/services/allocation_service.py`, `tests/test_allocations.py`)**
   - Transactional allocation using row-level locking (`.with_for_update()`), stock deduction, automatic `ALLOCATED` transition when available quantity reaches `0`, automatic `MATCHED` transition on open requests, and conflict/not-found/validation guards (`409`, `404`, `422`).

## Completed Hardening & Operational Readiness (Gate 8)

1. **Observability & Correlation (`src/main.py`, `tests/test_health.py`)**
   - HTTP middleware attaching or preserving `X-Request-ID` response headers and emitting structured JSON access/error logs with latency (`duration_ms`).
2. **Write Endpoint Security Guard (`src/core/config.py`, `src/core/security.py`, `tests/test_security.py`)**
   - Optional environment-driven `API_KEY` validation (`X-API-Key` header using constant-time comparison) enforcing `401 Unauthorized` and `403 Forbidden` on `POST` routes when enabled.
3. **Operational Runbook (`docs/RUNBOOK.md`)**
   - Documents environment setup, dependency installation, Alembic migrations, local server startup, and local quality gates. Troubleshooting and known operational limits are tracked in #7.

## Known Scope & Future Roadmap

- `AuditLog` (`src/models/audit.py`) is modeled in the persistence layer (`audit_logs` with `JSONB` snapshots) and ready for service-level event emission in a future increment.
- Authentication currently uses an operational `API_KEY` boundary rather than full per-user JWT/OAuth2 and RBAC.

## Prioritized Backlog

Tracked as GitHub issues on the [Share Help Backlog](https://github.com/users/DiegoCP89/projects/14) project board.

| Issue | Item | State | Notes |
| ----- | ---- | ----- | ----- |
| #1 | Add mypy to the quality baseline (local + CI) | Ready | Closes the Gate 4 gap; first task under the Issue → Branch → PR flow |
| #2 | Integration tests against real PostgreSQL | Backlog | Prove generated SQL, `Numeric`/`JSONB` types, and `Allocations` transaction/row locking outside the fakes |
| #3 | `Allocations` lifecycle transitions (`DISPATCHED`, `DELIVERED`, `CANCELLED` with atomic stock return) | Backlog | Blocked by #2 |
| #4 | Emit `AuditLog` events from the service layer | Backlog | Blocked by #2 |
| #6 | Responsive web client, first vertical slice (MVP scope per ADR 0002) | Backlog | Blocked by #2 |
| #7 | Deploy to a hosted environment with rollback and restore procedure | Backlog | Blocked by #9; should follow #2; closes the Gate 8 deployment gap |
| #8 | Read-only NWS weather alerts for Texas | Backlog | Can start after #2 |
| #9 | Separate runtime and development dependencies (pin transitives, fix httpx deprecation) | Backlog | Must be done before #7 |
| #5 | Architecture review and project retrospective (Gate 9) | Backlog | Blocked by #3 and #4; last |

## Working Agreements

- From now on, changes reach `main` only through a GitHub Issue, a dedicated branch, and a Pull Request with green CI. Until `bf467b3` every commit was pushed directly to `main`.
- The repository ruleset "Protect main" (created 2026-12-18) enforces this: pull request required (0 approvals, conversations resolved), required status check `Code Quality & Automated Tests` on an up-to-date branch, no force pushes, no branch deletion, no bypass actors.
- Local quality gates before every commit: `ruff format .` → `ruff check .` → `ruff format --check .` → `pytest` (plus `mypy src` once backlog item #0 lands).
