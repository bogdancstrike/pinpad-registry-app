# Design: derive the room lock from `access_events`

## Why derived, not stored

A stored lock (a column or a cache entry) needs clearing, can drift from the registry, and is per
process if held in memory. The registry is already append-only and already holds every wrong PIN,
so the lock is a pure function of it:

    wrong(room) = access_events where room_id = :room and reason = 'INVALID_ROOM_PIN'
    reset(room) = access_events where room_id = :room and decision = 'GRANTED'

## Evaluation

Inside the attempt's transaction, after the room row lock is taken, load the events for the room
with `created_at > now - WINDOW - LOCK` (wrong PINs and GRANTED events, ordered by `created_at`) and
walk them in order, keeping a window of wrong-PIN times:

1. GRANTED → clear the window.
2. Wrong PIN at time `t` → add `t`, drop entries `<= t - WINDOW`. If the window holds `MAX_WRONG_PINS`
   entries, the room locks from `t` until `t + LOCK`, and the window is cleared.
3. After the walk, the room is locked when the last lock end is `> now`; `retryAfterSeconds` is
   `ceil(lock_end - now)`.

The bound `now - WINDOW - LOCK` is safe: a lock still active at `now` was triggered after
`now - LOCK`, and its wrong PINs lie within `WINDOW` before that.

## Concurrency and restarts

The attempt already holds `SELECT ... FOR UPDATE` on the room, so two workers cannot both count the
same sixth attempt. State lives only in Postgres, so a restart or a new worker sees the same lock.

## Clock

`access_events.created_at` uses the database `now()` as its default. The lock check must use the same
clock, so `now` is taken from the database (see assumptions), not from the application host.

## Response

A denied attempt keeps its shape and gains two fields when `reason = ROOM_LOCKED`:
`retryAfterSeconds` (integer, rounded up) and `lockedUntil` (ISO 8601 UTC). The kiosk uses
`retryAfterSeconds` for its countdown.
