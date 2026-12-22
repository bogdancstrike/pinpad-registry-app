"""Acceptance tests: lock a room's keypad after repeated wrong PINs (issue #8).

Driven through src.domain.access.service.execute, the function POST
/api/access/attempt calls. Each attempt is committed, as get_db does per
request. Tests that need a fixed clock pass `now=` (a keyword the
implementation adds to execute). Limits are read from Config at call time, so
the monkeypatched value in test_configured_limits_are_used takes effect.

Guard tests (reset, no wait time) also drive ROOM-2 to a lock as a control:
that shows the same failures would lock the room, so the reset is what keeps
LAB open.
"""
from datetime import datetime, timedelta

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from src.config import Config
from src.domain.access import service
from src.domain.hardware import service as door_service
from src.domain.models import AccessEvent, AccessPermission, Person, Room, RoomPresence

CORRECT = "12340023"       # room PIN 1234 + authorised person 0023
WRONG_PIN = "99990023"     # wrong room PIN, known person
UNKNOWN_PERSON = "12349999"
T0 = datetime(2025, 3, 4, 10, 0, 0)


def attempt(engine, code, *, room="LAB", now=None):
    payload = {"roomCode": room, "enteredCode": code}
    with Session(engine) as s:
        if now is None:
            result = service.execute(s, payload)
        else:
            result = service.execute(s, payload, now=now)
        s.commit()
    return result


def attempts(engine, code, n, *, room="LAB"):
    return [attempt(engine, code, room=room) for _ in range(n)]


def seed_failures(engine, times, *, room="LAB", reason="INVALID_ROOM_PIN"):
    """Record past denials directly, as if the app had written them at these times."""
    with Session(engine) as s:
        room_row = s.scalar(select(Room).where(Room.code == room))
        person = s.scalar(select(Person).where(Person.person_code == "0023"))
        for at in times:
            s.add(AccessEvent(
                person_id=person.id, room_id=room_row.id, event_type="DENIED",
                decision="DENIED", reason=reason, raw_code_masked="****0023", created_at=at,
            ))
        s.commit()


def count_events(engine, reason):
    with Session(engine) as s:
        return s.scalar(select(func.count()).select_from(AccessEvent).where(AccessEvent.reason == reason))


def door_snapshot(engine, room_code):
    with Session(engine) as s:
        room = s.scalar(select(Room).where(Room.code == room_code))
        return door_service.get_state(s, room.id)


def presence_rows(engine):
    with Session(engine) as s:
        return s.scalar(select(func.count()).select_from(RoomPresence))


def revoke_permission(engine, room_code):
    with Session(engine) as s:
        person = s.scalar(select(Person).where(Person.person_code == "0023"))
        room = s.scalar(select(Room).where(Room.code == room_code))
        perm = s.scalar(select(AccessPermission).where(
            AccessPermission.person_id == person.id, AccessPermission.room_id == room.id))
        perm.active = False
        s.commit()


# ── lock-sixth-attempt-denied ───────────────────────────────────────────────
def test_sixth_attempt_denied_even_with_right_pin(seeded):
    attempts(seeded, WRONG_PIN, 5)
    door_before = door_snapshot(seeded, "LAB")
    presence_before = presence_rows(seeded)
    locked_events_before = count_events(seeded, "ROOM_LOCKED")

    result = attempt(seeded, CORRECT)

    assert result["decision"] == "DENIED"
    assert result["reason"] == "ROOM_LOCKED"
    assert door_snapshot(seeded, "LAB") == door_before
    assert presence_rows(seeded) == presence_before
    assert count_events(seeded, "ROOM_LOCKED") == locked_events_before + 1


# ── lock-unknown-person-counts ──────────────────────────────────────────────
def test_unknown_person_codes_count_toward_lock(seeded):
    results = attempts(seeded, UNKNOWN_PERSON, 5)
    assert all(r["reason"] == "PERSON_NOT_FOUND" for r in results)

    result = attempt(seeded, CORRECT)

    assert result["decision"] == "DENIED"
    assert result["reason"] == "ROOM_LOCKED"


# ── lock-fifth-wrong-pin-reported ───────────────────────────────────────────
def test_fifth_wrong_pin_reported_as_invalid_then_locked(seeded):
    attempts(seeded, WRONG_PIN, 4)

    fifth = attempt(seeded, WRONG_PIN)
    assert fifth["reason"] == "INVALID_ROOM_PIN"

    sixth = attempt(seeded, CORRECT)
    assert sixth["reason"] == "ROOM_LOCKED"


# ── lock-remaining-seconds ──────────────────────────────────────────────────
def test_remaining_lock_time_in_retry_after_seconds(seeded):
    now = datetime.utcnow()
    seed_failures(seeded, [now - timedelta(seconds=100)] * 5)

    result = attempt(seeded, CORRECT, now=now)

    assert result["reason"] == "ROOM_LOCKED"
    assert result["retryAfterSeconds"] == 200


