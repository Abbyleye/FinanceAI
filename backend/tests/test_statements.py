"""Statements here are invented, using the same layout as an OPay export."""

import io
from datetime import date, datetime

import pytest
from openpyxl import Workbook

from statements import read_statement
from tests.test_api import auth_headers, login_user, register_user

TODAY = date(2026, 12, 26)
HEAD = ["Trans. Date", "Value Date", "Description", "Debit(₦)", "Credit(₦)",
        "Balance After(₦)", "Channel", "Transaction Reference"]


def line(when, description, debit="--", credit="--", reference="1"):
    return [when, when[:11], description, debit, credit, "0.00", "Mobile", reference]


def workbook(*sheets):
    book = Workbook()
    book.remove(book.active)
    for rows in sheets:
        sheet = book.create_sheet()
        for row in rows:
            sheet.append(row)
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def opay(total="₦6,700.00", extra=()):
    wallet = [
        ["Wallet Account Statement"],
        ["Account Name", "ADA OBI", "Account Number", "8030000000"],
        ["Opening Balance", "₦0.00", "Total Debit", total, "Debit Count", 4.0],
        [],
        HEAD,
        line("20 Dec 2026 10:05:11", "Transfer to JOHN MUSA | OPay | 8031111111 ", "5,000.00", reference="101"),
        line("20 Dec 2026 10:05:10", "Withdrawal and Payment ", credit="5,000.00", reference="102"),
        line("19 Dec 2026 09:00:00", "Airtime | 8030000000 | MTN ", "100.00", reference="103"),
        line("19 Dec 2026 09:00:00", "Airtime | 8030000000 | MTN ", "100.00", reference="104"),
        line("18 Dec 2026 08:00:00", "Transfer to ZED FOODS , Lagos - Shop | Moniepoint | 5000000000 ", "1,500.00", reference="105"),
        line("17 Dec 2026 08:00:00", "Transfer from ADA | GTBank | 0100000000", credit="9,000.00", reference="106"),
        *extra,
    ]
    savings = [
        ["Savings Account Statement"],
        HEAD,
        line("20 Dec 2026 10:05:10", "Withdrawal and Payment ", "5,000.00", reference="201"),
        line("20 Dec 2026 00:01:00", "OWealth Interest Earned ", credit="5.00", reference="202"),
    ]
    return workbook(wallet, savings)


def test_opay_statement_counts_each_payment_once():
    result = read_statement(opay(), TODAY)

    assert [(p["date"], p["name"], p["amount"], p["category"]) for p in result["payments"]] == [
        ("2026-12-20", "JOHN MUSA", 5000, None),
        ("2026-12-19", "Airtime - MTN", 100, "Airtime"),
        ("2026-12-19", "Airtime - MTN", 100, "Airtime"),
        ("2026-12-18", "ZED FOODS , Lagos - Shop", 1500, "Food"),
    ]
    assert result["own_transfers_skipped"] == 1
    assert result["totals_agree"] is True
    assert len({p["source_key"] for p in result["payments"]}) == 4


def test_total_that_does_not_agree_is_reported():
    assert read_statement(opay(total="₦9,999.00"), TODAY)["totals_agree"] is False


def test_payment_with_unreadable_date_is_reported():
    extra = [line("not a date at all", "Card payment", "50.00")]
    result = read_statement(opay(total="₦6,750.00", extra=extra), TODAY)
    assert result["unread_rows"] == 1
    assert result["totals_agree"] is False


def test_refunded_payment_is_marked():
    extra = [line("19 Dec 2026 07:00:00", "Refund for failed transfer", credit="1,500.00")]
    payments = read_statement(opay(extra=extra), TODAY)["payments"]
    assert [p["amount"] for p in payments if p["refunded"]] == [1500]


def test_move_between_own_accounts_is_skipped_by_time_and_amount():
    first = [HEAD, line("20 Dec 2026 10:00:00", "Move to vault", "700.00")]
    second = [HEAD, line("20 Dec 2026 10:00:30", "Vault top up", credit="700.00")]
    with pytest.raises(ValueError):
        read_statement(workbook([["nothing"]]), TODAY)
    result = read_statement(workbook(first, second), TODAY)
    assert result["payments"] == [] and result["own_transfers_skipped"] == 1


@pytest.mark.parametrize("description,name,category", [
    ("Transfer to POS Transfer - MUSA ALI | Moniepoint | 5000000000", "POS - MUSA ALI", "Cash Withdrawal"),
    ("Transfer to POS Transfer-MUSA ALI | OPay | 5000000000", "POS - MUSA ALI", "Cash Withdrawal"),
    ("Transfer to Zed Store - ZED STORE | OPay | 5000000000", "Zed Store", None),
    ("Transfer to NEW HOPE CHRISTIAN CENTRE | OPay | 5000000000", "NEW HOPE CHRISTIAN CENTRE", "Giving"),
    ("Transfer to ZED MALL , Lagos - ZED SUPERMARKE | OPay | 5000000000", "ZED MALL , Lagos - ZED SUPERMARKE", "Food"),
    ("Targets Deposit ", "Targets Deposit", "Savings"),
    ("Stamp Duty", "Stamp Duty", "Bank Charges"),
    ("Transfer to ZED COOPERATIVE | OPay | 5000000000", "ZED COOPERATIVE", "Loans & Cooperative"),
])
def test_names_and_categories(description, name, category):
    content = workbook([HEAD, line("20 Dec 2026 10:00:00", description, "10.00")])
    payment = read_statement(content, TODAY)["payments"][0]
    assert (payment["name"], payment["category"]) == (name, category)


