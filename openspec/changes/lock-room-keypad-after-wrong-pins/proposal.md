# Lock a room's keypad after repeated wrong PINs

Change: `lock-room-keypad-after-wrong-pins` · Issue: #8 · Risk: medium · Class: security

## Goal

Nothing stops someone from trying every 4-digit PIN at a door. After a configured number of
wrong PINs for one room within a configured window, the room refuses every further attempt
for a configured duration, including attempts with the right PIN. The state is derived from
the append-only `access_events` table, so it survives a restart and holds across several
gunicorn workers. The kiosk tells the person how long to wait, in English and Romanian.

## Non-goals

- No new table, cache, or in-memory counter. The lock is computed from `access_events` only.
- No lock per person or per person code. The lock is per room, as the work item asks.
- No alerting, notification, or admin "unlock" endpoint. Admins cannot clear a lock early.
- No change to how `INVALID_CODE_FORMAT` and `INVALID_CODE_LENGTH` are handled. Those
  requests are rejected before any event is written and do not count toward the lock.
- No change to the door hardware mock, presence (ENTER/EXIT) logic, or the registry API.
- No countdown animation on the kiosk. It shows the wait time once, from the response.
- No change to the 200 status code the attempt endpoint already returns for denials.
- Translating backend-generated English messages beyond the reason code and wait time.
