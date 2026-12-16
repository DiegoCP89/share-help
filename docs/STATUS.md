# Share Help — Project Status

- **Current Phase:** Gate 8 — Integration, Hardening, and Operational Readiness
- **Last Verified Gate:** Gate 7 — Incremental Delivery (Vertical Slices)
- **Last Verified Commit:** `0502c52` on `main` (`feat(allocations): implement transactional allocation vertical slice and tests`)

## Completed Vertical Slices

1. **Users (`src/api/v1/users.py`, `src/schemas/user.py`, `src/services/user_service.py`, `tests/test_users.py`)**
   - User registration (`201 Created`), duplicate email conflict (`409 Conflict`), lookup by ID (`200 OK` / `404 Not Found`), and paginated active user listing.
2. **Resources (`src/api/v1/resources.py`, `src/schemas/resource.py`, `src/services/resource_service.py`, `tests/test_resources.py`)**
   - Relief supply/asset registration with `Decimal` precision, initial `AVAILABLE` status and `available_quantity == total_quantity`, active donor check (`404 Not Found`), boundary validation (`422 Unprocessable Content`), and category/status filtering.
3. **Assistance Requests (`src/api/v1/requests.py`, `src/schemas/request.py`, `src/services/request_service.py`, `tests/test_requests.py`)**
   - Emergency aid request submission defaulting `urgency` to `MEDIUM` and forcing initial `status` to `PENDING`, active requester check (`404 Not Found`), schema/pagination guards (`422 Unprocessable Content`), and filtering by category/urgency/status.
4. **Allocations (`src/api/v1/allocations.py`, `src/schemas/allocation.py`, `src/services/allocation_service.py`, `tests/test_allocations.py`)**
   - Transactional allocation using row-level locking (`.with_for_update()`), stock deduction, automatic `ALLOCATED` transition when available quantity reaches `0`, automatic `MATCHED` transition on open requests, and conflict/not-found/validation guards (`409`, `404`, `422`).

## Known Scope & Next Steps (Gate 8)

- `AuditLog` (`src/models/audit.py`) is modeled in the persistence layer (`audit_logs` with `JSONB` snapshots) and deferred for automated service-level audit emission / hardening in Gate 8.
- Gate 8 focus: structured logging/observability, authentication/authorization (`AuthN`/`AuthZ`) boundaries, security/config review, and a minimal operational runbook.
