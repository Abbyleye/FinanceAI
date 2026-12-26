"""Alerts here are invented, in styles different banks and apps use."""

from datetime import datetime, timedelta, timezone

import pytest

from database import SessionLocal
from models import AlertConnection, User
from tests.test_api import auth_headers, login_user, register_user

TODAY = (datetime.now(timezone.utc) + timedelta(hours=1)).date().isoformat()


def signed_in(client, email="user@example.com"):
    register_user(client, email=email)
    return auth_headers(login_user(client, email=email).json()["access_token"])


@pytest.fixture
def headers(client):
    return signed_in(client)


def connect(client, headers):
    return client.post("/alerts/connection", headers=headers).json()["key"]


def send(client, key, app="Any Bank", text="Transfer Successful\nYou sent ₦5,000.00 to ADA OBI"):
    return client.post(
        "/alerts/incoming",
        headers={"X-Alert-Key": key, "Content-Type": "text/plain"},
        content=f"{app}\n{text}".encode(),
    )


def waiting(client, headers):
    return client.get("/alerts", headers=headers).json()["alerts"]


@pytest.mark.parametrize("app,text,name,amount,category", [
    ("OPay", "Transfer Successful\nYou sent ₦5,000.00 to ADA OBI", "ADA OBI", 5000, "Others"),
    ("Kuda", "Money out\nYou just spent ₦1,200.00 at ZED FOODS", "ZED FOODS", 1200, "Food"),
    ("Moniepoint", "Debit Alert\nNGN 2,500.00 was debited from your account for UBER TRIP", "UBER TRIP", 2500, "Transport"),
    ("Messages", "GTBank\nAcct: ****1234\nAmt: NGN700.00 DR\nDesc: MTN AIRTIME\nAvail Bal: NGN10.00", "MTN AIRTIME", 700, "Airtime"),
])
def test_alerts_from_different_banks_wait_for_review(client, headers, app, text, name, amount, category):
    assert send(client, connect(client, headers), app, text).json() == {"result": "added"}
    [alert] = waiting(client, headers)
    assert (alert["app_name"], alert["name"], alert["amount"], alert["category"], alert["date"], alert["status"]) == (
        app, name, amount, category, TODAY, "new"
    )
    assert client.get("/expenses", headers=headers).json() == []


@pytest.mark.parametrize("text,result", [
    ("Credit\nYou received ₦3,000.00 from ADA", "money_in"),
    ("Failed\nYour transfer of ₦3,000.00 to ADA failed", "failed_payment"),
    ("Security\nYour OTP is 123456", "not_a_payment"),
    ("", "not_a_payment"),
])
def test_other_notifications_are_not_kept(client, headers, text, result):
    assert send(client, connect(client, headers), text=text).json() == {"result": result}
    assert waiting(client, headers) == []
    assert client.get("/alerts", headers=headers).json()["last_result"] == result


def test_unclear_notification_is_marked(client, headers):
    send(client, connect(client, headers), text="Big Sale\nN500 off today")
    assert waiting(client, headers)[0]["status"] == "unsure"


def test_key_is_required_stored_as_hash_and_replaced(client, headers):
    first = connect(client, headers)
    db = SessionLocal()
    assert first not in db.query(AlertConnection).one().key_hash
    db.close()

    second = connect(client, headers)
    assert [send(client, key).status_code for key in ("", "wrong", first, second)] == [401, 401, 401, 200]

    client.delete("/alerts/connection", headers=headers)
    assert send(client, second).status_code == 401


def test_key_cannot_read_the_account(client, headers):
    key = connect(client, headers)
    assert client.get("/alerts", headers=auth_headers(key)).status_code == 401
    assert client.get("/alerts", headers={"X-Alert-Key": key}).status_code == 401


def test_inactive_user_cannot_send(client, headers):
    key = connect(client, headers)
    db = SessionLocal()
    db.query(User).update({"is_active": False})
    db.commit()
    db.close()
    assert send(client, key).status_code == 401


def approve(client, headers, alerts):
    fields = ("id", "name", "amount", "category", "date")
    body = {"alerts": [{field: alert[field] for field in fields} for alert in alerts]}
    return client.post("/alerts/approve", headers=headers, json=body)


def test_approving_twice_saves_once_and_category_is_remembered(client, headers):
    key = connect(client, headers)
    send(client, key)
    [alert] = waiting(client, headers)
    alert["category"] = "Family & Friends"

    assert approve(client, headers, [alert]).json() == {"added": 1}
    assert approve(client, headers, [alert]).json() == {"added": 0}
    assert len(client.get("/expenses", headers=headers).json()) == 1

    send(client, key)
    [again] = waiting(client, headers)
    assert (again["category"], again["status"]) == ("Family & Friends", "possible_duplicate")


def test_repeated_notification_is_marked(client, headers):
    key = connect(client, headers)
    send(client, key)
    send(client, key)
    assert [alert["status"] for alert in waiting(client, headers)] == ["sent_twice", "new"]


def test_users_cannot_touch_each_others_alerts(client, headers):
    other = signed_in(client, "other@example.com")
    send(client, connect(client, headers))
    [alert] = waiting(client, headers)

    assert waiting(client, other) == []
    assert approve(client, other, [alert]).json() == {"added": 0}
    client.delete(f"/alerts/{alert['id']}", headers=other)
    assert len(waiting(client, headers)) == 1

    client.delete(f"/alerts/{alert['id']}", headers=headers)
    assert waiting(client, headers) == []


def test_very_long_alert_is_refused(client, headers):
    assert send(client, connect(client, headers), text="a" * 9000).status_code == 413
