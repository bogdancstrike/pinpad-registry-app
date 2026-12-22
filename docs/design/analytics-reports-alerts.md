# Analytics, daily reports, and Monitoring alerts

Design for #11, #12, and #13.

## Shared backend and time rules

- Use `access_events` for traffic and denials, `room_presence` for stays and historical occupancy,
  and `mock_door_devices` for current door conditions. Count only `GRANTED` + `ENTER` or `EXIT`
  for traffic and only `DENIED` for denials. Group missing denial reasons as `UNSPECIFIED`.
  Hardware failures logged as `ERROR` belong in Monitoring.
- Put shared range validation, UTC conversion, and aggregate query builders in
  `src/domain/reporting/` with entry points in `service.py`. Use a bounded event query for counts,
  reason counts, and first/last entry. Aggregate stays separately before combining results by group
  so events and stays cannot multiply each other. Use outer joins for event dimensions.
- Treat existing naive timestamps as UTC. Configure the PostgreSQL app connection timezone to UTC
  for existing database defaults. Capture one UTC clock value per report or analytics request.
  Use half-open ranges `[start, end)` and return ISO 8601 timestamps with `Z`. The daily calendar and
  the analytics display both use UTC. On new successful access attempts, pass the same explicit
  timestamp to the presence and registry writes after taking the room lock.
- Keep `ix_access_events_created_at` for all-room time range scans. Add
  `ix_room_presence_exited_at` on `room_presence(exited_at)` for completed stays and the
  historical occupancy query. Keep the existing unique active-presence index.
- Register routes in `maps/endpoint.json` with thin handlers in `src/api/analytics.py`,
  `src/api/reports.py`, and `src/api/monitoring.py`. Use `get_db`, the existing request helpers,
  and the `PinpadError` format `{error, message, details?}`. Paths below include the QF
  `/pinpad` namespace. Validation failures use HTTP 422 with `validation_error` and the field
  name in `details.field`. Unexpected failures use HTTP 500.

## Analytics (#11)

**GET `/pinpad/api/analytics`** accepts optional `period=24h|7d|30d`, default `7d`. An unsupported
period returns 422. HTTP 200 returns the selected period, UTC start and end, bucket size in seconds,
entry buckets, denial counts, and per-room metrics.

- Use rolling windows ending at the captured clock. Anchor buckets at `start`, with 24 hourly
  buckets for `24h`, 7 daily buckets for `7d`, or 30 daily buckets for `30d`. Count entries in SQL,
  fill empty buckets with zero, and order by bucket start.
- Order `rooms` by entries descending, then room code ascending. Include rooms with entries or
  completed stays in the window. Combine events without a current room in a final row with null
  room fields. Sort `denialsByReason` by count descending, then reason ascending.
- Average the full elapsed seconds of stays whose exits fall in the window, including stays that
  started earlier. Return the mean rounded to a whole second and `completedStays` as its sample
  size. Return null for the mean when the sample is empty. Exclude negative durations from both.

Example response to `GET /pinpad/api/analytics?period=24h` (23 zero buckets omitted for brevity).

```json
{
  "period": "24h", "start": "2026-06-02T12:00:00Z", "end": "2026-06-03T12:00:00Z",
  "bucketSeconds": 3600,
  "entriesOverTime": [{"start": "2026-06-02T12:00:00Z", "entries": 3}],
  "denialsByReason": [{"reason": "INVALID_ROOM_PIN", "count": 2}],
  "rooms": [{"roomCode": "LAB", "roomName": "Lab", "entries": 3,
             "averageStaySeconds": 900, "completedStays": 2}]
}
```

## Daily report (#12)

**GET `/pinpad/api/reports/daily?date=YYYY-MM-DD`** requires a valid, completed UTC calendar
date. Missing, malformed, impossible, current, and future dates return 422. HTTP 200 returns
`date`, `timeZone`, `byRoom`, and `byDepartment`. Both sections report entries, exits,
denials by reason, a `peopleStillInside` array of `{personCode, personName}` objects, and
nullable first/last entry timestamps.

- Count day events from UTC midnight through the next midnight, exclusive. End-of-day occupancy
  means present immediately before the cutoff. Select stays with `entered_at < end` and
  `(exited_at IS NULL OR exited_at >= end)`, including overnight stays and later exits.
  Deduplicate by person ID within each group. A person inside two rooms appears once in each
  room and once in their department. Sort by person name ascending, then person code
  ascending. Return an empty array when nobody is still inside.
- Resolve room names and departments from the current records. Group whitespace-only and
  missing departments, and events without a known person, under a null department. Keep
  events with unresolved rooms in a null room group. Translate both null labels in the UI.
  Include groups with recorded activity or end-of-day occupants, even when entries are zero.
  Sort room rows by room code and department rows by department name, with null groups last.
  Sort denial reasons as in Analytics. No activity or occupancy yields two empty arrays.
- Current room names and department changes can affect old reports. Hard deletion leaves events
  in an unknown group and cascades stay records under the existing schema, so historical stay
  metrics reflect the retained records.

