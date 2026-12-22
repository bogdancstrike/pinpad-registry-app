from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from io import StringIO
import importlib

import pytest
from flask import Flask
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from alembic.migration import MigrationContext
from alembic.operations import Operations

from src.api import analytics as api
from src.domain.models import AccessEvent, Room, RoomPresence
from src.domain.reporting.service import analytics, elapsed_seconds

NOW = datetime(2026, 6, 3, 12)


@pytest.mark.parametrize('period,count,seconds', [('24h', 24, 3600), ('7d', 7, 86400), ('30d', 30, 86400)])
def test_empty_periods(db, period, count, seconds):
    result = analytics(db, period, now=NOW)
    assert result['start'] == (NOW - timedelta(seconds=count * seconds)).isoformat() + 'Z'
    assert result['end'] == NOW.isoformat() + 'Z'
    assert result['bucketSeconds'] == seconds
    assert len(result['entriesOverTime']) == count
    assert all(bucket['entries'] == 0 for bucket in result['entriesOverTime'])
    assert result['rooms'] == result['denialsByReason'] == []


def test_aggregates_and_boundaries(db, setup_access):
    room, person, _ = setup_access
    other = Room(code='AAA', name='Other', pin_hash='x')
    db.add(other)
    db.flush()
    start = NOW - timedelta(days=1)
    def event(at, decision='GRANTED', event_type='ENTER', room_id=room.id, reason=None):
        db.add(AccessEvent(created_at=at, decision=decision, event_type=event_type, room_id=room_id, reason=reason))
    event(start)
    event(start + timedelta(hours=1))
    event(start + timedelta(hours=1) - timedelta(microseconds=1))
    event(start - timedelta(microseconds=1))
    event(NOW)
    event(start, room_id=other.id)
    event(start, room_id=other.id)
    event(start, room_id=None)
    event(start, 'GRANTED', 'EXIT')
    event(start, 'DENIED', 'DENIED', reason='Z')
    event(start, 'DENIED', 'DENIED')
    event(start, 'DENIED', 'DENIED', reason='Z')
    event(start, 'ERROR', 'SYSTEM_ERROR', reason='Z')
    db.add_all([
        RoomPresence(room_id=room.id, person_id=person.id, entered_at=start-timedelta(hours=1), exited_at=start+timedelta(hours=1), active=False),
        RoomPresence(room_id=room.id, person_id=person.id, entered_at=start, exited_at=start+timedelta(hours=1), active=False),
        RoomPresence(room_id=room.id, person_id=person.id, entered_at=start, active=True),
        RoomPresence(room_id=other.id, person_id=person.id, entered_at=start+timedelta(hours=2), exited_at=start+timedelta(hours=1), active=False),
    ])
    db.flush()
    result = analytics(db, '24h', now=NOW)
    assert [b['entries'] for b in result['entriesOverTime'][:2]] == [5, 1]
    assert result['denialsByReason'] == [{'reason': 'Z', 'count': 2}, {'reason': 'UNSPECIFIED', 'count': 1}]
    assert result['rooms'] == [
        {'roomCode': 'LAB', 'roomName': 'Lab', 'entries': 3, 'averageStaySeconds': 5400, 'completedStays': 2},
        {'roomCode': 'AAA', 'roomName': 'Other', 'entries': 2, 'averageStaySeconds': None, 'completedStays': 0},
        {'roomCode': None, 'roomName': None, 'entries': 1, 'averageStaySeconds': None, 'completedStays': 0},
    ]



def test_decimal_stay_average(db, setup_access, monkeypatch):
    room, person, _ = setup_access
    db.add(RoomPresence(room_id=room.id, person_id=person.id,
                        entered_at=NOW - timedelta(seconds=2),
                        exited_at=NOW - timedelta(seconds=1), active=False))
    db.flush()
    execute = db.execute
    calls = 0

    def execute_with_decimal(*args, **kwargs):
        nonlocal calls
        calls += 1
        result = execute(*args, **kwargs)
        if calls == 4:
            rows = result.all()
            return SimpleNamespace(all=lambda: [(*row[:4], Decimal('1.5')) for row in rows])
        return result

    monkeypatch.setattr(db, 'execute', execute_with_decimal)
    result = analytics(db, '24h', now=NOW)
    assert result['rooms'][0]['averageStaySeconds'] == 2
    assert result['rooms'][0]['completedStays'] == 1

def test_handler_and_validation(db, monkeypatch):
    @contextmanager
    def get_db():
        yield db
    monkeypatch.setattr(api, 'get_db', get_db)
    app = Flask(__name__)
    with app.test_request_context('/?period=bad'):
        result, status = api.analytics(None, None, None)
        assert status == 422 and result['error'] == 'validation_error'
        assert result['details'] == {'field': 'period'}
    with app.test_request_context('/'):
        result, status = api.analytics(None, None, None)
        assert status == 200 and result['period'] == '7d'


def test_postgres_expressions_and_migration():
    sql = str(select(elapsed_seconds(RoomPresence.exited_at, RoomPresence.entered_at)).compile(dialect=postgresql.dialect()))
    assert 'EXTRACT(EPOCH FROM' in sql
    migration = importlib.import_module('migrations.versions.0003_reporting_indexes')
    output = StringIO()
    context = MigrationContext.configure(dialect_name='postgresql', opts={'as_sql': True, 'output_buffer': output})
    with Operations.context(context):
        migration.upgrade()
        migration.downgrade()
    assert 'CREATE INDEX IF NOT EXISTS ix_room_presence_exited_at' in output.getvalue()
    assert 'DROP INDEX IF EXISTS ix_room_presence_exited_at' in output.getvalue()
