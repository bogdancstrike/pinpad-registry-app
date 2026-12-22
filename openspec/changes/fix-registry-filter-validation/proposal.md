# Answer 400 for unreadable registry filters (issue #7)

## Goal

`GET /pinpad/api/registry/events` (`src/api/registry.py` → `src/domain/registry/service.py`)
passes `page`, `size`, `from` and `to` straight to `int()` and `datetime.fromisoformat()`.
Today:

- `page=abc`, `size=1.5` or `page=` raise an unhandled `ValueError` (HTTP 500).
- `from=yesterday` or `to=yesterday` raise the same unhandled error.
- `to=2026-12-01` is read as `2026-12-01T00:00:00` and the filter is `created_at <= that`,
  so events from the rest of 1 December are left out.

This change makes every unreadable value answer **400** with a stable error code and the
name of the offending parameter, and makes a date-only `to` include the whole named day.

## Decisions taken

- **Status 400, new error class.** The shared `ValidationError` answers 422 and is used by
  other endpoints, so it is not changed. A new `BadRequestError` (status 400, code
  `invalid_parameter`) is added to `src/common/errors.py` and uses the existing JSON error
  shape `{ error, message, details }`, with `details.parameter` set to the parameter name.
- **Validation happens before any query runs.** Parameters are checked in the order
  `page`, `size`, `from`, `to`; the first unreadable one is reported.
- **Empty `page` / `size` are unreadable** (they are not integers). Empty `from` / `to` keep
  today's behaviour: they are ignored, as they are now.
- **Date-only `to` is an inclusive day.** `to=YYYY-MM-DD` becomes `created_at < next day 00:00`.
  A `to` with a time keeps the current `created_at <= value` rule.
- Valid requests are unchanged, including the clamping of `page` (minimum 1) and `size`
  (between 1 and 200).

## Non-goals

- The sibling endpoints `GET /api/registry/room/<room_code>` and
  `GET /api/registry/person/<person_code>` also call `int()` on `page` and `size`, and
  have the same crash. They are not in the issue, so they are left for a follow-up change.
- No change to the response shape of valid list results, the pagination rules, or the
  filters `roomCode`, `personCode`, `eventType` and `decision`.
- No change to how timestamps are stored, and no timezone handling for offsets such as
  `+02:00` (those keep their current behaviour).
- No frontend change. `RegistryPage` does not send date filters today.
- No change to the `ValidationError` / 422 behaviour of other endpoints.
