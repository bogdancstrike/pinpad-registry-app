"""Daily reporting endpoint."""
from src.api._helpers import query
from src.common.db import get_db
from src.common.errors import PinpadError
from src.domain.reporting import service


def daily(app, operation, request, **kwargs):
    try:
        with get_db() as db:
            return service.daily_report(db, query().get('date')), 200
    except PinpadError as exc:
        return exc.to_dict(), exc.status_code
