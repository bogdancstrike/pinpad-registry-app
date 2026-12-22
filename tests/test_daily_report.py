from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from flask import Flask

from src.api import reports as api
from src.common.errors import ValidationError
from src.domain.models import AccessEvent, Person, Room, RoomPresence
from src.domain.reporting.service import daily_report

START = datetime(2026, 6, 2)
END = START + timedelta(days=1)
NOW = END + timedelta(hours=12)


def test_daily_boundaries_dimensions_and_occupants(db, setup_access):
    room, person, _ = setup_access
    person.department = 'Engineering'
    other = Room(code='AAA', name='Other', pin_hash='x')
    tied = Person(person_code='0001', full_name=person.full_name, department='Engineering')
    blank = Person(person_code='0002', full_name='A Name', department=' \t\n ')
    db.add_all([other, tied, blank]); db.flush()
    def event(at, decision='GRANTED', kind='ENTER', room_id=room.id, person_id=person.id, reason=None):
        db.add(AccessEvent(created_at=at, decision=decision, event_type=kind,
                           room_id=room_id, person_id=person_id, reason=reason))
    event(START); event(END - timedelta(microseconds=1), kind='EXIT')
    event(END, kind='EXIT'); event(START - timedelta(microseconds=1))
    event(START, 'DENIED', 'DENIED', reason='Z')
    event(START, 'DENIED', 'DENIED', reason='Z')
    event(START, 'DENIED', 'DENIED', room_id=None, person_id=None)
    event(START, 'ERROR', 'SYSTEM_ERROR')
    db.add_all([
        RoomPresence(room_id=room.id, person_id=person.id, entered_at=START, exited_at=END, active=False),
        RoomPresence(room_id=other.id, person_id=person.id, entered_at=START-timedelta(days=1), exited_at=END+timedelta(days=1), active=False),
        RoomPresence(room_id=room.id, person_id=tied.id, entered_at=START-timedelta(days=1), active=True),
        RoomPresence(room_id=other.id, person_id=blank.id, entered_at=START-timedelta(days=1), active=True),
        RoomPresence(room_id=room.id, person_id=blank.id, entered_at=END, active=True),
    ]); db.flush()
    result = daily_report(db, '2026-06-02', now=NOW)
    a, lab, missing = result['byRoom']
    assert [a['roomCode'], lab['roomCode'], missing['roomCode']] == ['AAA', 'LAB', None]
    assert a['entries'] == a['exits'] == 0
    assert a['peopleStillInside'] == [{'personCode': '0002', 'personName': 'A Name'}, {'personCode': '0023', 'personName': 'Test Person'}]
    assert lab['peopleStillInside'] == [{'personCode': '0001', 'personName': 'Test Person'}, {'personCode': '0023', 'personName': 'Test Person'}]
    assert (lab['entries'], lab['exits'], lab['firstEntryAt'], lab['lastEntryAt']) == (1, 1, '2026-06-02T00:00:00Z', '2026-06-02T00:00:00Z')
    assert lab['denialsByReason'] == [{'reason': 'Z', 'count': 2}]
    assert missing['peopleStillInside'] == []
    assert missing['denialsByReason'] == [{'reason': 'UNSPECIFIED', 'count': 1}]
    engineering, unknown = result['byDepartment']
    assert engineering['department'] == 'Engineering' and unknown['department'] is None
    assert engineering['peopleStillInside'] == lab['peopleStillInside']
    assert unknown['peopleStillInside'] == [a['peopleStillInside'][0]]


def test_empty_and_postgres_timestamp_types(db, setup_access, monkeypatch):
    assert daily_report(db, '2026-06-02', now=NOW)['byRoom'] == []
    room, _, _ = setup_access
    db.add(AccessEvent(created_at=START, decision='GRANTED', event_type='ENTER', room_id=room.id)); db.flush()
    execute = db.execute
    calls = 0
    def with_postgres_datetime(*args, **kwargs):
        nonlocal calls
        calls += 1
        result = execute(*args, **kwargs)
        if calls in (1, 4):
            rows = result.all()
            return [(*row[:-2], START.replace(tzinfo=timezone.utc), START.replace(tzinfo=timezone.utc)) for row in rows]
        return result
    monkeypatch.setattr(db, 'execute', with_postgres_datetime)
    result = daily_report(db, '2026-06-02', now=NOW)
    assert result['byRoom'][0]['firstEntryAt'] == '2026-06-02T00:00:00Z'
    assert result['byDepartment'][0]['lastEntryAt'] == '2026-06-02T00:00:00Z'


@pytest.mark.parametrize('value', [None, '', '2026-6-02', '2026-02-30', '2026-06-03', '2026-06-04', 'bad'])
def test_invalid_date(db, value):
    with pytest.raises(ValidationError) as error:
        daily_report(db, value, now=NOW)
    assert error.value.to_dict()['details'] == {'field': 'date'}


def test_handler(db, monkeypatch):
    @contextmanager
    def get_db():
        yield db
    monkeypatch.setattr(api, 'get_db', get_db)
    app = Flask(__name__)
    with app.test_request_context('/'):
        result, status = api.daily(None, None, None)
        assert status == 422 and result['error'] == 'validation_error' and result['details'] == {'field': 'date'}
    with app.test_request_context('/?date=2000-01-01'):
        result, status = api.daily(None, None, None)
        assert status == 200 and result == {'date': '2000-01-01', 'timeZone': 'UTC', 'byRoom': [], 'byDepartment': []}