Example response to `GET /pinpad/api/reports/daily?date=2026-06-02`.

```json
{
  "date": "2026-06-02", "timeZone": "UTC",
  "byRoom": [{"roomCode": "LAB", "roomName": "Lab", "entries": 3, "exits": 2,
              "denialsByReason": [{"reason": "INVALID_ROOM_PIN", "count": 2}],
              "peopleStillInside": [{"personCode": "0023", "personName": "Test Person"}],
              "firstEntryAt": "2026-06-02T12:05:00Z",
              "lastEntryAt": "2026-06-02T12:35:00Z"}],
  "byDepartment": [{"department": "Engineering", "entries": 3, "exits": 2,
                    "denialsByReason": [{"reason": "INVALID_ROOM_PIN", "count": 2}],
                    "peopleStillInside": [{"personCode": "0023", "personName": "Test Person"}],
                    "firstEntryAt": "2026-06-02T12:05:00Z",
                    "lastEntryAt": "2026-06-02T12:35:00Z"}]
}
```

## Monitoring alerts (#13)

Put lifecycle rules in `src/domain/monitoring/alerts.py`. Each occurrence has its own ID.
Acknowledgment records the first operator and time independently of condition recovery.

| Kind | Opens when | Closes when |
| --- | --- | --- |
| `OVERSTAY` | An active stay exceeds `OVERSTAY_LIMIT_MINUTES` (positive integer, default 120). Open time is the threshold crossing. | The stay exits or the presence row is deleted. |
| `DOOR_OFFLINE` | `controller_online` becomes false. | `controller_online` becomes true. |
| `DOOR_FORCED_OPEN` | Door `state` becomes `FORCED_OPEN`. | Door `state` changes. |
| `DOOR_SENSOR_ERROR` | Door `state` becomes `SENSOR_ERROR`. | Door `state` changes. |

- Evaluate each door predicate after successful changes in the hardware service, in the same
  transaction as the mutation. Lock the device row before changing state. Reconcile all three
  predicates from the resulting flags and state, since offline can coexist with a state alert.
  A deleted device closes all of its alerts.
- Use the existing five-second Monitoring poll to discover overdue active stays. The exit
  transaction also evaluates the elapsed time, so an overstay that begins and ends between
  polls is recorded and closed together. Reconcile existing door faults on the first observation
  and use that time as their opening time. Reconcile deletions in the existing room/person delete
  transactions using the affected device and stay IDs before the cascade.
- Reconcile against current rows locked for update before writing alerts. During polling, process
  door and stay candidates in separate short transactions, one subject at a time, and recheck
  the condition after locking. The partial unique index enforces one open occurrence per kind
  and subject. Repeated observations retain the same ID and acknowledgment. Recovery sets
  `closed_at` once. A later fault on the same door or overstay on a new stay gets a new ID with
  empty acknowledgment fields. Limit changes apply to stays without an overstay alert.
- The demo has no operator login. Require an active Person selected by code and record the
  code and name as entered operator attribution. The server validates the selection and stamps
  the time. This attribution is self-reported.

**GET `/pinpad/api/monitoring/alerts`** takes no parameters. Reconcile current conditions and
return HTTP 200 with `{items: Alert[]}`, open occurrences only, newest first with ID as the
tie-breaker. Send `Cache-Control: no-store` so each poll reaches the server. An empty list is
HTTP 200. No endpoint-specific client errors.

Example response.

```json
{"items": [{"id": "192aa71a-7aa0-4ba5-8e3b-515b940186ee", "kind": "DOOR_OFFLINE",
            "roomCode": "LAB", "roomName": "Lab", "personCode": null, "personName": null,
            "openedAt": "2026-06-03T10:00:00Z", "closedAt": null, "acknowledgedAt": null,
            "acknowledgedBy": null}]}
```

**POST `/pinpad/api/monitoring/alerts/<alert_id>/acknowledge`** takes a UUID and JSON
`{personCode: string}`. Return HTTP 200 with one `Alert` object. Lock the alert row, then stamp
an open unacknowledged alert after resolving the operator. With a well-formed request, return
the stored acknowledgment on replay, including after recovery. A malformed UUID or malformed
body (including a blank code) returns 422. On the first acknowledgment an unknown or inactive
person code also returns 422. An unknown alert returns 404 `not_found`. A closed alert without
an acknowledgment returns 409 `conflict`.

Example body `{"personCode":"0023"}` and response for the alert above.

```json
{"id": "192aa71a-7aa0-4ba5-8e3b-515b940186ee", "kind": "DOOR_OFFLINE",
 "roomCode": "LAB", "roomName": "Lab", "personCode": null, "personName": null,
 "openedAt": "2026-06-03T10:00:00Z", "closedAt": null,
 "acknowledgedAt": "2026-06-03T10:02:00Z",
 "acknowledgedBy": {"personCode": "0023", "personName": "Test Person"}}
```

## Schema and migrations

