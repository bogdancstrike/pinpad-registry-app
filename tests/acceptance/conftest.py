"""Acceptance fixtures for the room keypad lock.

Each test gets a file-backed SQLite database, so that two engines on the same
file can stand in for two gunicorn workers and a restart (state lives in the
database, not in memory). The lock reads access_events; no other store.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.common.db import Base
from src.common.security import hash_pin
from src.domain.models import AccessPermission, MockDoorDevice, Person, Room


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "access.db"


@pytest.fixture
def engine(db_path):
    eng = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def seeded(engine):
    """Room LAB and ROOM-2 (both PIN 1234), person 0023 authorised for both."""
    with Session(engine) as s:
        person = Person(person_code="0023", full_name="Test Person", active=True)
        lab = Room(code="LAB", name="Lab", pin_hash=hash_pin("1234"), active=True)
        other = Room(code="ROOM-2", name="Room 2", pin_hash=hash_pin("1234"), active=True)
        s.add_all([person, lab, other])
        s.flush()
        for room in (lab, other):
            s.add(AccessPermission(room_id=room.id, person_id=person.id, active=True))
            s.add(MockDoorDevice(room_id=room.id))
        s.commit()
    return engine
