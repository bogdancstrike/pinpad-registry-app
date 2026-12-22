from datetime import datetime, timedelta

import pytest

from src.domain.models import AccessEvent, Person, Room
from src.domain.registry.service import list_events


@pytest.fixture
def events(db, setup_access):
    room, person, _ = setup_access
    other_room = Room(code="STORE", name="Store", pin_hash="hash")
    other_person = Person(person_code="0041", full_name="Other Person")
    db.add_all([other_room, other_person])
    db.flush()
    base = datetime(2024, 1, 1, 12)
    db.add_all([
        AccessEvent(room_id=room.id, person_id=person.id, event_type="ENTER", decision="GRANTED", created_at=base),
        AccessEvent(room_id=room.id, person_id=other_person.id, event_type="DENIED", decision="DENIED", created_at=base + timedelta(days=1)),
        AccessEvent(room_id=other_room.id, person_id=person.id, event_type="EXIT", decision="GRANTED", created_at=base + timedelta(days=2)),
        AccessEvent(event_type="DENIED", decision="DENIED", created_at=base + timedelta(days=3)),
    ])
    db.flush()


@pytest.mark.parametrize(("filters", "expected"), [
    ({"room_code": "LAB"}, 2), ({"person_code": "0023"}, 2),
    ({"event_type": "DENIED"}, 2), ({"decision": "GRANTED"}, 2),
    ({"date_from": "2024-01-02T12:00:00"}, 3),
    ({"date_to": "2024-01-02T12:00:00"}, 2),
    ({"room_code": "LAB", "person_code": "0023", "decision": "GRANTED"}, 1),
    ({"room_code": "missing"}, 0),
])
def test_filters(db, events, filters, expected):
    result = list_events(db, **filters)
    assert result["total"] == expected
    assert len(result["items"]) == expected


def test_pagination_order_and_nullable_joins(db, events):
    first = list_events(db, page=1, size=2)
    second = list_events(db, page=2, size=2)
    assert first["total"] == second["total"] == 4
    assert [item["eventType"] for item in first["items"] + second["items"]] == ["DENIED", "EXIT", "DENIED", "ENTER"]
    assert first["items"][0]["personCode"] is None and first["items"][0]["roomCode"] is None
    assert list_events(db, page=3, size=2)["items"] == []
    clamped = list_events(db, page=0, size=999)
    assert (clamped["page"], clamped["size"]) == (1, 200)
    assert list_events(db, size=0)["size"] == 1
