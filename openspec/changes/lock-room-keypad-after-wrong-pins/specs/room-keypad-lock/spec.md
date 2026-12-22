# room-keypad-lock

## ADDED Requirements

### Requirement: Lock a room after repeated wrong PINs
The access attempt SHALL deny every attempt on a room with reason `ROOM_LOCKED` while the room is
locked. A room is locked when `ROOM_LOCK_MAX_WRONG_PINS` (default 5) failed attempts for that room
happened within `ROOM_LOCK_WINDOW_SECONDS` (default 300), counted from the most recent failure. The
lock lasts `ROOM_LOCK_DURATION_SECONDS` (default 300) from the most recent of those failures. A failed
attempt is one recorded with reason `INVALID_ROOM_PIN` or `PERSON_NOT_FOUND`.

#### Scenario: Sixth attempt is refused even with the right PIN
- **GIVEN** room `LAB` exists with the default limits (5 wrong PINs in 300 seconds)
- **AND** five attempts with a wrong room PIN for `LAB` were made within 5 minutes
- **WHEN** an attempt with the correct full code for an authorised person is made on `LAB`
- **THEN** the response has `decision` `DENIED` and `reason` `ROOM_LOCKED`
- **AND** the door state for `LAB` is unchanged and no presence row changes
- **AND** a new `access_events` row with `reason` `ROOM_LOCKED` exists for `LAB`

#### Scenario: Unknown person codes count toward the lock
- **GIVEN** room `LAB` exists with the default limits
- **WHEN** five attempts with an unknown person code are made on `LAB` within 5 minutes, and then one more attempt is made
- **THEN** the sixth attempt returns `decision` `DENIED` and `reason` `ROOM_LOCKED`

#### Scenario: Fifth wrong PIN is still reported as a wrong PIN
- **GIVEN** room `LAB` has four failed attempts within the window
- **WHEN** a fifth wrong PIN is entered on `LAB`
- **THEN** the response has `reason` `INVALID_ROOM_PIN`
- **AND** the next attempt on `LAB` returns `reason` `ROOM_LOCKED`

### Requirement: Wait time in the denial
A denied `ROOM_LOCKED` response SHALL include `retryAfterSeconds`, the whole seconds left on the lock,
rounded up. It SHALL NOT appear on other denials.

#### Scenario: Remaining time is reported
- **GIVEN** room `LAB` was locked 100 seconds ago with the default duration
- **WHEN** an attempt is made on `LAB`
- **THEN** the response has `reason` `ROOM_LOCKED` and `retryAfterSeconds` equal to 200

#### Scenario: Other denials carry no wait time
- **WHEN** an attempt with a wrong room PIN is denied with `INVALID_ROOM_PIN`
- **THEN** the response has no `retryAfterSeconds` field

### Requirement: Correct entry resets the count
A Reset event SHALL clear all earlier failed attempts for the room. A Reset event is a GRANTED or ERROR
decision, or a denial with reason `PERSON_HAS_NO_PERMISSION_FOR_ROOM`, `PERMISSION_NOT_YET_VALID` or
`PERMISSION_EXPIRED`. These show the room PIN was correct.

#### Scenario: Correct entry before the limit starts the count again
- **GIVEN** room `LAB` has four failed attempts within the window
- **WHEN** an attempt with the correct full code for an authorised person succeeds with `GRANTED`
- **AND** four more wrong PINs are entered on `LAB` within the window
- **THEN** each of those four responses has `reason` `INVALID_ROOM_PIN`
- **AND** the room is not locked

#### Scenario: Correct PIN for a person without permission resets the count
- **GIVEN** room `LAB` has four failed attempts within the window
- **WHEN** an attempt with the correct room PIN and a person with no permission for `LAB` is denied with `PERSON_HAS_NO_PERMISSION_FOR_ROOM`
- **AND** four more wrong PINs are entered on `LAB`
- **THEN** the room is not locked

### Requirement: Window is measured from the events
The lock SHALL be computed from `access_events` on each attempt, under the existing per-room row lock. No
in-memory state, cache, or new table is used, so the lock holds after a restart and across workers.

#### Scenario: Failures spread beyond the window do not lock the room
- **GIVEN** four failed attempts on `LAB` at 10:00:00, 10:01:00, 10:02:00 and 10:03:00
- **AND** a fifth failed attempt on `LAB` at 10:05:01
- **WHEN** an attempt with the correct full code for an authorised person is made at 10:05:02
- **THEN** the response has `decision` `GRANTED`

#### Scenario: Lock survives a restart and applies to every worker
- **GIVEN** five failed attempts on `LAB` were recorded through worker A and the application was restarted
- **WHEN** an attempt is made on `LAB` through worker B
- **THEN** the response has `reason` `ROOM_LOCKED`

### Requirement: Room opens again by itself
Once the lock time has passed, the room SHALL accept attempts again with no admin action. The count is
recomputed from the events, so the earlier failures do not carry over after the lock has expired.

#### Scenario: Room opens when the time has passed
- **GIVEN** room `LAB` was locked at 10:00:00 with the default duration
- **WHEN** an attempt with the correct full code for an authorised person is made at 10:04:59
- **THEN** the response has `reason` `ROOM_LOCKED` and `retryAfterSeconds` equal to 1
- **WHEN** the same attempt is made at 10:05:00
- **THEN** the response has `decision` `GRANTED`

### Requirement: Other rooms are not affected
A lock SHALL apply only to the room whose failures caused it.

#### Scenario: Another room still opens
- **GIVEN** room `LAB` is locked
- **WHEN** an attempt with the correct full code for an authorised person is made on room `ROOM-2`
- **THEN** the response has `decision` `GRANTED`

### Requirement: Limits are configuration
`ROOM_LOCK_MAX_WRONG_PINS`, `ROOM_LOCK_WINDOW_SECONDS` and `ROOM_LOCK_DURATION_SECONDS` SHALL be read from
the environment with the defaults above. They SHALL be documented in `.env.example` and in the README.

#### Scenario: Configured limit is used
- **GIVEN** the environment sets `ROOM_LOCK_MAX_WRONG_PINS=3`
- **WHEN** three wrong PINs are entered on `LAB` within the window
- **THEN** the next attempt on `LAB` returns `reason` `ROOM_LOCKED`

#### Scenario: Limits are documented
- **WHEN** a reader opens `.env.example` and the README configuration section
- **THEN** both list the three variables with their defaults and their meaning

### Requirement: Kiosk shows the wait time in English and Romanian
The kiosk SHALL show the reason `ROOM_LOCKED` and the wait time, formatted `m:ss`, in the language the
interface is using. English and Romanian SHALL both be supported.

#### Scenario: English wait message
- **GIVEN** the interface language is English
- **WHEN** the kiosk for `LAB` receives `ROOM_LOCKED` with `retryAfterSeconds` 272
- **THEN** the result screen shows the room is locked for too many wrong PINs
- **AND** the screen shows "Try again in 4:32."

#### Scenario: Romanian wait message
- **GIVEN** the interface language is Romanian
- **WHEN** the kiosk for `LAB` receives `ROOM_LOCKED` with `retryAfterSeconds` 272
- **THEN** the result screen shows the room is blocked after too many wrong PINs, with Romanian diacritics
- **AND** the screen shows "Reîncercați peste 4:32."

#### Scenario: Locale files stay in step
- **WHEN** the locale files are checked
- **THEN** `ro.json` defines the same keys as `en.json`, including `reason.ROOM_LOCKED` and the wait message key
