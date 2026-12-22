# registry-query

## ADDED Requirements

### Requirement: Unreadable query parameters answer 400
`GET /pinpad/api/registry/events` SHALL answer HTTP 400 when `page`, `size`, `from` or `to`
is present but cannot be read. The body SHALL be `{ "error": "invalid_parameter",
"message": <text>, "details": { "parameter": <name> } }`, where `<name>` is the query
parameter that failed. Nothing is queried in that case.

#### Scenario: Non-numeric page
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?page=abc`
- **THEN** the response status is 400 and the JSON body has `error` = `invalid_parameter` and `details.parameter` = `page`

#### Scenario: Non-integer size
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?size=1.5`
- **THEN** the response status is 400 and the JSON body has `error` = `invalid_parameter` and `details.parameter` = `size`

#### Scenario: Unreadable from date
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?from=yesterday`
- **THEN** the response status is 400 and the JSON body has `error` = `invalid_parameter` and `details.parameter` = `from`

#### Scenario: Unreadable to date
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?to=2026-13-40`
- **THEN** the response status is 400 and the JSON body has `error` = `invalid_parameter` and `details.parameter` = `to`

#### Scenario: First unreadable parameter is named
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?page=abc&to=yesterday`
- **THEN** the response status is 400 and `details.parameter` = `page`

#### Scenario: Empty page is unreadable
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?page=`
- **THEN** the response status is 400 and `details.parameter` = `page`

### Requirement: Date-only upper bound includes the whole day
When `to` is a date with no time (`YYYY-MM-DD`), the filter SHALL include every event created
on that calendar day, up to but not including the start of the next day. A `to` with a time
keeps its current meaning: events created at or before that instant.

#### Scenario: Whole day of the upper bound is included
- **GIVEN** registry events exist at `2026-12-01T00:00:00`, `2026-12-01T23:59:59` and `2026-12-02T00:00:00`
- **WHEN** a client calls `GET /pinpad/api/registry/events?to=2026-12-01`
- **THEN** the response status is 200 and `items` contains the events at `2026-12-01T00:00:00` and `2026-12-01T23:59:59` and does not contain the event at `2026-12-02T00:00:00`

#### Scenario: Timed upper bound is unchanged
- **GIVEN** registry events exist at `2026-12-01T10:00:00` and `2026-12-01T12:00:00`
- **WHEN** a client calls `GET /pinpad/api/registry/events?to=2026-12-01T10:00:00`
- **THEN** the response status is 200 and `items` contains only the event at `2026-12-01T10:00:00`

#### Scenario: Date-only lower bound is unchanged
- **GIVEN** registry events exist at `2026-11-30T23:59:59` and `2026-12-01T00:00:00`
- **WHEN** a client calls `GET /pinpad/api/registry/events?from=2026-12-01`
- **THEN** the response status is 200 and `items` contains only the event at `2026-12-01T00:00:00`

### Requirement: Valid requests answer as before
For requests whose parameters are all readable, the response SHALL be the same as before this
change: same status, same paging rules (`page` minimum 1, `size` clamped to 1..200), same
`items`, `total`, `page` and `size` fields, and the same filters `roomCode`, `personCode`,
`eventType` and `decision`. Empty `from` and `to` are ignored as before.

#### Scenario: Default paging is unchanged
- **GIVEN** more than 25 registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events` with no query parameters
- **THEN** the response status is 200 and `size` = 25, `page` = 1 and `items` holds the 25 newest events

#### Scenario: Out-of-range paging is clamped, not rejected
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?page=0&size=999`
- **THEN** the response status is 200, `page` = 1 and `size` = 200

#### Scenario: Empty date filters are ignored
- **GIVEN** registry events exist
- **WHEN** a client calls `GET /pinpad/api/registry/events?from=&to=`
- **THEN** the response status is 200 and `total` equals the count of all events

## Interfaces affected

- HTTP: `GET /pinpad/api/registry/events` (query params `page`, `size`, `from`, `to`); the error body shape of this route gains `error` = `invalid_parameter`.
- Python: `src/common/errors.py` (new `BadRequestError`); `src/api/registry.py` (`list_events`); `src/domain/registry/service.py` (`list_events`, parsing of `from` / `to` / `page` / `size`).
- Tests: `tests/test_registry.py`; new HTTP-level tests for `list_events` in the API layer.

## Clients

- The web app's Registry page (`frontend/src/pages/RegistryPage.tsx` via `listEvents` in `frontend/src/api/index.ts`) calls the route with `page`, `size`, `roomCode`, `eventType` and `decision`; it does not send `from`, `to` or `personCode` today.
- Any external caller of `GET /pinpad/api/registry/events` with `from` / `to` / `page` / `size` (API client over HTTP).
