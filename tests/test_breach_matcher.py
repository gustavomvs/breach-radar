"""Testes do modulo legado. Cada teste de bug falha na versao original e passa apos a correcao."""
from legacy.breach_matcher import (
    data_class_matches,
    domain_matches,
    filter_breaches,
    is_valid_breach_name,
    paginate,
    within_breach_date,
)

# --- Bug 1: domain_matches deve ser case-insensitive na query ---

def test_domain_matches_is_case_insensitive_on_query():
    breach = {"Domain": "dropbox.com"}
    assert domain_matches(breach, "Dropbox") is True
    assert domain_matches(breach, "DROPBOX") is True


def test_domain_matches_partial():
    assert domain_matches({"Domain": "adobe.com"}, "adobe") is True


def test_domain_matches_missing_domain_never_matches():
    assert domain_matches({}, "adobe") is False
    assert domain_matches({"Domain": ""}, "adobe") is False


# --- Bug 2: within_breach_date deve ser inclusivo no limite superior ---

def test_within_breach_date_upper_bound_is_inclusive():
    breach = {"BreachDate": "2019-12-31"}
    assert within_breach_date(breach, "2019-01-01", "2019-12-31") is True


def test_within_breach_date_lower_bound_is_inclusive():
    breach = {"BreachDate": "2019-01-01"}
    assert within_breach_date(breach, "2019-01-01", "2019-12-31") is True


def test_within_breach_date_outside_window():
    breach = {"BreachDate": "2020-01-01"}
    assert within_breach_date(breach, "2019-01-01", "2019-12-31") is False


# --- Bug 3: paginate nao pode perder itens ---

def test_paginate_returns_full_page_size():
    items = list(range(100))
    assert paginate(items, page=1, page_size=20) == list(range(0, 20))
    assert paginate(items, page=2, page_size=20) == list(range(20, 40))


def test_paginate_covers_all_items_without_gaps():
    items = list(range(100))
    seen = []
    for page in range(1, 6):
        seen.extend(paginate(items, page=page, page_size=20))
    assert seen == items


# --- Funcoes que ja estavam corretas (regressao) ---

def test_is_valid_breach_name():
    assert is_valid_breach_name("Adobe") is True
    assert is_valid_breach_name("000webhost.com") is True
    assert is_valid_breach_name("has space") is False
    assert is_valid_breach_name("") is False


def test_data_class_matches_case_insensitive():
    breach = {"DataClasses": ["Email addresses", "Passwords"]}
    assert data_class_matches(breach, "passwords") is True
    assert data_class_matches(breach, "Credit cards") is False


def test_filter_breaches_combines_with_and():
    breaches = [
        {"Domain": "adobe.com", "BreachDate": "2013-10-04", "PwnCount": 100,
         "DataClasses": ["Passwords"]},
        {"Domain": "dropbox.com", "BreachDate": "2012-07-01", "PwnCount": 5,
         "DataClasses": ["Email addresses"]},
    ]
    result = filter_breaches(breaches, domain="adobe", data_class="passwords", min_pwn_count=50)
    assert len(result) == 1
    assert result[0]["Domain"] == "adobe.com"
