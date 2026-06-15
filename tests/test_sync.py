import httpx
import respx
from sqlalchemy import func, select

from app.config import settings
from app.models import Breach, FeedState
from app.sync_service import run_sync


@respx.mock
def test_sync_populates_database(client, db_session, sample_feed):
    respx.get(settings.hibp_feed_url).mock(return_value=httpx.Response(200, json=sample_feed))

    response = client.post("/sync")

    assert response.status_code == 200
    body = response.json()
    assert body["synced"] == len(sample_feed)
    assert body["created"] == len(sample_feed)
    assert body["updated"] == 0
    assert db_session.scalar(select(func.count()).select_from(Breach)) == len(sample_feed)


@respx.mock
def test_sync_is_idempotent(client, db_session, sample_feed):
    route = respx.get(settings.hibp_feed_url).mock(
        return_value=httpx.Response(200, json=sample_feed)
    )

    first = client.post("/sync").json()
    second = client.post("/sync").json()

    assert route.call_count == 2
    assert first["created"] == len(sample_feed)
    assert second["created"] == 0
    assert second["updated"] == len(sample_feed)
    assert db_session.scalar(select(func.count()).select_from(Breach)) == len(sample_feed)


@respx.mock
def test_sync_handles_missing_fields(client, db_session, sample_feed):
    respx.get(settings.hibp_feed_url).mock(return_value=httpx.Response(200, json=sample_feed))

    client.post("/sync")

    incomplete = db_session.get(Breach, "OnlyEmails")
    assert incomplete is not None
    assert incomplete.domain is None
    assert incomplete.data_classes == []


@respx.mock
def test_sync_returns_503_on_feed_timeout(client):
    respx.get(settings.hibp_feed_url).mock(side_effect=httpx.TimeoutException("timeout"))

    response = client.post("/sync")

    assert response.status_code == 503


@respx.mock
def test_sync_returns_503_on_feed_server_error(client):
    respx.get(settings.hibp_feed_url).mock(return_value=httpx.Response(500))

    response = client.post("/sync")

    assert response.status_code == 503


@respx.mock
def test_sync_returns_503_on_malformed_json(client):
    respx.get(settings.hibp_feed_url).mock(
        return_value=httpx.Response(200, content=b"{not-json")
    )

    response = client.post("/sync")

    assert response.status_code == 503


@respx.mock
def test_get_breaches_still_works_when_feed_is_down(client, sample_feed):
    route = respx.get(settings.hibp_feed_url)
    route.mock(return_value=httpx.Response(200, json=sample_feed))
    client.post("/sync")

    route.mock(side_effect=httpx.ConnectError("feed down"))
    response = client.get("/breaches")

    assert response.status_code == 200
    assert response.json()["total"] == len(sample_feed)


@respx.mock
def test_sync_stores_etag_and_sends_if_none_match(client, db_session, sample_feed):
    route = respx.get(settings.hibp_feed_url).mock(
        return_value=httpx.Response(200, json=sample_feed, headers={"ETag": '"abc123"'})
    )

    first = client.post("/sync").json()
    assert first["status"] == "synced"

    stored = db_session.get(FeedState, 1)
    assert stored is not None
    assert stored.etag == '"abc123"'
    assert stored.last_synced_at is not None

    client.post("/sync")
    assert route.calls.last.request.headers.get("If-None-Match") == '"abc123"'


@respx.mock
def test_sync_skips_when_feed_not_modified(client, db_session, sample_feed):
    route = respx.get(settings.hibp_feed_url)
    route.mock(return_value=httpx.Response(200, json=sample_feed, headers={"ETag": '"v1"'}))
    client.post("/sync")

    route.mock(return_value=httpx.Response(304))
    body = client.post("/sync").json()

    assert body["status"] == "not_modified"
    assert body["synced"] == 0
    assert body["created"] == 0
    assert body["updated"] == 0
    assert db_session.scalar(select(func.count()).select_from(Breach)) == len(sample_feed)


@respx.mock
def test_run_sync_orchestrator_directly(db_session, sample_feed):
    respx.get(settings.hibp_feed_url).mock(
        return_value=httpx.Response(200, json=sample_feed, headers={"ETag": '"job"'})
    )

    result = run_sync(db_session)

    assert result["status"] == "synced"
    assert result["synced"] == len(sample_feed)
    assert db_session.get(FeedState, 1).etag == '"job"'
