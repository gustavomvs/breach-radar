from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Breach(Base):
    __tablename__ = "breaches"

    name: Mapped[str] = mapped_column(String(255), primary_key=True)
    title: Mapped[str | None] = mapped_column(String(255))
    domain: Mapped[str | None] = mapped_column(String(255), index=True)
    breach_date: Mapped[date | None] = mapped_column(Date, index=True)
    added_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    modified_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pwn_count: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    description: Mapped[str | None] = mapped_column(Text)
    data_classes: Mapped[list[str]] = mapped_column(JSONB, default=list)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    is_spam_list: Mapped[bool] = mapped_column(Boolean, default=False)


class FeedState(Base):
    """Estado do consumo do feed da HIBP (uma unica linha, id=1).

    Guarda o ETag da ultima resposta para permitir requisicoes condicionais
    (If-None-Match) e registrar quando o catalogo foi sincronizado pela ultima vez.
    """

    __tablename__ = "feed_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    etag: Mapped[str | None] = mapped_column(String(255))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
