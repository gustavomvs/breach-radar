from dataclasses import dataclass
from datetime import date

from sqlalchemy import Date, cast, func, nulls_last, select, text
from sqlalchemy.orm import Session

from .models import Breach


@dataclass
class BreachFilters:
    domain: str | None = None
    name: str | None = None
    data_class: str | None = None
    breach_date_from: date | None = None
    breach_date_to: date | None = None
    added_date_from: date | None = None
    added_date_to: date | None = None
    min_pwn_count: int | None = None
    max_pwn_count: int | None = None
    is_verified: bool | None = None
    is_sensitive: bool | None = None
    is_spam_list: bool | None = None


def _build_conditions(filters: BreachFilters) -> list:
    conditions: list = []

    if filters.domain:
        conditions.append(Breach.domain.ilike(f"%{filters.domain}%"))
    if filters.name:
        conditions.append(Breach.name == filters.name)
    if filters.breach_date_from:
        conditions.append(Breach.breach_date >= filters.breach_date_from)
    if filters.breach_date_to:
        conditions.append(Breach.breach_date <= filters.breach_date_to)
    if filters.added_date_from:
        conditions.append(cast(Breach.added_date, Date) >= filters.added_date_from)
    if filters.added_date_to:
        conditions.append(cast(Breach.added_date, Date) <= filters.added_date_to)
    if filters.min_pwn_count is not None:
        conditions.append(Breach.pwn_count >= filters.min_pwn_count)
    if filters.max_pwn_count is not None:
        conditions.append(Breach.pwn_count <= filters.max_pwn_count)
    if filters.is_verified is not None:
        conditions.append(Breach.is_verified.is_(filters.is_verified))
    if filters.is_sensitive is not None:
        conditions.append(Breach.is_sensitive.is_(filters.is_sensitive))
    if filters.is_spam_list is not None:
        conditions.append(Breach.is_spam_list.is_(filters.is_spam_list))
    if filters.data_class:
        conditions.append(
            text(
                "EXISTS (SELECT 1 FROM jsonb_array_elements_text(breaches.data_classes) AS dc(val)"
                " WHERE lower(dc.val) = :data_class)"
            ).bindparams(data_class=filters.data_class.strip().lower())
        )

    return conditions


def list_breaches(
    db: Session, filters: BreachFilters, page: int, page_size: int
) -> tuple[list[Breach], int]:
    conditions = _build_conditions(filters)

    total = db.scalar(select(func.count()).select_from(Breach).where(*conditions)) or 0

    items = list(
        db.scalars(
            select(Breach)
            .where(*conditions)
            .order_by(nulls_last(Breach.breach_date.desc()), Breach.name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return items, total


def get_breach(db: Session, name: str) -> Breach | None:
    return db.get(Breach, name)
