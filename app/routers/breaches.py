from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..repository import BreachFilters, get_breach, list_breaches
from ..schemas import BreachOut, PaginatedBreaches
from ..validation import validate_breach_name

router = APIRouter(tags=["breaches"])


@router.get("/breaches", response_model=PaginatedBreaches)
def get_breaches(
    db: Session = Depends(get_db),
    domain: str | None = Query(None, description="Match parcial e case-insensitive no dominio."),
    name: str | None = Query(None, description="Nome exato do breach (slug)."),
    data_class: str | None = Query(None, description="Classe de dados exposta (case-insensitive)."),
    breach_date_from: date | None = Query(None),
    breach_date_to: date | None = Query(None),
    added_date_from: date | None = Query(None),
    added_date_to: date | None = Query(None),
    min_pwn_count: int | None = Query(None, ge=0),
    max_pwn_count: int | None = Query(None, ge=0),
    is_verified: bool | None = Query(None),
    is_sensitive: bool | None = Query(None),
    is_spam_list: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedBreaches:
    if name is not None:
        validate_breach_name(name)

    filters = BreachFilters(
        domain=domain,
        name=name,
        data_class=data_class,
        breach_date_from=breach_date_from,
        breach_date_to=breach_date_to,
        added_date_from=added_date_from,
        added_date_to=added_date_to,
        min_pwn_count=min_pwn_count,
        max_pwn_count=max_pwn_count,
        is_verified=is_verified,
        is_sensitive=is_sensitive,
        is_spam_list=is_spam_list,
    )

    items, total = list_breaches(db, filters, page=page, page_size=page_size)
    total_pages = (total + page_size - 1) // page_size if total else 0

    return PaginatedBreaches(
        items=[BreachOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


@router.get("/breaches/{name}", response_model=BreachOut)
def get_breach_detail(name: str, db: Session = Depends(get_db)) -> BreachOut:
    validate_breach_name(name)
    breach = get_breach(db, name)
    if breach is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Breach '{name}' nao encontrado.",
        )
    return BreachOut.model_validate(breach)