# ── denial-without-wait-time ────────────────────────────────────────────────
def test_other_denials_carry_no_retry_after_seconds(seeded):
    result = attempt(seeded, WRONG_PIN)
    assert result["reason"] == "INVALID_ROOM_PIN"
    assert "retryAfterSeconds" not in result

    # Control: the field does appear on ROOM_LOCKED, so its absence above is meaningful.
    attempts(seeded, WRONG_PIN, 5, room="ROOM-2")
    locked = attempt(seeded, CORRECT, room="ROOM-2")
    assert locked["reason"] == "ROOM_LOCKED"
    assert "retryAfterSeconds" in locked


# ── reset-on-correct-entry ──────────────────────────────────────────────────
def test_correct_entry_before_limit_starts_the_count_again(seeded):
    attempts(seeded, WRONG_PIN, 4)
    # Control: five wrong PINs on ROOM-2 lock it, so the same count would lock LAB without the reset.
    attempts(seeded, WRONG_PIN, 5, room="ROOM-2")
    assert attempt(seeded, CORRECT, room="ROOM-2")["reason"] == "ROOM_LOCKED"

    granted = attempt(seeded, CORRECT)
    assert granted["decision"] == "GRANTED"

    later = attempts(seeded, WRONG_PIN, 4)
    assert all(r["reason"] == "INVALID_ROOM_PIN" for r in later)


# ── reset-on-no-permission ──────────────────────────────────────────────────
def test_correct_pin_without_permission_resets_the_count(seeded):
    attempts(seeded, WRONG_PIN, 4)
    attempts(seeded, WRONG_PIN, 5, room="ROOM-2")  # control: five would lock ROOM-2
    assert attempt(seeded, CORRECT, room="ROOM-2")["reason"] == "ROOM_LOCKED"

    revoke_permission(seeded, "LAB")
    denied = attempt(seeded, CORRECT)
    assert denied["reason"] == "PERSON_HAS_NO_PERMISSION_FOR_ROOM"

    later = attempts(seeded, WRONG_PIN, 4)
    assert all(r["reason"] == "INVALID_ROOM_PIN" for r in later)


# ── window-from-events ──────────────────────────────────────────────────────
def test_failures_spread_beyond_the_window_do_not_lock(seeded):
    seed_failures(seeded, [
        T0,
        T0 + timedelta(minutes=1),
        T0 + timedelta(minutes=2),
        T0 + timedelta(minutes=3),
    ])
    seed_failures(seeded, [T0 + timedelta(minutes=5, seconds=1)])

    result = attempt(seeded, CORRECT, now=T0 + timedelta(minutes=5, seconds=2))

    assert result["decision"] == "GRANTED"


# ── lock-survives-restart-and-workers ───────────────────────────────────────
def test_lock_survives_restart_and_applies_to_every_worker(db_path, seeded):
    worker_a = create_engine(f"sqlite:///{db_path}")
    attempts(worker_a, WRONG_PIN, 5)
    worker_a.dispose()  # simulated restart: nothing in memory survives

    worker_b = create_engine(f"sqlite:///{db_path}")
    try:
        result = attempt(worker_b, CORRECT)
    finally:
        worker_b.dispose()

    assert result["reason"] == "ROOM_LOCKED"


# ── room-reopens-by-itself ──────────────────────────────────────────────────
def test_room_opens_by_itself_after_the_lock_time(seeded):
    seed_failures(seeded, [T0] * 5)

    before = attempt(seeded, CORRECT, now=T0 + timedelta(seconds=299))
    assert before["reason"] == "ROOM_LOCKED"
    assert before["retryAfterSeconds"] == 1

    after = attempt(seeded, CORRECT, now=T0 + timedelta(seconds=300))
    assert after["decision"] == "GRANTED"


# ── other-rooms-unaffected ──────────────────────────────────────────────────
def test_lock_applies_only_to_the_room_whose_failures_caused_it(seeded):
    attempts(seeded, WRONG_PIN, 5)
    assert attempt(seeded, CORRECT)["reason"] == "ROOM_LOCKED"  # given: LAB is locked

    result = attempt(seeded, CORRECT, room="ROOM-2")

    assert result["decision"] == "GRANTED"


# ── limits-from-configuration ───────────────────────────────────────────────
def test_configured_limits_are_used(seeded, monkeypatch):
    monkeypatch.setattr(Config, "ROOM_LOCK_MAX_WRONG_PINS", 3)
    attempts(seeded, WRONG_PIN, 3)

    result = attempt(seeded, CORRECT)

    assert result["reason"] == "ROOM_LOCKED"
