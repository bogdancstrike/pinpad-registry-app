# access-lockout

## ADDED Requirements

### Requirement: Room lock after repeated wrong PINs
The system SHALL lock a room when `ACCESS_LOCKOUT_MAX_WRONG_PINS` wrong room PINs (reason
`INVALID_ROOM_PIN`) are recorded for that room within `ACCESS_LOCKOUT_WINDOW_SECONDS`. While locked,
every access attempt on the room SHALL be denied with reason `ROOM_LOCKED`, whether or not the PIN is
correct. The lock SHALL last `ACCESS_LOCKOUT_SECONDS` from the wrong PIN that triggered it.

#### Scenario: Sixth attempt is refused even with the right PIN
- **GIVEN** the room `SERVER_ROOM` has five `INVALID_ROOM_PIN` events in the last 5 minutes
- **WHEN** a person submits the correct composed code `12340023`
- **THEN** the response has `decision` `DENIED` and `reason` `ROOM_LOCKED`
- **AND** no `room_presence` row is created or changed for that person
- **AND** a new `access_events` row with `decision` `DENIED` and `reason` `ROOM_LOCKED` is appended

#### Scenario: Fifth wrong PIN starts the lock
- **GIVEN** the room `SERVER_ROOM` has four `INVALID_ROOM_PIN` events in the last 5 minutes
- **WHEN** a wrong PIN is submitted for `SERVER_ROOM` (`99990023`)
- **THEN** the response has `reason` `INVALID_ROOM_PIN`
- **AND** the next attempt on `SERVER_ROOM` with the correct code `12340023` is denied with `reason` `ROOM_LOCKED`

#### Scenario: Wrong PINs outside the window do not lock
- **GIVEN** the room `SERVER_ROOM` has four `INVALID_ROOM_PIN` events older than 5 minutes
- **WHEN** a wrong PIN is submitted for `SERVER_ROOM` (`99990023`)
- **THEN** the response has `reason` `INVALID_ROOM_PIN`
- **AND** a following attempt with the correct code `12340023` is `GRANTED` with `eventType` `ENTER`

#### Scenario: Attempts rejected before the PIN check do not count
- **GIVEN** the room `SERVER_ROOM` has four `INVALID_ROOM_PIN` events in the last 5 minutes
- **WHEN** four attempts with an unknown person code (`12349999`) are submitted
- **THEN** each response has `reason` `PERSON_NOT_FOUND`
- **AND** a following attempt with a wrong PIN for a known person (`99990023`) is `INVALID_ROOM_PIN`, not `ROOM_LOCKED`

### Requirement: Correct entry restarts the count
A `GRANTED` event for a room SHALL restart the wrong-PIN count for that room.

#### Scenario: Correct entry before the limit restarts the count
- **GIVEN** the room `SERVER_ROOM` has four `INVALID_ROOM_PIN` events in the last 5 minutes
- **AND** a person was granted entry to `SERVER_ROOM` after the last of them
- **WHEN** four more wrong PINs are submitted for `SERVER_ROOM`
- **THEN** each response has `reason` `INVALID_ROOM_PIN`
- **AND** a following attempt with the correct code `12340023` is `GRANTED`

### Requirement: Denied attempts during a lock do not extend it
Attempts denied with `ROOM_LOCKED` SHALL NOT count as wrong PINs and SHALL NOT move the end of the lock.

#### Scenario: Retries during the lock do not extend it
- **GIVEN** the room `SERVER_ROOM` was locked at 10:00:00 UTC and `lockedUntil` is 10:05:00 UTC
- **WHEN** ten attempts are submitted between 10:01:00 and 10:02:00 UTC
- **THEN** every response has `reason` `ROOM_LOCKED`
- **AND** the `retryAfterSeconds` of a response at 10:02:00 UTC is 180

### Requirement: The room opens again by itself
A locked room SHALL accept attempts again once `lockedUntil` has passed, without any action by an
administrator.

#### Scenario: Room opens after the lock period
- **GIVEN** the room `SERVER_ROOM` was locked at 10:00:00 UTC
- **WHEN** a person submits the correct code `12340023` at 10:05:01 UTC
- **THEN** the response has `decision` `GRANTED` and `eventType` `ENTER`

### Requirement: The lock survives restarts and multiple workers
The lock SHALL be computed from `access_events` on every attempt, with no in-process state, so that
every gunicorn worker and every restart of the backend applies the same lock.

