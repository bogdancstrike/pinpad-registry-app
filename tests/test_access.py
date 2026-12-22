from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from src.common.errors import ValidationError
from src.domain.access import parser, service, validator
from src.domain.models import AccessEvent, RoomPresence
from src.domain.presence import service as presence


def test_parse_preserves_leading_zeroes_and_trims_whitespace():
    assert parser.parse(" 12340023 ") == ("1234", "0023")


@pytest.mark.parametrize(("code", "reason"), [
    (None, "INVALID_CODE_FORMAT"), ("", "INVALID_CODE_FORMAT"),
    ("1234abcd", "INVALID_CODE_FORMAT"), ("1234 023", "INVALID_CODE_FORMAT"),
    ("1234002", "INVALID_CODE_LENGTH"), ("123400230", "INVALID_CODE_LENGTH"),
])
def test_parse_rejects_bad_codes(code, reason):
    with pytest.raises(ValidationError) as exc:
        parser.parse(code)
    assert exc.value.details["reason"] == reason


@pytest.mark.parametrize("reason", [
    "ROOM_NOT_FOUND", "PERSON_NOT_FOUND", "ROOM_INACTIVE", "PERSON_INACTIVE",
    "INVALID_ROOM_PIN", "PERSON_HAS_NO_PERMISSION_FOR_ROOM",
    "PERMISSION_NOT_YET_VALID", "PERMISSION_EXPIRED",
])
def test_validation_denial_reasons(db, setup_access, reason):
    room, person, permission = setup_access
    pin = "1234"
    if reason == "ROOM_NOT_FOUND":
        room = None
    elif reason == "PERSON_NOT_FOUND":
        person = None
    elif reason == "ROOM_INACTIVE":
        room.active = False
    elif reason == "PERSON_INACTIVE":
        person.active = False
    elif reason == "INVALID_ROOM_PIN":
        pin = "9999"
    elif reason == "PERSON_HAS_NO_PERMISSION_FOR_ROOM":
        permission.active = False
    elif reason == "PERMISSION_NOT_YET_VALID":
        permission.valid_from = datetime.utcnow() + timedelta(days=1)
    elif reason == "PERMISSION_EXPIRED":
        permission.valid_until = datetime.utcnow() - timedelta(days=1)
    db.flush()
    result = validator.validate(db, room=room, person=person, pin=pin)
    assert not result.allowed
    assert result.reason == reason


def test_validation_allows_current_permission(db, setup_access):
    room, person, permission = setup_access
    permission.valid_from = datetime.utcnow() - timedelta(days=1)
    permission.valid_until = datetime.utcnow() + timedelta(days=1)
    db.flush()
    result = validator.validate(db, room=room, person=person, pin="1234")
    assert result.allowed and result.reason is None


def test_enter_exit_updates_presence_and_registry(db, setup_access):
    room, person, _ = setup_access
    payload = {"roomCode": room.code, "enteredCode": "12340023"}
    assert presence.resolve_event_type(db, person.id, room.id) == "ENTER"
    enter = service.execute(db, payload)
    assert (enter["decision"], enter["eventType"]) == ("GRANTED", "ENTER")
    occupancy = presence.current_occupancy(db)
    assert len(occupancy) == 1
    assert occupancy[0]["personCode"] == "0023" and occupancy[0]["roomCode"] == "LAB"
    assert presence.resolve_event_type(db, person.id, room.id) == "EXIT"
    exit_ = service.execute(db, payload)
    assert (exit_["decision"], exit_["eventType"]) == ("GRANTED", "EXIT")
    assert presence.current_occupancy(db) == []
    record = db.scalar(select(RoomPresence))
    assert not record.active and record.exited_at is not None
    events = db.scalars(select(AccessEvent)).all()
    assert [event.event_type for event in events] == ["ENTER", "EXIT"]
    assert all(event.raw_code_masked == "****0023" for event in events)
    assert presence.mark_exited(db, person.id, room.id) is None


def test_denied_attempt_is_recorded_without_presence(db, setup_access):
    room, _, _ = setup_access
    result = service.execute(db, {"roomCode": room.code, "enteredCode": "99990023"})
    assert (result["decision"], result["reason"]) == ("DENIED", "INVALID_ROOM_PIN")
    event = db.scalar(select(AccessEvent))
    assert event.raw_code_masked == "****0023" and event.reason == result["reason"]
    assert presence.current_occupancy(db) == []
