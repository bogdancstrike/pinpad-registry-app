# 0008: Lock a room's keypad after repeated wrong PINs

Status: proposed · Issue: #8 · Change: `openspec/changes/lock-room-keypad-after-wrong-pins/`

## Context

Nothing limits PIN guessing at a door. Attempts run through `POST /api/access/attempt`
(`src/api/access.py`) into `src/domain/access/service.py::execute`, which:

- loads the room with `SELECT ... FOR UPDATE` before validation, so attempts on one room
  are serialised across gunicorn workers;
- runs `validator.validate` (room, person, room active, person active, room PIN, permission);
- writes exactly one `access_events` row per attempt via `registry_service.register_*`
  in the same transaction (`get_db` commits on return).

`access_events` is append-only, so the lock can be derived from it. That is the design the
OpenSpec change describes; this note records the decision and its implementation shape.

## Decision

1. **State lives only in `access_events`.** No new table, cache, or process memory. Restarts
   and multiple workers see the same state.
2. **Count, reset, window and lock computed per attempt** inside `execute`, under the existing
   room row lock. The rule is the one in the OpenSpec `design.md`: failures are
   `INVALID_ROOM_PIN` and `PERSON_NOT_FOUND`; a GRANTED or ERROR decision, or a denial with
   `PERSON_HAS_NO_PERMISSION_FOR_ROOM` / `PERMISSION_NOT_YET_VALID` / `PERMISSION_EXPIRED`,
   resets the count; `ROOM_LOCKED` and other denials are neutral.
3. **Lock check placed before validation** in `execute` (right after the room row is loaded,
   before the person and PIN checks), so it covers the right PIN too. A locked attempt
   writes a `ROOM_LOCKED` row and returns `DENIED` with HTTP 200, as other denials do.
4. **`retryAfterSeconds`** is added only to `ROOM_LOCKED` denials: the whole seconds until
   `locked_until`, rounded up.
5. **Limits** `ROOM_LOCK_MAX_WRONG_PINS` (5), `ROOM_LOCK_WINDOW_SECONDS` (300) and
   `ROOM_LOCK_DURATION_SECONDS` (300) are read in `src/config.py::Config` at call time,
   documented in `.env.example` and the README.
6. **Clock for the lock** is `now` taken once per attempt. `execute` gains a keyword `now`
   (default `datetime.utcnow()`), so timing scenarios are testable without sleeping.
   Stored timestamps come from the database (`created_at` server default).
7. **Kiosk**: `PinpadPage` shows `reason.ROOM_LOCKED` and `pinpad.kiosk.retryIn` with the
   wait time formatted `m:ss`, from `result.retryAfterSeconds`. Strings live in
   `en.json` and `ro.json`. `AccessResult` gains optional `retryAfterSeconds`.

## Modules

- `src/config.py`: three new `Config` attributes.
- `src/domain/access/service.py`: lock check, `now` parameter, `retryAfterSeconds` in the denial.
- `src/domain/access/validator.py`: unchanged logic; the lock check lives in a new pure helper
  (`src/domain/access/lock.py`) that takes events and `now` and returns the lock state.
- `src/domain/registry/service.py`: a query helper to fetch recent classified events for one room.
- `src/api/access.py`: unchanged (the response passes through).
- `frontend/src/pages/PinpadPage.tsx`, `frontend/src/api/index.ts`, `frontend/src/i18n/locales/{en,ro}.json`.

## Alternatives

- **Dedicated `room_lockouts` table.** Simpler reads, but it is state that must be written and
  cleared, and the spec forbids new tables. Rejected.
- **In-process counter or Redis.** Lost on restart, not shared across workers without Redis
  (which the API role does not run). Rejected.
- **Count failed attempts per person code.** The work item asks for a per-room limit, and
  per-person limits can be bypassed by rotating codes. Rejected.
- **Count the failures only up to the window, using SQL aggregates.** Equivalent, but a
  Python helper is easier to test with fixed clocks. The query fetches at most the last
  `N` classified rows, so cost stays bounded.

## Trade-offs

- A lock is per room, so one attacker can deny the room to everyone for the duration. This is
  what the work item asks for.
- The count reads the room's recent events on each attempt. An index on
  `access_events (room_id, created_at)` may help at scale; it is not added here, because the
  change does not alter the schema.
- If `ROOM_LOCK_DURATION_SECONDS` is shorter than the window, the lock can end while older
  failures are still in the window. The defaults (300 and 300) avoid this.
- The `now` keyword on `execute` exists for tests; production callers use the default.
- Reusing the existing per-room row lock keeps the count and the new event consistent, with no
  extra locking.
