import re
from datetime import datetime, timedelta, timezone

import pytest

import password_reset
from database import SessionLocal
from models import PasswordResetToken, User
from tests.test_api import auth_headers, login_user, register_user, set_user_role

EMAIL = "user@example.com"
OLD_PASSWORD = "SecurePass123"
NEW_PASSWORD = "BrandNewPass456"


@pytest.fixture(autouse=True)
def dev_links(monkeypatch):
    monkeypatch.setenv("PASSWORD_RESET_DEV_LINKS", "true")
    monkeypatch.delenv("FRONTEND_URL", raising=False)


def forgot(client, email=EMAIL):
    return client.post("/auth/forgot-password", json={"email": email})


def reset(client, token, password=NEW_PASSWORD):
    return client.post(
        "/auth/reset-password",
        json={"token": token, "new_password": password},
    )


def request_token(client, capsys, email=EMAIL):
    """Request a reset and read the token from the development link."""
    capsys.readouterr()
    assert forgot(client, email).status_code == 200
    match = re.search(r"/reset-password#token=(\S+)", capsys.readouterr().out)
    assert match, "No development reset link was printed."
    return match.group(1)


def stored_tokens():
    db = SessionLocal()
    try:
        return db.query(PasswordResetToken).all()
    finally:
        db.close()


def test_response_is_identical_for_known_and_unknown_email(client, capsys):
    register_user(client)

    unknown = forgot(client, "nobody@example.com")
    assert stored_tokens() == []
    assert "token=" not in capsys.readouterr().out

    known = forgot(client)
    assert len(stored_tokens()) == 1

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


def test_token_is_stored_only_as_hash_and_expires_in_15_minutes(client, capsys):
    register_user(client)
    token = request_token(client, capsys)

    row = stored_tokens()[0]
    assert row.token_hash != token
    assert row.token_hash == password_reset.hash_reset_token(token)

    expires_at = row.expires_at.replace(tzinfo=timezone.utc)
    remaining = expires_at - datetime.now(timezone.utc)
    assert timedelta(minutes=14) < remaining <= timedelta(minutes=15)


def test_successful_reset_changes_which_password_works(client, capsys):
    register_user(client)
    token = request_token(client, capsys)

    assert reset(client, token).status_code == 200
    assert login_user(client, password=NEW_PASSWORD).status_code == 200
    assert login_user(client, password=OLD_PASSWORD).status_code == 401


def test_invalid_token_is_rejected(client):
    register_user(client)

    assert reset(client, "not-a-real-token").status_code == 400
    assert login_user(client, password=OLD_PASSWORD).status_code == 200


def test_expired_token_is_rejected(client, capsys):
    register_user(client)
    token = request_token(client, capsys)

    db = SessionLocal()
    try:
        db.query(PasswordResetToken).update(
            {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
        )
        db.commit()
    finally:
        db.close()

    assert reset(client, token).status_code == 400
    assert login_user(client, password=OLD_PASSWORD).status_code == 200


def test_token_cannot_be_reused(client, capsys):
    register_user(client)
    token = request_token(client, capsys)

    assert reset(client, token).status_code == 200
    assert reset(client, token, "AnotherPass789").status_code == 400
    assert login_user(client, password=NEW_PASSWORD).status_code == 200


def test_reset_cancels_only_that_users_other_tokens(client, capsys):
    register_user(client)
    register_user(client, email="other@example.com")

    first = request_token(client, capsys)
    second = request_token(client, capsys)
    other = request_token(client, capsys, "other@example.com")

    assert reset(client, second).status_code == 200
    assert reset(client, first).status_code == 400
    assert reset(client, other).status_code == 200


def test_weak_password_is_rejected_without_using_the_token(client, capsys):
    register_user(client)
    token = request_token(client, capsys)

    assert reset(client, token, "short").status_code == 422
    assert reset(client, token).status_code == 200


def test_inactive_account_cannot_reset(client, capsys):
    register_user(client)
    token = request_token(client, capsys)

    db = SessionLocal()
    try:
        db.query(User).update({"is_active": False})
        db.commit()
    finally:
        db.close()

    assert reset(client, token).status_code == 400
    forgot(client)
    assert len(stored_tokens()) == 1


def test_super_admin_keeps_id_role_and_expenses(client, capsys):
    created = register_user(client).json()["user"]
    set_user_role(EMAIL, "super_admin")
    access_token = login_user(client).json()["access_token"]
    client.post(
        "/expenses",
        headers=auth_headers(access_token),
        json={
            "name": "Groceries",
            "amount": 5000,
            "category": "Food",
            "date": "2026-12-01",
        },
    )

    assert reset(client, request_token(client, capsys)).status_code == 200

    login = login_user(client, password=NEW_PASSWORD).json()
    assert login["user"] == {**created, "role": "super_admin"}

    headers = auth_headers(login["access_token"])
    expenses = client.get("/expenses", headers=headers).json()
    assert [expense["name"] for expense in expenses] == ["Groceries"]
    assert client.get("/admin/administrators", headers=headers).status_code == 200


def test_unavailable_delivery_is_reported_the_same_for_everyone(
    client, monkeypatch
):
    register_user(client)
    monkeypatch.delenv("PASSWORD_RESET_DEV_LINKS")

    known = forgot(client)
    unknown = forgot(client, "nobody@example.com")

    assert known.status_code == unknown.status_code == 503
    assert known.json() == unknown.json()
    assert stored_tokens() == []


def test_links_are_never_printed_with_a_production_database(monkeypatch):
    monkeypatch.setattr(
        password_reset, "DATABASE_URL", "postgresql+psycopg://host/db"
    )

    assert password_reset.dev_links_enabled() is False