def test_transfer_to_own_name_is_marked():
    extra = [
        line("16 Dec 2026 08:00:00", "Transfer to OBI ADA CHI | GTBank | 0100000000", "50.00"),
        line("16 Dec 2026 08:05:00", "Transfer to ADA BELLO | GTBank | 0100000000", "50.00"),
    ]
    payments = read_statement(opay(total="₦6,800.00", extra=extra), TODAY)["payments"]
    assert [p["name"] for p in payments if p["own_name"]] == ["OBI ADA CHI"]


def test_other_bank_layouts():
    amounts = workbook([
        ["Date", "Narration", "Amount", "Type"],
        [datetime(2026, 12, 20), "SHOPRITE LAGOS", 2500, "DR"],
        [datetime(2026, 12, 20), "SALARY", 90000, "CR"],
    ])
    signed = workbook([
        ["Transaction Date", "Details", "Amount"],
        ["20/12/2026", "SHOPRITE LAGOS", "-2,500.00"],
        ["20/12/2026", "SALARY", "90,000.00"],
    ])
    for content in (amounts, signed):
        payments = read_statement(content, TODAY)["payments"]
        assert [(p["name"], p["amount"], p["date"]) for p in payments] == [
            ("SHOPRITE LAGOS", 2500, "2026-12-20")
        ]


@pytest.mark.parametrize("content,message", [
    (b"hello", "not an Excel"),
    (b"\xd0\xcf\x11\xe0 old", "password-protected"),
    (b"", "not an Excel"),
])
def test_unusable_files_are_refused(content, message):
    with pytest.raises(ValueError, match=message):
        read_statement(content, TODAY)


# --- Endpoints ---

def signed_in(client, email="user@example.com"):
    register_user(client, email=email)
    return auth_headers(login_user(client, email=email).json()["access_token"])


def read(client, headers, content=None):
    return client.post(
        "/expenses/read-statement",
        headers={**headers, "Content-Type": "application/octet-stream"},
        content=opay() if content is None else content,
    )


def to_import(payments):
    fields = ("name", "amount", "category", "date", "source_key")
    return {"expenses": [{field: p[field] for field in fields} for p in payments]}


def test_statement_endpoints_require_login(client):
    assert read(client, {}).status_code == 401
    assert client.post("/expenses/import", json={"expenses": []}).status_code == 401


def test_reading_saves_nothing(client):
    headers = signed_in(client)
    response = read(client, headers)
    assert response.status_code == 200
    assert {p["status"] for p in response.json()["payments"]} == {"new"}
    assert client.get("/expenses", headers=headers).json() == []


def test_same_statement_cannot_be_added_twice(client):
    headers = signed_in(client)
    body = to_import(read(client, headers).json()["payments"])

    first = client.post("/expenses/import", headers=headers, json=body)
    again = client.post("/expenses/import", headers=headers, json=body)

    assert (first.status_code, first.json()) == (201, {"added": 4, "skipped": 0})
    assert again.json() == {"added": 0, "skipped": 4}
    assert len(client.get("/expenses", headers=headers).json()) == 4
    assert {p["status"] for p in read(client, headers).json()["payments"]} == {"already_added"}


def test_two_users_can_add_the_same_payment(client):
    for email in ("one@example.com", "two@example.com"):
        headers = signed_in(client, email)
        body = to_import(read(client, headers).json()["payments"])
        assert client.post("/expenses/import", headers=headers, json=body).json()["added"] == 4


def test_manual_expense_gives_one_duplicate_warning_and_category(client):
    headers = signed_in(client)
    client.post("/expenses", headers=headers, json={
        "name": "airtime - mtn", "amount": 100, "category": "Utilities", "date": "2026-12-19",
    })
    airtime = [p for p in read(client, headers).json()["payments"] if p["amount"] == 100]
    assert [p["status"] for p in airtime] == ["possible_duplicate", "new"]
    assert {p["category"] for p in airtime} == {"Utilities"}


def test_import_is_all_or_nothing(client):
    headers = signed_in(client)
    body = to_import(read(client, headers).json()["payments"])
    body["expenses"][-1]["amount"] = -1
    assert client.post("/expenses/import", headers=headers, json=body).status_code == 422
    assert client.get("/expenses", headers=headers).json() == []


def test_own_transfer_status_and_newest_expense_first(client):
    headers = signed_in(client)
    extra = [line("21 Dec 2026 08:00:00", "Transfer to ADA OBI | GTBank | 0100000000", "50.00")]
    payments = read(client, headers, opay(extra=extra)).json()["payments"]
    own = [p for p in payments if p["status"] == "own_account"]
    assert [(p["name"], p["category"]) for p in own] == [("ADA OBI", "Not spending")]

    client.post("/expenses/import", headers=headers, json=to_import(payments))
    days = [e["date"] for e in client.get("/expenses", headers=headers).json()]
    assert days == sorted(days, reverse=True)


def test_large_file_is_refused(client):
    assert read(client, signed_in(client), b"x" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_own_transfer_is_not_asked_about_again_once_categorised(client):
    headers = signed_in(client)
    client.post("/expenses", headers=headers, json={
        "name": "Ada Obi", "amount": 9, "category": "Business", "date": "2026-12-01",
    })
    extra = [line("21 Dec 2026 08:00:00", "Transfer to ADA OBI | GTBank | 0100000000", "50.00")]
    payment = read(client, headers, opay(extra=extra)).json()["payments"][-1]
    assert (payment["status"], payment["category"]) == ("new", "Business")
