# Decision: unreadable registry filters answer 400; date-only `to` is a whole day (issue #7)

Change: `openspec/changes/fix-registry-filter-validation/`. Acceptance tests:
`tests/acceptance/test_registry_filters.py`.

## Context

`GET /pinpad/api/registry/events` passes `page`, `size`, `from` and `to` straight to `int()`
and `datetime.fromisoformat()` in `src/api/registry.py` and `src/domain/registry/service.py`.
Unreadable values raise `ValueError`, which the framework turns into HTTP 500. A date-only
`to` is read as midnight, so the rest of that day is left out.

## Approach

- **Error type.** Add `BadRequestError(PinpadError)` to `src/common/errors.py`, with
  `status_code = 400` and `code = "invalid_parameter"`. It uses the existing
  `PinpadError.to_dict()` shape `{error, message, details}`, and the existing
  `install_flask_error_handlers` maps it. `ValidationError` (422) is not changed.
- **Parsing in the domain layer.** `src/domain/registry/service.py` gains small parse helpers
  for `page`, `size`, `from` and `to`. They run in the order page, size, from, to, and raise
  `BadRequestError(details={"parameter": name})` on the first unreadable value. Nothing is
  queried before validation.
  - `page` and `size` are read with `int()`. An empty string is unreadable.
  - `from` and `to` that are empty are ignored, as today.
  - A value that matches `YYYY-MM-DD` exactly is a date-only value. A value that does not
    match is read with `datetime.fromisoformat`; if that fails it is unreadable.
- **Date-only `to`.** `to=YYYY-MM-DD` becomes `created_at < next_day 00:00`. A timed `to`
  keeps `created_at <= value`. `from` is unchanged: a date-only `from` is midnight, and it is
  `created_at >= value`.
- **Route layer.** `src/api/registry.py` `list_events` passes the raw strings to the service.
  The service does the parsing, so the rule lives in one place. `by_room` and `by_person` are
  left alone (see below).
- **Clamping.** `page` minimum 1 and `size` clamped to 1..200 stay as they are.

## Modules affected

- `src/common/errors.py`: new `BadRequestError`.
- `src/domain/registry/service.py`: parsing and the date-only `to` bound.
- `src/api/registry.py`: `list_events` passes the raw query strings.
- `tests/acceptance/test_registry_filters.py` (new), `tests/test_registry.py` (unchanged, must keep passing).

## Alternatives considered

- **Reuse `ValidationError` (422).** Rejected: the work item and the spec ask for 400, and the
  shared 422 is used by other endpoints.
- **Parse in the route handler.** Rejected: the service is also called directly in tests and
  by other callers, so the rule would then be split across two layers.
- **Change `datetime.fromisoformat` to a stricter library (for example `dateutil`).** Rejected:
  no new dependency is needed. The standard library covers the formats in scope.
- **Treat `to` with a time as a whole-minute or whole-second bound.** Rejected: the spec keeps
  timed `to` unchanged.

## Trade-offs

- Timezone offsets such as `+02:00` are not handled. `created_at` is a naive `DateTime`, so an
  offset value is still compared as naive, as today. This is a known limit, not a regression.
- `room` and `person` sub-routes (`src/api/registry.py` `by_room`, `by_person`) call `int()` on
  `page` and `size` and still answer 500 on bad input. They are out of scope for issue #7 and
  are left for a follow-up change.
- The acceptance tests run through the real Flask app (`main.py`). That import needs the
  `kafka-python` 2.x line; see the environment note below.

## Environment note

The QF framework imports `kafka.errors.NoBrokersAvailable`, which is gone in `kafka-python`
3.x. An unpinned `pip install -r requirements.txt` therefore breaks `import main`. The change
pins `kafka-python>=2.2.15,<3` in `requirements.txt` so the route tests can import the app.
Only this constraint is added; no other dependency changes.

## New dependencies

None. The version pin above is a constraint on an existing dependency, not a new one.

## Budget exceptions

None expected. The change is small and stays within the growth budgets.
