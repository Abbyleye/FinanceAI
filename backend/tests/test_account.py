import pytest

from tests.test_api import auth_headers, login_user, register_user

EMAIL = "user@example.com"
OLD, NEW = "SecurePass123", "BrandNewPass456"


@pytest.fixture
def headers(client):
    register_user(client)
    return auth_headers(login_user(client).json()["access_token"])


def change(client, headers, current=OLD, new=NEW):
    return client.post(
        "/me/password",
        headers=headers,
        json={"current_password": current, "new_password": new},
    )


def test_account_changes_require_login(client):
    assert change(client, {}).status_code == 401
    assert client.patch("/me", json={"full_name": "Ada"}).status_code == 401


def test_password_change(client, headers):
    assert change(client, headers).status_code == 200
    assert login_user(client, password=NEW).status_code == 200
    assert login_user(client, password=OLD).status_code == 401


@pytest.mark.parametrize("current,new,status", [
    ("WrongPass123", NEW, 400),
    (OLD, OLD, 400),
    (OLD, "short", 422),
])
def test_refused_password_change_keeps_the_old_one(client, headers, current, new, status):
    assert change(client, headers, current, new).status_code == status
    assert login_user(client, password=OLD).status_code == 200


def test_password_change_cancels_reset_links(client, headers, monkeypatch, capsys):
    monkeypatch.setenv("PASSWORD_RESET_DEV_LINKS", "true")
    client.post("/auth/forgot-password", json={"email": EMAIL})
    token = capsys.readouterr().out.split("#token=")[1].split()[0]

    change(client, headers)

    reset = {"token": token, "new_password": "AnotherPass789"}
    assert client.post("/auth/reset-password", json=reset).status_code == 400


def test_name_change_cannot_change_role_or_email(client, headers):
    response = client.patch("/me", headers=headers, json={
        "full_name": "  Ada Obi ", "role": "super_admin", "email": "x@example.com",
    })
    user = login_user(client).json()["user"]
    assert response.json() == user
    assert (user["full_name"], user["role"], user["email"]) == ("Ada Obi", "user", EMAIL)
    assert client.patch("/me", headers=headers, json={"full_name": "  "}).status_code == 422
