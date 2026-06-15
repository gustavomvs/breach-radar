def test_invalid_name_returns_400(client):
    response = client.get("/breaches", params={"name": "has space"})
    assert response.status_code == 400


def test_invalid_name_with_special_chars_returns_400(client):
    response = client.get("/breaches", params={"name": "drop;table"})
    assert response.status_code == 400


def test_invalid_date_format_returns_400(client):
    response = client.get("/breaches", params={"breach_date_from": "31-12-2019"})
    assert response.status_code == 400


def test_negative_pwn_count_returns_400(client):
    response = client.get("/breaches", params={"min_pwn_count": -5})
    assert response.status_code == 400


def test_non_integer_pwn_count_returns_400(client):
    response = client.get("/breaches", params={"min_pwn_count": "abc"})
    assert response.status_code == 400


def test_detail_invalid_name_returns_400(client):
    response = client.get("/breaches/invalid name")
    assert response.status_code == 400


def test_valid_name_with_dot_and_dash_is_accepted(client):
    response = client.get("/breaches", params={"name": "000webhost.com"})
    assert response.status_code == 200
