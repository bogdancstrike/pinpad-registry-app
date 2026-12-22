# Registry filters answer 400 instead of failing

Issue: https://github.com/bogdancstrike/pinpad-registry-app/issues/7

## Goal

`GET /pinpad/api/registry/events` passes `page`, `size`, `from` and `to` straight to `int()`
and `datetime.fromisoformat()` (`src/api/registry.py`, `src/domain/registry/service.py`).
A query such as `page=abc` or `from=yesterday` therefore fails as an unhandled server error,
and a `to` that is only a date (`to=2026-12-01`) is read as midnight, which leaves out the
whole of that day.

This change:
- answers 400 with an error code and the parameter name when `page`, `size`, `from` or `to`
  cannot be read;
- makes a date-only `to` include every event on that day;
- leaves valid requests answering exactly as before.

## Non-goals

- Changing `from > to` handling (it simply returns no rows today; not in the work item).
- Validating the `/api/registry/room/<room_code>` and `/api/registry/person/<person_code>`
  routes, which read `page`/`size` the same way. Tracked as a follow-up.
- Changing the page/size clamping rules for numbers that parse (`page=0` → 1, `size` clamped to 1..200).
- Changing the `roomCode`, `personCode`, `eventType` or `decision` filters.
- Changing the frontend Registry page (it does not send `from` or `to`).
- Changing the response shape for valid requests or the existing 422 `validation_error` responses.

## Affected code (for the implementer)

- `src/api/registry.py` (`list_events`): parse `page` and `size` with a checked integer read.
- `src/domain/registry/service.py` (`list_events`): parse `from`/`to`; date-only `to` becomes an exclusive upper bound at the start of the next day.
- `src/common/errors.py`: new 400 error class with a stable code.
