"""Isolated database fixtures; no application services are started."""
import os

# Configuration is read at import time. Use a file-style SQLite URL so the
# application's engine accepts its normal pool options, but never connect it.
os.environ["DATABASE_URL"] = "sqlite:///unused-test-engine.db"
os.environ["PIN_LENGTH"] = "4"
os.environ["PERSON_CODE_LENGTH"] = "4"
os.environ["ENABLE_TRACING"] = "false"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session

from src.common.db import Base
from src.common.security import hash_pin
from src.domain.models import AccessPermission, MockDoorDevice, Person, Room


@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def setup_access(db):
    room = Room(code="LAB", name="Lab", pin_hash=hash_pin("1234"), active=True)
    person = Person(person_code="0023", full_name="Test Person", active=True)
    db.add_all([room, person])
    db.flush()
    permission = AccessPermission(room_id=room.id, person_id=person.id, active=True)
    db.add_all([permission, MockDoorDevice(room_id=room.id)])
    db.flush()
    return room, person, permission
