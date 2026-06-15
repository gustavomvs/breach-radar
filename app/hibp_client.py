from dataclasses import dataclass

import httpx

from .config import settings


class FeedUnavailableError(RuntimeError):
    """Disparada quando o feed da HIBP nao pode ser lido (rede, status ou JSON invalido)."""


@dataclass
class FeedResult:
    """Resultado de uma leitura do feed.

    - not_modified=True quando a HIBP respondeu 304 (nada mudou desde o ultimo ETag);
      nesse caso `breaches` vem como None.
    - caso contrario, `breaches` traz a lista atual e `etag` o validador da resposta.
    """

    not_modified: bool
    breaches: list[dict] | None
    etag: str | None


def fetch_breaches(etag: str | None = None) -> FeedResult:
    headers = {"User-Agent": settings.hibp_user_agent}
    if etag:
        headers["If-None-Match"] = etag

    try:
        response = httpx.get(
            settings.hibp_feed_url,
            headers=headers,
            timeout=settings.request_timeout,
        )
        if response.status_code == httpx.codes.NOT_MODIFIED:
            return FeedResult(not_modified=True, breaches=None, etag=etag)

        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPError as exc:
        raise FeedUnavailableError(str(exc)) from exc
    except ValueError as exc:
        raise FeedUnavailableError(f"resposta do feed nao e um JSON valido: {exc}") from exc

    if not isinstance(payload, list):
        raise FeedUnavailableError("formato inesperado do feed: esperava uma lista de breaches")

    return FeedResult(not_modified=False, breaches=payload, etag=response.headers.get("ETag"))
