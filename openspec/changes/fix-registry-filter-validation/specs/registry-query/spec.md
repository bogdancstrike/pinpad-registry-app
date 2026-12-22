# registry-query

## ADDED Requirements

### Requirement: Unreadable paging parameters are rejected with 400
`GET /pinpad/api/registry/events` SHALL answer 400 when `page` or `size` is present but is not an integer.
The body SHALL carry the error code `invalid_parameter` and `details.parameter` naming the parameter.

#### Scenario: Non-numeric page
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?page=abc`
- **THEN** the response status is 400, the body's `error` is `invalid_parameter` and `details.parameter` is `page`

#### Scenario: Non-integer size
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?size=2.5`
- **THEN** the response status is 400, the body's `error` is `invalid_parameter` and `details.parameter` is `size`

#### Scenario: Empty page
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?page=`
- **THEN** the response status is 400 and `details.parameter` is `page`

### Requirement: Unreadable dates are rejected with 400
`from` and `to` SHALL accept an ISO-8601 date (`YYYY-MM-DD`) or date-time without a UTC offset.
Any other value SHALL answer 400 with `invalid_parameter` and `details.parameter` naming `from` or `to`.

#### Scenario: Relative word as from
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?from=yesterday`
- **THEN** the response status is 400, the body's `error` is `invalid_parameter` and `details.parameter` is `from`

#### Scenario: Impossible date as to
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?to=2026-02-30`
- **THEN** the response status is 400 and `details.parameter` is `to`

#### Scenario: Date with UTC offset
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?from=2026-12-01T00:00:00Z`
- **THEN** the response status is 400 and `details.parameter` is `from`

### Requirement: A date-only to includes the whole day
When `to` is a date only, events created at any time on that date SHALL be included.

#### Scenario: Late-evening event on the to date
- **GIVEN** an event was created at 2026-12-01 23:30:00 and another at 2026-12-02 00:00:00
- **WHEN** a client requests `GET /pinpad/api/registry/events?to=2026-12-01`
- **THEN** the response contains the 2026-12-01 23:30 event and does not contain the 2026-12-02 event

#### Scenario: Date-only from still starts at midnight
- **GIVEN** an event was created at 2026-12-01 00:00:00 and another at 2026-11-30 23:59:59
- **WHEN** a client requests `GET /pinpad/api/registry/events?from=2026-12-01`
- **THEN** the response contains the 2026-12-01 00:00 event and does not contain the 2026-11-30 event

### Requirement: Valid requests are unchanged
For requests whose parameters can be read, the response SHALL be the same as before this change.

#### Scenario: Valid paging and date-time bounds
- **GIVEN** events exist at 2024-01-01 12:00 and 2024-01-03 12:00
- **WHEN** a client requests `GET /pinpad/api/registry/events?page=1&size=10&from=2024-01-02T00:00:00&to=2024-01-04T00:00:00`
- **THEN** the response status is 200 and `total` is 1

#### Scenario: Out-of-range numbers are still clamped
- **GIVEN** the registry holds events
- **WHEN** a client requests `GET /pinpad/api/registry/events?page=0&size=999`
- **THEN** the response status is 200, `page` is 1 and `size` is 200