- `0003_reporting_indexes` follows `0002_room_demo_pin` and adds the exit-time index.
  Analytics and Daily Report read existing columns. Downgrade drops the index.
- `0004_monitoring_alerts` adds `monitoring_alerts` and a matching ORM model in
  `src/domain/models.py`. Columns are `id` (UUID PK), `kind` (string, checked against the
  four kinds), `subject_id` (UUID, presence ID for overstay and device ID for door alerts),
  `room_code`, `room_name`, `person_code`, `person_name`, `opened_at`, `closed_at`,
  `acknowledged_at`, `acknowledged_by_person_code`, and `acknowledged_by_person_name`.
  Match existing code/name widths and use naive UTC `DateTime` columns. The subject ID, room
  fields, kind, and opened time are required. The person fields are required for overstay
  and null for door alerts. The three acknowledgment fields are all null or all set.
- Store labels at open or acknowledgment time and keep subject IDs without foreign keys so that
  history survives deletion. Add a partial unique index on `(kind, subject_id)` where
  `closed_at IS NULL` and a partial open-list index on `(opened_at, id)` with the same predicate.
  Declare matching PostgreSQL and SQLite index predicates in the model. Start with an empty
  table. Downgrade drops the alert table and its indexes.

## Frontend

- Add `/analytics` and `/reports/daily` to `App.tsx` navigation. Add typed functions to
  `frontend/src/api/index.ts` using the existing Axios client and React Query keys that include
  period or date. Reuse Ant Design controls, cards, tables, loading and empty states, and
  localized errors. Add English and Romanian keys for titles, metrics, and alert kinds. Reuse
  number formatting and extend the date formatter with explicit UTC display for the new views.
- `AnalyticsPage` uses a segmented period control, an entries bar chart with an accessible
  bucket table, a reason/count table, and a room ranking table with average duration and sample count.
- `DailyReportPage` defaults to yesterday UTC. A date picker sends its selected calendar label
  as `YYYY-MM-DD`. Two instances of a shared report table render room and department metrics.
  In both tables, show the names in `peopleStillInside` in response order alongside the
  count derived from the array length. Include both in print.
  Print the loaded report with `window.print()` and print CSS that hides the app shell controls,
  removes scroll/height limits, repeats table headers, and displays the date and UTC label.
  Render all rows for print and enable printing only for a successfully loaded selected date.
- Add an `AlertsPanel` to `MonitoringPage` with the same five-second interval as doors and
  occupancy. Reuse `DoorStateTag` for door conditions and show subject, opened time, and
  acknowledgment details. Load the existing People list on opening the acknowledgment dialog.
  Submit through a React Query mutation and invalidate the alerts query after success or a
  closed-alert conflict.

## Service-free verification and build order

Use `tests/conftest.py` in-memory SQLite sessions with explicit timestamps and an injected clock.
Test HTTP handlers in Flask request contexts with fixture-backed `get_db`. Compile the
PostgreSQL Alembic upgrade and downgrade offline and check the index predicates. Use Vitest
and Testing Library with `frontend/src/test/renderApp.tsx` and mocked API calls.

1. **Analytics API and index.** Test period validation, exact boundaries, zero buckets, stable
   ranking, denials versus errors, and completed/open/overnight stays. Exercise equivalent
   elapsed-time and bucket expressions through SQLite and compile their PostgreSQL forms.
2. **Analytics page.** Test switching windows, stale-response isolation, rendering, and
   loading/error/empty states.
3. **Daily Report API.** Test midnight entries and exits, a later exit, carry-in with zero events,
   missing dimensions, and date validation. Assert occupant codes and names, sort order
   (including tied names), empty arrays, and deduplication for multi-room occupants.
4. **Daily Report page.** Test date selection and stub `window.print` to verify that both complete
   tables and the selected date are rendered when printing is available. Verify that both
   tables show the occupant names in order and the count derived from the array length.
5. **Door alerts and acknowledgment.** Ship the migration, lifecycle hooks, routes, and panel
   together. Test each simulator transition and access-path door change, repeated observations,
   recovery, recurrence, acknowledgment replay and conflict, deletion, and transaction rollback.
   Test duplicate open rows against the database constraint and mock the UI polling/mutation.
6. **Overstay alerts.** Extend the working panel and lifecycle, with clock-driven tests at and
   beyond the limit, an exit between polls, deletion, repeat polls, and a new stay for the same
   person. Verify the panel renders both an overstay and door faults together.

## Open questions and chosen answers

- Which facility calendar? Use UTC for v1 and label it on screen and in print.
- Should historical reports freeze organization labels? Use the current room and department
  records. Persist alert labels because acknowledgments need a durable incident record.
- How should operators identify themselves? Use the selected active Person for the demo.
  Take acknowledgment identity from the authenticated principal when operator login is introduced.
- Is the stay limit configurable per room? Use one deployment-wide 120-minute default.
- Are notifications or incident history screens required? Keep v1 in Monitoring with on-screen
  polling. Retain closed occurrences and their acknowledgments in the database.