#### Scenario: Lock is still applied after a restart
- **GIVEN** the room `SERVER_ROOM` was locked by five wrong PINs and the backend is restarted
- **WHEN** a person submits the correct code `12340023` to the restarted backend within the lock period
- **THEN** the response has `reason` `ROOM_LOCKED`

#### Scenario: Lock is applied by every worker
- **GIVEN** the room `SERVER_ROOM` was locked by a wrong PIN handled by worker A
- **WHEN** the next attempt for `SERVER_ROOM` is handled by worker B
- **THEN** the response has `reason` `ROOM_LOCKED`

### Requirement: Locks are per room
A lock on one room SHALL NOT affect attempts on other rooms.

#### Scenario: Another room still opens
- **GIVEN** the room `SERVER_ROOM` is locked
- **WHEN** a person submits the correct code for `ARCHIVE_ROOM` (`77770041`)
- **THEN** the response has `decision` `GRANTED` and `eventType` `ENTER`

### Requirement: Limits come from configuration
The limits SHALL be read from the environment at start-up with these defaults:
`ACCESS_LOCKOUT_MAX_WRONG_PINS=5`, `ACCESS_LOCKOUT_WINDOW_SECONDS=300`, `ACCESS_LOCKOUT_SECONDS=300`.
Each value MUST be a positive integer; otherwise the application SHALL refuse to start.

#### Scenario: Configured limits are applied
- **GIVEN** `ACCESS_LOCKOUT_MAX_WRONG_PINS=3` and `ACCESS_LOCKOUT_WINDOW_SECONDS=60`
- **WHEN** three wrong PINs are submitted for `SERVER_ROOM` within 60 seconds
- **THEN** the fourth attempt with the correct code `12340023` has `reason` `ROOM_LOCKED`

#### Scenario: Invalid limit stops start-up
- **GIVEN** `ACCESS_LOCKOUT_SECONDS=0` in the environment
- **WHEN** the backend starts
- **THEN** start-up fails with an error naming `ACCESS_LOCKOUT_SECONDS`

### Requirement: Kiosk shows the time to wait
When the reason is `ROOM_LOCKED`, the kiosk result screen SHALL show the remaining wait as `mm:ss`
in the language selected in the interface, and return to the keypad when the wait is over.

#### Scenario: English countdown
- **GIVEN** the interface language is English and the kiosk for `SERVER_ROOM` is open
- **WHEN** a sixth attempt is refused with `retryAfterSeconds` 300
- **THEN** the screen shows the text "Room locked. Try again in 05:00" and the reason "The room is locked after too many wrong PINs."

#### Scenario: Romanian countdown
- **GIVEN** the interface language is Română and the kiosk for `SERVER_ROOM` is open
- **WHEN** a sixth attempt is refused with `retryAfterSeconds` 300
- **THEN** the screen shows the text "Cameră blocată. Reîncercați peste 05:00" and the reason "Camera este blocată după prea multe PIN-uri greșite."

#### Scenario: Kiosk returns to the keypad at zero
- **GIVEN** the kiosk shows a lock countdown that started at 00:02
- **WHEN** two seconds pass
- **THEN** the screen shows the keypad again and the countdown is no longer shown

### Requirement: Limits are documented
`.env.example` SHALL list the three variables with their defaults and a one-line description, and the
README SHALL describe the lock rule and the variables.

#### Scenario: Operator finds the limits
- **GIVEN** an operator copies `.env.example` to `.env`
- **WHEN** they read the file and the README's access section
- **THEN** both name `ACCESS_LOCKOUT_MAX_WRONG_PINS`, `ACCESS_LOCKOUT_WINDOW_SECONDS` and `ACCESS_LOCKOUT_SECONDS` with their defaults of 5, 300 and 300

### Requirement: Denial reasons
The access attempt response reason set SHALL include `ROOM_LOCKED`. A denied response with `ROOM_LOCKED`
SHALL also carry `retryAfterSeconds` (integer) and `lockedUntil` (ISO 8601, UTC). Other denied responses
are unchanged.

#### Scenario: Registry shows the lock
- **GIVEN** a `ROOM_LOCKED` attempt was recorded for `SERVER_ROOM`
- **WHEN** the registry is queried with `GET /pinpad/api/registry/events?roomCode=SERVER_ROOM`
- **THEN** the item has `decision` `DENIED` and `reason` `ROOM_LOCKED`
