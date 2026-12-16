# Share Help — Project Status

- **Current Phase:** Gate 8 Completed — Ready for Next Roadmap Priorities
- **Last Verified Gate:** Gate 8 — Integration, Hardening, and Operational Readiness
- **Last Verified Suite:** 30 automated tests passing (`1 health + 6 users + 6 resources + 5 requests + 7 allocations + 3 security`)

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
   - Documented environment setup, Alembic migrations, local server startup, quality gates, error troubleshooting, and known operational boundaries.

## Known Scope & Future Roadmap

- `AuditLog` (`src/models/audit.py`) is modeled in the persistence layer (`audit_logs` with `JSONB` snapshots) and ready for service-level event emission in a future increment.
- Authentication currently uses an operational `API_KEY` boundary rather than full per-user JWT/OAuth2 and RBAC.
