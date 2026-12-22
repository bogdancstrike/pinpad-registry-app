# Lock a room's keypad after repeated wrong PINs

Issue: https://github.com/bogdancstrike/pinpad-registry-app/issues/8

## Goal

Nothing stops someone from trying every 4-digit PIN at a door. After a configurable number of
wrong room PINs within a configurable window, the room refuses all further access attempts for a
configurable lock period. The lock is derived from the append-only `access_events` table, so it
survives a backend restart and works with several gunicorn workers (no in-process state).

Defaults: 5 wrong PINs within 5 minutes → refuse attempts on that room for 5 minutes.

Context from the repository:
- `POST /pinpad/api/access/attempt` → `src/domain/access/service.py` takes a `SELECT ... FOR UPDATE`
  on the room row, then `src/domain/access/validator.py` decides the reason, then
  `src/domain/registry/service.py` appends a DENIED / GRANTED / ERROR event.
- A wrong room PIN is recorded as `decision=DENIED, reason=INVALID_ROOM_PIN` with `room_id` set.
- Limits come from environment variables read in `src/config.py` (like `PIN_LENGTH`,
  `DOOR_UNLOCK_SECONDS`).
- The kiosk (`frontend/src/pages/PinpadPage.tsx`) shows the result screen with the translated reason
  (`reason.<CODE>` keys in `frontend/src/i18n/locales/{en,ro}.json`).

## Decisions taken (no product decision needed)

- Only `INVALID_ROOM_PIN` counts as a wrong PIN. Attempts rejected before the PIN is checked
  (unknown person, inactive person or room, bad format) do not count, because the PIN is never checked
  there and they reveal nothing about the PIN.
- A `GRANTED` event for the room is a correct entry; it restarts the count.
- `ROOM_LOCKED` attempts are recorded in the registry as `DENIED` events but never count as wrong PINs
  and never extend the lock.
- No schema change: the lock state is computed from `access_events` on each attempt.

## Non-goals

- No admin screen or endpoint to unlock a room early; no lock per person or per door device.
- No lock on the hints endpoint (`/api/pinpad/{roomCode}/hints`) or on monitoring endpoints.
- No IP-based or cross-room rate limiting, no CAPTCHA, no alerting.
- No change to the HTTP status of denials (they stay 200 with `decision: DENIED`).
- No change to door hardware behaviour, `DOOR_UNLOCK_SECONDS`, or the mock-door state machine.
- No new database table or migration.
- No translation of backend English messages beyond the new `ROOM_LOCKED` reason.
- Existing reason codes and their meaning are unchanged.
