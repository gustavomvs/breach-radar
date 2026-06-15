from datetime import UTC, date, datetime

import pytest

from app.models import Breach

TOTAL = 25


@pytest.fixture
def many_breaches(db_session):
    breaches = [
        Breach(
            name=f"Breach{index:02d}",
            domain=f"site{index:02d}.com",
            breach_date=date(2000, 1, 1).replace(year=2000 + index),
            added_date=datetime(2020, 1, 1, tzinfo=UTC),
            pwn_count=index,
            data_classes=["Email addresses"],
        )
        for index in range(TOTAL)
    ]
    db_session.add_all(breaches)
    db_session.commit()
    return breaches


def test_first_page(client, many_breaches):
    response = client.get("/breaches", params={"page": 1, "page_size": 10})
    body = response.json()
    assert len(body["items"]) == 10
    assert body["page"] == 1
    assert body["total"] == TOTAL
    assert body["total_pages"] == 3


def test_last_page_has_remaining_items(client, many_breaches):
    response = client.get("/breaches", params={"page": 3, "page_size": 10})
    body = response.json()
    assert len(body["items"]) == 5


def test_page_beyond_range_is_empty(client, many_breaches):
    response = client.get("/breaches", params={"page": 999, "page_size": 10})
    body = response.json()
    assert body["items"] == []
    assert body["total"] == TOTAL


def test_pagination_covers_every_item_without_gaps(client, many_breaches):
    seen = []
    for page in range(1, 4):
        response = client.get("/breaches", params={"page": page, "page_size": 10})
        seen.extend(item["name"] for item in response.json()["items"])
    assert sorted(seen) == sorted(b.name for b in many_breaches)
    assert len(seen) == TOTAL


def test_page_size_upper_bound_is_enforced(client, many_breaches):
    response = client.get("/breaches", params={"page_size": 1000})
    assert response.status_code == 400


def test_invalid_page_returns_400(client, many_breaches):
    response = client.get("/breaches", params={"page": 0})
    assert response.status_code == 400
