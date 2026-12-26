"""All alerts here are invented, in styles used by Nigerian banks and apps."""

from datetime import date

import pytest

from bank_alerts import CATEGORY_WORDS, read_bank_alert
from tests.test_api import auth_headers, login_user, register_user

TODAY = date(2026, 12, 25)
DAY = "2026-12-20"

DEBITS = {
    "labels, one per line": (
        "Acct: ******1234\nAmt: NGN5,000.00 DR\nDesc: POS/SHOPRITE LAGOS/000111222\n"
        "Avail Bal: NGN10,000.00\nDate: 2026-12-20 14:05",
        5000, DAY, "POS/SHOPRITE LAGOS", "Food"),
    "everything on one line": (
        "Txn: Debit | Acct: 012****789 | Amt: NGN25,000.00 | Desc: TRANSFER TO ADA OBI-FOODSTUFF "
        "| Date: 20-12-2026 14:05 | Avail Bal: NGN140,350.20 | Ref: 000123456789",
        25000, DAY, "TRANSFER TO ADA OBI-FOODSTUFF", "Food"),
    "description without a label": (
        "Acct:221****123\nDT:20/12/2026:2:05:10 PM\nPOS PURCHASE BOLT RIDE\n"
        "DR Amt:3,200.00\nBal:9,800.00",
        3200, DAY, "POS PURCHASE BOLT RIDE", "Transport"),
    "balance marked CR on a debit": (
        "Txn: Debit\nAc:2XX..12X\nAmt:NGN 1,500.50\nDes:MTN AIRTIME VTU\n"
        "Date:20-DEC-2026 14:05\nBal:NGN 8,000.00CR",
        1500.5, DAY, "MTN AIRTIME VTU", "Airtime"),
    "Debit used as the account label": (
        "Debit: 3082XXXX123\nAmt: NGN700.00\nDate: 20-DEC-26 14:05:10\n"
        "Desc: IKEDC ELECTRICITY\nBal: NGN2,000.00CR",
        700, DAY, "IKEDC ELECTRICITY", "Utilities"),
    "small bank charge": (
        "Acct: ******1234 Amt: NGN80.00 DR Desc: USSD NIP RECOVERY CHARGE Avail Bal: NGN900.00",
        80, None, "USSD NIP RECOVERY CHARGE", "Bank Charges"),
    "app sentence": (
        "You just sent ₦4,000.00 to ADA OBI on 20th Dec, 2026. Your new balance is ₦1,234.00.",
        4000, DAY, "ADA OBI", None),
    "sentence with a fee first": (
        "Fee: ₦10.00. Your transfer of N2,000 to JOHN MUSA was successful. 20 Dec 2026",
        2000, DAY, "JOHN MUSA", None),
    "sentence with a balance first": (
        "Balance: N50,000.00. N6,500 was debited from your account for DSTV on Dec 20, 2026",
        6500, DAY, "DSTV", "Entertainment"),
    "card payment sentence": (
        "Your card ending 1234 was debited N12,000.00 at MEDPLUS PHARMACY on 20/12/2026. Bal N5,000",
        12000, DAY, "MEDPLUS PHARMACY", "Healthcare"),
    "app receipt": (
        "Transaction Type: Transfer\nTransaction Amount: ₦9,000.00\nRecipient Name: ADA OBI\n"
        "Transaction Date: 20DEC26\nPaid from savings",
        9000, DAY, "ADA OBI", None),
    "no space before DR": (
        "Acct:0123456789\nAmt:NGN5,000.00DR\nDesc:POS UBER\nBal:NGN1.00",
        5000, None, "POS UBER", "Transport"),
    "charged": (
        "You have been charged ₦1,200 for UBER TRIP",
        1200, None, "UBER TRIP", "Transport"),
    "email layout": (
        "Debit transaction\nAccount Number : ******1234\nDescription : AIRTIME PURCHASE MTN\n"
        "Amount : NGN 500.00\nValue Date : 20-Dec-2026\nRemarks : \n"
        "Time of Transaction : 2:05 PM\nCurrent Balance : NGN 900.00\nAvailable Balance : NGN 900.00",
        500, DAY, "AIRTIME PURCHASE MTN", "Airtime"),
}

