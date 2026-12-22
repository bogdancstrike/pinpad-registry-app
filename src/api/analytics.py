"""Analytics endpoint."""
from src.api._helpers import query
from src.common.db import get_db
from src.common.errors import PinpadError
from src.domain.reporting import service


def analytics(app, operation, request, **kwargs):
    try:
        with get_db() as db:
            return service.analytics(db, query().get("period", "7d")), 200
    except PinpadError as exc:
        return exc.to_dict(), exc.status_code
