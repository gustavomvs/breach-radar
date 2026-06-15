from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class BreachOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    title: str | None = None
    domain: str | None = None
    breach_date: date | None = None
    added_date: datetime | None = None
    pwn_count: int
    data_classes: list[str]
    is_verified: bool
    is_sensitive: bool
    is_spam_list: bool


class PaginatedBreaches(BaseModel):
    items: list[BreachOut]
    page: int
    page_size: int
    total: int
    total_pages: int


class SyncResult(BaseModel):
    synced: int
    created: int
    updated: int
    status: str = "synced"