CREDITS = {
    "CR beside amount": "Acct: ******1234\nAmt: NGN7,500.00 CR\nDesc: CASH DEPOSIT\nAvail Bal: NGN9,000.00",
    "type label": "Txn: Credit\nAc:2XX..12X\nAmt:NGN 5,000.00\nDes:TRF FROM ADA PAYMENT\nBal:NGN 8,000.00CR",
    "interest": "Acc#: 0008****** Amt: 3,133.64 Desc: Credit Interest Capitalised Time: 01-12-12 @00:40",
    "received": "You received ₦3,000.00 from ADA OBI. Balance: ₦5,000.00",
    "refund": "A refund of N2,000 has been made to your account",
}


@pytest.mark.parametrize("alert,amount,day,name,category", DEBITS.values(), ids=DEBITS)
def test_debit_alerts(alert, amount, day, name, category):
    assert read_bank_alert(alert, TODAY) == {
        "type": "debit",
        "name": name,
        "amount": amount,
        "date": day,
        "category": category,
    }


@pytest.mark.parametrize("alert", CREDITS.values(), ids=CREDITS)
def test_credit_alerts_are_not_read_as_spending(alert):
    assert read_bank_alert(alert, TODAY)["type"] == "credit"


@pytest.mark.parametrize("alert", [
    "Your transaction of NGN5,000.00 at SHOPRITE was declined",
    "Transfer of N2,000 to ADA OBI failed due to insufficient funds",
])
def test_failed_payments_are_not_read_as_spending(alert):
    assert read_bank_alert(alert, TODAY)["type"] == "failed"


@pytest.mark.parametrize("alert,message", [
    ("Your OTP is 123456. Do not share it.", "could not find an amount"),
    ("Hello, how are you?", "could not find an amount"),
    ("Amt: NGN" + "9" * 400, "could not find an amount"),
    ("Txn: Debit\nAmt: USD 20.00\nDesc: NETFLIX\nBal: NGN5,000.00", "not in naira"),
    ("Amt: NGN5.00 DR\nDesc: A\nAmt: NGN6.00 DR\nDesc: B", "one alert at a time"),
])
def test_unusable_text_is_refused(alert, message):
    with pytest.raises(ValueError, match=message):
        read_bank_alert(alert, TODAY)


@pytest.mark.parametrize("written,expected", [
    ("05/12/2026", "2026-12-05"),
    ("12/20/2026", "2026-12-20"),
    ("26th Nov", "2026-11-26"),
    ("28 Dec", "2025-12-28"),
    ("20/12/2030", None),
])
def test_dates(written, expected):
    alert = f"Amt: NGN5.00 DR\nDesc: X\nDate: {written}"
    assert read_bank_alert(alert, TODAY)["date"] == expected


def test_account_and_reference_numbers_are_removed_from_the_name():
    alert = "Amt: NGN5.00 DR\nDesc: NIP/ADA OBI/0123456789/REF9988776655\nBal: NGN1.00"
    assert read_bank_alert(alert, TODAY)["name"] == "NIP/ADA OBI"


def test_categories_exist_in_the_frontend():
    from pathlib import Path

    page = Path(__file__).parents[2] / "frontend/src/categories.js"
    source = page.read_text(encoding="utf-8")
    for category, _ in CATEGORY_WORDS:
        assert f'"{category}"' in source


ALERT = "Amt: NGN5,000.00 DR\nDesc: SHOPRITE LAGOS\nDate: 20/12/2026"


def signed_in(client, email="user@example.com"):
    register_user(client, email=email)
    return auth_headers(login_user(client, email=email).json()["access_token"])


def test_endpoint_requires_login(client):
    assert client.post("/expenses/read-alert", json={"text": ALERT}).status_code == 401


def test_endpoint_suggests_without_saving(client):
    headers = signed_in(client)
    response = client.post("/expenses/read-alert", headers=headers, json={"text": ALERT})

    assert response.status_code == 200
    assert response.json()["amount"] == 5000
    assert response.json()["possible_duplicate"] is False
    assert client.get("/expenses", headers=headers).json() == []


def test_duplicate_warning_only_uses_own_expenses(client):
    owner = signed_in(client)
    other = signed_in(client, "other@example.com")
    client.post("/expenses", headers=owner, json={
        "name": "Shopping", "amount": 5000, "category": "Food", "date": DAY,
    })

    def duplicate(headers):
        response = client.post("/expenses/read-alert", headers=headers, json={"text": ALERT})
        return response.json()["possible_duplicate"]

    assert duplicate(owner) is True
    assert duplicate(other) is False


def test_endpoint_explains_unreadable_text(client):
    response = client.post(
        "/expenses/read-alert", headers=signed_in(client), json={"text": "Hello"}
    )
    assert response.status_code == 422
    assert "could not find an amount" in response.json()["detail"]
