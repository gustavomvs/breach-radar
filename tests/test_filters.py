from datetime import UTC, date, datetime

import pytest

from app.models import Breach


def _make_breach(**overrides) -> Breach:
    defaults = dict(
        name="Sample",
        domain="sample.com",
        breach_date=date(2015, 1, 1),
        added_date=datetime(2015, 2, 1, tzinfo=UTC),
        pwn_count=1000,
        data_classes=["Email addresses"],
        is_verified=True,
        is_sensitive=False,
        is_spam_list=False,
    )
    defaults.update(overrides)
    return Breach(**defaults)


@pytest.fixture
def seeded(db_session):
    breaches = [
        _make_breach(
            name="Adobe", domain="adobe.com", breach_date=date(2013, 10, 4),
            added_date=datetime(2013, 12, 4, tzinfo=UTC), pwn_count=152445165,
            data_classes=["Email addresses", "Password hints", "Passwords"],
        ),
        _make_breach(
            name="LinkedIn", domain="linkedin.com", breach_date=date(2012, 5, 5),
            added_date=datetime(2016, 5, 21, tzinfo=UTC), pwn_count=164611595,
            data_classes=["Email addresses", "Passwords"],
        ),
        _make_breach(
            name="Dropbox", domain="dropbox.com", breach_date=date(2012, 7, 1),
            added_date=datetime(2016, 8, 31, tzinfo=UTC), pwn_count=68648009,
            data_classes=["Email addresses", "Passwords"],
        ),
        _make_breach(
            name="SpammerList", domain=None, breach_date=date(2017, 3, 1),
            added_date=datetime(2017, 3, 2, tzinfo=UTC), pwn_count=500,
            data_classes=["Email addresses"], is_verified=False, is_spam_list=True,
        ),
    ]
    db_session.add_all(breaches)
    db_session.commit()
    return breaches


def _names(payload) -> set[str]:
    return {item["name"] for item in payload["items"]}


def test_filter_domain_is_partial_and_case_insensitive(client, seeded):
    response = client.get("/breaches", params={"domain": "DROP"})
    assert response.status_code == 200
    assert _names(response.json()) == {"Dropbox"}


def test_filter_name_exact_match(client, seeded):
    response = client.get("/breaches", params={"name": "Adobe"})
    assert _names(response.json()) == {"Adobe"}


def test_filter_data_class_case_insensitive(client, seeded):
    response = client.get("/breaches", params={"data_class": "passwords"})
    assert _names(response.json()) == {"Adobe", "LinkedIn", "Dropbox"}


def test_filter_breach_date_window_is_inclusive(client, seeded):
    response = client.get(
        "/breaches",
        params={"breach_date_from": "2012-01-01", "breach_date_to": "2012-07-01"},
    )
    assert _names(response.json()) == {"LinkedIn", "Dropbox"}


def test_filter_added_date_window(client, seeded):
    response = client.get(
        "/breaches",
        params={"added_date_from": "2016-01-01", "added_date_to": "2016-12-31"},
    )
    assert _names(response.json()) == {"LinkedIn", "Dropbox"}


def test_filter_pwn_count_range(client, seeded):
    response = client.get(
        "/breaches",
        params={"min_pwn_count": 1000, "max_pwn_count": 100000000},
    )
    assert _names(response.json()) == {"Dropbox"}


def test_filter_boolean_flags(client, seeded):
    verified = client.get("/breaches", params={"is_verified": "false"})
    assert _names(verified.json()) == {"SpammerList"}

    spam = client.get("/breaches", params={"is_spam_list": "true"})
    assert _names(spam.json()) == {"SpammerList"}


def test_filters_combine_with_and(client, seeded):
    response = client.get(
        "/breaches",
        params={"data_class": "passwords", "min_pwn_count": 100000000},
    )
    assert _names(response.json()) == {"Adobe", "LinkedIn"}


def test_filter_with_no_matches_returns_empty(client, seeded):
    response = client.get("/breaches", params={"domain": "nonexistent"})
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0


def test_get_breach_detail(client, seeded):
    response = client.get("/breaches/Adobe")
    assert response.status_code == 200
    assert response.json()["name"] == "Adobe"


def test_get_breach_detail_not_found(client, seeded):
    response = client.get("/breaches/DoesNotExist")
    assert response.status_code == 404
