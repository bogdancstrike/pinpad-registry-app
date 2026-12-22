"""Acceptance tests for GET /pinpad/api/registry/events (issue #7).

Written from the spec scenarios in openspec/changes/fix-registry-filter-validation.
They call the real Flask app (built from main.py) through its test client, with
the session factory pointed at a temporary SQLite database.
"""
import importlib
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import src.common.db as db_module
from src.common.db import Base
from src.domain.models import AccessEvent, Person, Room

ROUTE = "/pinpad/api/registry/events"


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'acceptance.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db_module, "_SessionFactory", sessionmaker(bind=engine, future=True))
    main = importlib.import_module("main")
    yield main.app.test_client(), engine
    engine.dispose()


def _seed(engine, stamps):
    """Create one room, one person and one event per timestamp; return the timestamps."""
    with Session(engine) as session:
        room = Room(code="LAB", name="Lab", pin_hash="hash")
        person = Person(person_code="0023", full_name="Test Person")
        session.add_all([room, person])
        session.flush()
        session.add_all([
            AccessEvent(room_id=room.id, person_id=person.id, event_type="ENTER",
                        decision="GRANTED", created_at=stamp)
            for stamp in stamps
        ])
        session.commit()
    return stamps


def _created(body):
    return sorted(datetime.fromisoformat(item["createdAt"]) for item in body["items"])


def _assert_bad_parameter(resp, parameter):
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["error"] == "invalid_parameter"
    assert body["details"]["parameter"] == parameter
    assert body.get("message")


# ── Unreadable parameters answer 400 ─────────────────────────────────────────

@pytest.fixture
def seeded(client):
    _, engine = client
    _seed(engine, [datetime(2026, 12, 1, 10), datetime(2026, 12, 1, 12)])


def test_bad_page_answers_400(client, seeded):
    http, _ = client
    _assert_bad_parameter(http.get(f"{ROUTE}?page=abc"), "page")


def test_bad_size_answers_400(client, seeded):
    http, _ = client
    _assert_bad_parameter(http.get(f"{ROUTE}?size=1.5"), "size")


def test_bad_from_answers_400(client, seeded):
    http, _ = client
    _assert_bad_parameter(http.get(f"{ROUTE}?from=yesterday"), "from")


def test_bad_to_answers_400(client, seeded):
    http, _ = client
    _assert_bad_parameter(http.get(f"{ROUTE}?to=2026-13-40"), "to")


def test_first_unreadable_parameter_is_named(client, seeded):
    http, _ = client
    _assert_bad_parameter(http.get(f"{ROUTE}?page=abc&to=yesterday"), "page")


def test_empty_page_answers_400(client, seeded):
    http, _ = client
    _assert_bad_parameter(http.get(f"{ROUTE}?page="), "page")


# ── Date-only and timed upper / lower bounds ─────────────────────────────────

def test_date_only_to_includes_whole_day(client):
    http, engine = client
    _seed(engine, [
        datetime(2026, 12, 1, 0, 0, 0),
        datetime(2026, 12, 1, 23, 59, 59),
        datetime(2026, 12, 2, 0, 0, 0),
    ])
    resp = http.get(f"{ROUTE}?to=2026-12-01")
    assert resp.status_code == 200
    created = _created(resp.get_json())
    assert datetime(2026, 12, 1, 0, 0, 0) in created
    assert datetime(2026, 12, 1, 23, 59, 59) in created
    assert datetime(2026, 12, 2, 0, 0, 0) not in created


def test_timed_to_keeps_its_meaning(client):
    http, engine = client
    _seed(engine, [datetime(2026, 12, 1, 10, 0, 0), datetime(2026, 12, 1, 12, 0, 0)])
    resp = http.get(f"{ROUTE}?to=2026-12-01T10:00:00")
    assert resp.status_code == 200
    assert _created(resp.get_json()) == [datetime(2026, 12, 1, 10, 0, 0)]


def test_date_only_from_still_starts_at_midnight(client):
    http, engine = client
    _seed(engine, [datetime(2026, 11, 30, 23, 59, 59), datetime(2026, 12, 1, 0, 0, 0)])
    resp = http.get(f"{ROUTE}?from=2026-12-01")
    assert resp.status_code == 200
    assert _created(resp.get_json()) == [datetime(2026, 12, 1, 0, 0, 0)]


# ── Valid requests answer as before ──────────────────────────────────────────

def test_default_paging_is_unchanged(client):
    http, engine = client
    start = datetime(2026, 12, 1, 0, 0, 0)
    _seed(engine, [start + timedelta(minutes=i) for i in range(30)])
    resp = http.get(ROUTE)
    assert resp.status_code == 200
    body = resp.get_json()
    assert (body["page"], body["size"], body["total"]) == (1, 25, 30)
    assert len(body["items"]) == 25
    newest = [datetime.fromisoformat(i["createdAt"]) for i in body["items"]]
    assert newest == sorted(newest, reverse=True)
    assert newest[0] == start + timedelta(minutes=29)


def test_out_of_range_paging_is_clamped_not_rejected(client, seeded):
    http, _ = client
    resp = http.get(f"{ROUTE}?page=0&size=999")
    assert resp.status_code == 200
    body = resp.get_json()
    assert (body["page"], body["size"]) == (1, 200)


def test_empty_date_filters_are_ignored(client):
    http, engine = client
    _seed(engine, [datetime(2026, 12, 1, 10), datetime(2026, 12, 3, 10)])
    resp = http.get(f"{ROUTE}?from=&to=")
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 2
