# Design: room keypad lock

Status: proposed · Change: `lock-room-keypad-after-wrong-pins`

## Context (checked in the repo)

- `src/domain/access/service.py::execute` locks the room row with `SELECT ... FOR UPDATE`
  before validating. Concurrent attempts on one room, in any worker, therefore run one at a time.
- `src/domain/access/validator.py::validate` checks room, person, room active, person active,
  room PIN, then permission. Denials are returned in that order.
- `src/domain/registry/service.py` writes one `AccessEvent` per attempt (GRANTED, DENIED, or
  ERROR), with `room_id` set whenever the room exists, and `reason` set for denials.
- `access_events.created_at` uses the database `server_default now()`. Nothing is updated or deleted.
- Configuration is read in `src/config.py` through `Config`; `.env.example` is tracked.

## Event classes

Each attempt on an existing room is classified from its recorded event:

| Class | Events | Effect on the room's count |
|---|---|---|
| Failed | `reason` in {`INVALID_ROOM_PIN`, `PERSON_NOT_FOUND`} | counted |
| Reset | `decision` = GRANTED or ERROR, or `reason` in {`PERSON_HAS_NO_PERMISSION_FOR_ROOM`, `PERMISSION_NOT_YET_VALID`, `PERMISSION_EXPIRED`} | clears all earlier failures |
| Neutral | `ROOM_LOCKED`, `ROOM_INACTIVE`, `PERSON_INACTIVE`, `ROOM_NOT_FOUND`, `INVALID_CODE_*` | ignored |

`PERSON_NOT_FOUND` counts as a failure. Otherwise an attacker could enumerate person codes
without the lock ever counting them. Reset events are those that passed the room PIN check.

## Lock computation

Given the room, `N` = `ROOM_LOCK_MAX_WRONG_PINS`, `W` = `ROOM_LOCK_WINDOW_SECONDS`,
`L` = `ROOM_LOCK_DURATION_SECONDS`, and `now`:

1. `reset_at` = latest `created_at` of a Reset event for the room, or none.
2. `times` = the `created_at` values of the N most recent Failed events for the room with
   `created_at` after `reset_at`, newest first.
3. If fewer than N values exist, the room is not locked.
4. If `times[0] - times[N-1] > W`, the room is not locked. The N failures are not all within the window.
5. Otherwise `locked_until = times[0] + L`. The room is locked only while `now < locked_until`.
   Once that time passes, the same failures still satisfy steps 2 to 4, but the room is not
   locked, so the room opens without any stored state change.

A locked attempt writes a `ROOM_LOCKED` event, which is neutral. It never extends the lock.
When the lock time passes, the room opens with no action needed, because the count is
computed from the events again.

The check runs after the room row is found and before any person or PIN check, so it applies
to the right PIN too. The room row lock from `execute` keeps the count and the new event consistent.

## Response

A denied `ROOM_LOCKED` attempt keeps the existing envelope (`decision`, `eventType`, `reason`,
`message`, `eventId`) and adds `retryAfterSeconds`, the whole seconds until `locked_until`,
rounded up. Other denials do not get the field.

## Kiosk

`PinpadPage` shows `reason.ROOM_LOCKED` and the wait time, formatted `m:ss`, through translation
keys in `en.json` and `ro.json`. Wait time is the only number displayed, so the unit grammar does
not need plural rules.

## Trade-offs

- Because the lock is per room, one attacker can lock everyone out of a room for the duration.
  This is what the work item asks for.
- The clock is the application clock (`utcnow`). The stored `created_at` comes from the database
  clock. Both are assumed to agree within a few seconds (see assumptions).
- If `ROOM_LOCK_DURATION_SECONDS` is shorter than `ROOM_LOCK_WINDOW_SECONDS`, a lock can end while
  older failures are still in the window, so one more failure can re-lock the room. The defaults
  (300 and 300) avoid this.
