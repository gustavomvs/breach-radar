from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .hibp_client import fetch_breaches
from .models import Breach, FeedState


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def _to_row(item: dict) -> dict:
    return {
        "name": item["Name"],
        "title": item.get("Title"),
        "domain": item.get("Domain") or None,
        "breach_date": _parse_date(item.get("BreachDate")),
        "added_date": _parse_datetime(item.get("AddedDate")),
        "modified_date": _parse_datetime(item.get("ModifiedDate")),
        "pwn_count": item.get("PwnCount") or 0,
        "description": item.get("Description"),
        "data_classes": item.get("DataClasses") or [],
        "is_verified": bool(item.get("IsVerified", False)),
        "is_sensitive": bool(item.get("IsSensitive", False)),
        "is_spam_list": bool(item.get("IsSpamList", False)),
    }


def sync_breaches(db: Session, feed: list[dict]) -> dict:
    rows = [_to_row(item) for item in feed if item.get("Name")]
    incoming_names = {row["name"] for row in rows}

    existing_names: set[str] = set()
    if incoming_names:
        existing_names = set(
            db.scalars(select(Breach.name).where(Breach.name.in_(incoming_names))).all()
        )

    for row in rows:
        statement = insert(Breach).values(**row)
        statement = statement.on_conflict_do_update(
            index_elements=["name"],
            set_={key: statement.excluded[key] for key in row if key != "name"},
        )
        db.execute(statement)
    db.commit()

    created = len(incoming_names - existing_names)
    updated = len(incoming_names & existing_names)
    return {"synced": len(rows), "created": created, "updated": updated}


def _get_feed_state(db: Session) -> FeedState:
    state = db.get(FeedState, 1)
    if state is None:
        state = FeedState(id=1)
        db.add(state)
    return state


def run_sync(db: Session) -> dict:
    """Orquestra uma sincronizacao condicional usando ETag/If-None-Match.

    Reaproveita o ETag salvo para evitar reprocessar o catalogo quando a HIBP
    responde 304. E o ponto unico de entrada usado tanto pela rota quanto pelo
    agendamento automatico.
    """
    state = _get_feed_state(db)
    result = fetch_breaches(state.etag)

    if result.not_modified:
        db.commit()
        return {"synced": 0, "created": 0, "updated": 0, "status": "not_modified"}

    summary = sync_breaches(db, result.breaches or [])

    state.etag = result.etag
    state.last_synced_at = datetime.now(UTC)
    db.add(state)
    db.commit()

    return {**summary, "status": "synced"}
