"""UTC rolling analytics over independently aggregated events and stays."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import Float, case, func, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement

from src.common.errors import ValidationError
from src.domain.models import AccessEvent, Room, RoomPresence


class elapsed_seconds(FunctionElement):
    type = Float()
    inherit_cache = True


@compiles(elapsed_seconds, "postgresql")
def _elapsed_postgresql(element, compiler, **kw):
    end, start = list(element.clauses)
    return f"EXTRACT(EPOCH FROM ({compiler.process(end, **kw)} - {compiler.process(start, **kw)}))"


@compiles(elapsed_seconds, "sqlite")
def _elapsed_sqlite(element, compiler, **kw):
    end, start = list(element.clauses)
    return f"round((julianday({compiler.process(end, **kw)}) - julianday({compiler.process(start, **kw)})) * 86400.0, 3)"


def utc_naive(value):
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def iso_utc(value):
    return utc_naive(value).isoformat() + "Z"


def analytics(db, period="7d", *, now=None):
    periods = {"24h": (24, 3600), "7d": (7, 86400), "30d": (30, 86400)}
    if period not in periods:
        raise ValidationError("Unsupported period.", details={"field": "period"})
    count, bucket_seconds = periods[period]
    end = utc_naive(now if now is not None else datetime.now(timezone.utc))
    start = end - timedelta(seconds=count * bucket_seconds)
    events = select(AccessEvent.room_id, AccessEvent.created_at, AccessEvent.decision,
                    AccessEvent.event_type, AccessEvent.reason).where(
        AccessEvent.created_at >= start, AccessEvent.created_at < end).subquery()
    entries = (events.c.decision == "GRANTED") & (events.c.event_type == "ENTER")
    bucket = case(*[(events.c.created_at < start + timedelta(seconds=i * bucket_seconds), i - 1)
                    for i in range(1, count)], else_=count - 1)
    buckets = [0] * count
    for index, total in db.execute(select(bucket, func.count()).where(entries).group_by(bucket)):
        if 0 <= index < count:
            buckets[index] = total
    reasons = func.coalesce(events.c.reason, "UNSPECIFIED")
    denials = db.execute(select(reasons, func.count()).where(events.c.decision == "DENIED")
                         .group_by(reasons).order_by(func.count().desc(), reasons)).all()
    event_rows = db.execute(select(Room.id, Room.code, Room.name, func.count())
                            .select_from(events).outerjoin(Room, Room.id == events.c.room_id)
                            .where(entries).group_by(Room.id, Room.code, Room.name)).all()
    duration = elapsed_seconds(RoomPresence.exited_at, RoomPresence.entered_at)
    stay_rows = db.execute(select(Room.id, Room.code, Room.name, func.count(), func.avg(duration))
                           .select_from(RoomPresence).outerjoin(Room, Room.id == RoomPresence.room_id)
                           .where(RoomPresence.exited_at >= start, RoomPresence.exited_at < end,
                                  RoomPresence.exited_at >= RoomPresence.entered_at)
                           .group_by(Room.id, Room.code, Room.name)).all()
    rooms = {}
    for room_id, code, name, total in event_rows:
        rooms[room_id] = {"roomCode": code, "roomName": name, "entries": total,
                          "averageStaySeconds": None, "completedStays": 0}
    for room_id, code, name, total, average in stay_rows:
        row = rooms.setdefault(room_id, {"roomCode": code, "roomName": name, "entries": 0,
                                         "averageStaySeconds": None, "completedStays": 0})
        row.update(averageStaySeconds=int(float(average) + 0.5), completedStays=total)
    ordered = sorted(rooms.values(), key=lambda row: (row["roomCode"] is None,
                                                       -row["entries"], row["roomCode"] or ""))
    return {"period": period, "start": iso_utc(start), "end": iso_utc(end),
            "bucketSeconds": bucket_seconds,
            "entriesOverTime": [{"start": iso_utc(start + timedelta(seconds=i * bucket_seconds)),
                                  "entries": total} for i, total in enumerate(buckets)],
            "denialsByReason": [{"reason": reason, "count": total} for reason, total in denials],
            "rooms": ordered}
