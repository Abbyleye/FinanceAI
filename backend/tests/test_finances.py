import pytest

from tests.test_api import auth_headers, login_user, register_user

EMPTY = {"monthly_budget": None, "available_balance": None}


def signed_in(client, email="user@example.com"):
    register_user(client, email=email)
    return auth_headers(login_user(client, email=email).json()["access_token"])


def test_finances_require_login(client):
    assert client.get("/me/finances").status_code == 401
    assert client.patch("/me/finances", json={"monthly_budget": 5}).status_code == 401


def test_new_user_has_no_saved_figures(client):
    assert client.get("/me/finances", headers=signed_in(client)).json() == EMPTY


def test_saving_one_figure_keeps_the_other(client):
    headers = signed_in(client)

    client.patch("/me/finances", headers=headers, json={"monthly_budget": 80000.5})
    saved = client.patch("/me/finances", headers=headers, json={"available_balance": 0})

    expected = {"monthly_budget": 80000.5, "available_balance": 0}
    assert saved.json() == expected
    assert client.get("/me/finances", headers=headers).json() == expected


def test_figures_belong_to_one_user(client):
    owner = signed_in(client)
    other = signed_in(client, "other@example.com")
    client.patch("/me/finances", headers=owner, json={"monthly_budget": 80000})

    assert client.get("/me/finances", headers=other).json() == EMPTY


@pytest.mark.parametrize("value", [-1, 1e16, "abc", None])
def test_invalid_figures_are_refused(client, value):
    headers = signed_in(client)
    response = client.patch("/me/finances", headers=headers, json={"monthly_budget": value})

    assert response.status_code == 422
    assert client.get("/me/finances", headers=headers).json() == EMPTY
