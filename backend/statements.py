"""Read spending from an Excel bank statement.

Banks use different layouts, so the reader looks for a heading row with
a date, a description and money out. The file is never saved.
"""

import hashlib
import io
import re
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta

from openpyxl import load_workbook

from bank_alerts import NIGERIA_TIME, _clean_name, _find_date, suggest_category

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 60 * 1024 * 1024
MAX_ROWS = 10_000

# Headings used by different banks, best choice first.
HEADINGS = {
    "date": ["trans date", "transaction date", "date time", "date", "transaction time", "posting date", "posted date", "value date"],
    "description": ["description", "transaction description", "narration", "transaction details", "details", "remarks", "particulars"],
    "debit": ["debit", "debits", "debit amount", "money out", "withdrawal", "withdrawals", "paid out", "dr"],
    "credit": ["credit", "credits", "credit amount", "money in", "deposit", "deposits", "lodgement", "lodgements", "paid in", "cr"],
    "amount": ["amount", "transaction amount"],
    "type": ["type", "transaction type", "dr cr", "cr dr", "debit credit"],
    "reference": ["transaction reference", "reference", "reference number", "reference no", "ref", "ref no", "transaction id", "session id"],
}

# OPay moves money from OWealth savings to the wallet before each payment.
# The payment itself has its own row, so these must not be counted too.
INTERNAL = re.compile(r"withdrawal and payment|owealth|auto-?\s?save", re.IGNORECASE)
REFUND = re.compile(r"refund|revers", re.IGNORECASE)


def _open_workbook(content: bytes):
    if content.startswith(b"\xd0\xcf\x11\xe0"):
        raise ValueError(
            "This file is password-protected or in the old .xls format. "
            "Open it in Excel, remove the password, and save it as .xlsx."
        )
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            unpacked = sum(item.file_size for item in archive.infolist())
        if unpacked > MAX_UNPACKED_BYTES:
            raise ValueError("This statement is too large. Try a shorter period.")
        return load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("This is not an Excel (.xlsx) statement.") from error


def _heading(value) -> str:
    """Turn "Trans. Date" or "Debit(₦)" into "trans date" or "debit"."""
    text = re.sub(r"\(.*?\)", " ", str(value or "").lower())
    return " ".join(re.findall(r"[a-z]+", text))


def _find_columns(row) -> dict[str, int] | None:
    headings = [_heading(value) for value in row]
    columns = {}
    for field, choices in HEADINGS.items():
        for choice in choices:
            if choice in headings:
                columns[field] = headings.index(choice)
                break
    has_money = "debit" in columns or "amount" in columns
    return columns if has_money and {"date", "description"} <= columns.keys() else None


def _money(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"[₦,\s]|NGN", "", str(value), flags=re.IGNORECASE)
    match = re.fullmatch(r"([-+(]?)(\d+(?:\.\d+)?)\)?", text)
    if not match:
        return None
    amount = float(match.group(2))
    return -amount if match.group(1) in ("-", "(") else amount


def _when(value, today: date) -> tuple[date | None, datetime | None]:
    """Return the day, and the exact time when the statement gives one."""
    if isinstance(value, datetime):
        exact = value if value.time() != datetime.min.time() else None
        return (value.date() if value.date() <= today else None), exact
    if isinstance(value, date):
        return (value if value <= today else None), None

    text = str(value or "")
    day = _find_date(text, today)
    clock = re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap]m)?", text, re.IGNORECASE)
    if day is None or clock is None:
        return day, None
    hour = int(clock[1])
    if clock[4]:
        hour = hour % 12 + (12 if clock[4].lower() == "pm" else 0)
    try:
        return day, datetime(day.year, day.month, day.day, hour, int(clock[2]), int(clock[3] or 0))
    except ValueError:
        return day, None


def _name(description: str) -> str:
    """Make "Transfer to ADA OBI | OPay | 8030000000" readable."""
    parts = [_clean_name(part) for part in description.split("|")]
    parts = [part for part in parts if part]

    if parts and parts[0].lower().startswith("transfer to "):
        # Keep only who was paid, without their bank.
        name = parts[0][len("transfer to "):].strip()
        name = re.sub(r"^POS Transfer\s*-\s*", "POS - ", name, flags=re.IGNORECASE)
        parts = re.split(r"\s+-\s+", name)

    # Some banks repeat the same shop name.
    unique: dict[str, str] = {}
    for part in parts:
        unique.setdefault(part.lower(), part)

    return " - ".join(unique.values())[:100].strip() or "Bank payment"


def _name_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", text.lower()))


def _read_sheet(sheet, number: int, today: date) -> tuple[list[dict], bool, int]:
    """Return the sheet's rows, whether its total agrees, and unread rows."""
    owner: set[str] = set()
    sheet.reset_dimensions()
    columns = None
    stated_total = None
    rows, unread = [], 0

    for index, row in enumerate(sheet.iter_rows(values_only=True)):
        if index >= MAX_ROWS:
            raise ValueError("This statement is too long. Try a shorter period.")
        if columns is None:
            for position, value in enumerate(row[:-1]):
                if _heading(value) == "total debit":
                    stated_total = _money(row[position + 1])
                if _heading(value) == "account name":
                    owner = _name_words(str(row[position + 1] or ""))
            columns = _find_columns(row)
            continue

        def cell(field):
            position = columns.get(field)
            return row[position] if position is not None and position < len(row) else None

        debit, credit = _money(cell("debit")), _money(cell("credit"))
        if "debit" not in columns:
            amount = _money(cell("amount"))
            kind = str(cell("type") or "").strip().lower()
            if amount is not None:
                if amount < 0 or kind.startswith("d"):
                    debit = amount
                else:
                    credit = amount
        debit, credit = abs(debit or 0), abs(credit or 0)
        if not debit and not credit:
            continue

        day, exact = _when(cell("date"), today)
        if day is None:
            unread += 1 if debit else 0
            continue

        description = str(cell("description") or "").strip()

        rows.append({
            "sheet": number,
            # Two names in common with the account owner suggests a
            # transfer to their own account at another bank.
            "own_name": len(owner & _name_words(description)) >= 2,
            "day": day,
            "exact": exact,
            "description": description,
            "debit": debit,
            "credit": credit,
            "reference": str(cell("reference") or "").strip(),
            "when_text": str(cell("date")),
        })

    if columns is None:
        return [], True, 0
    total = sum(row["debit"] for row in rows)
    agrees = stated_total is None or abs(total - stated_total) < 0.01
    return rows, agrees, unread


def _mark_own_transfers(rows: list[dict]) -> None:
    """Mark money moved between the accounts inside this statement."""
    for row in rows:
        row["internal"] = bool(INTERNAL.search(row["description"]))

    credits = [row for row in rows if row["credit"] and row["exact"]]
    used = set()
    for row in rows:
        if row["internal"] or not row["debit"] or not row["exact"]:
            continue
        for position, other in enumerate(credits):
            if (
                position not in used
                and other["sheet"] != row["sheet"]
                and other["credit"] == row["debit"]
                and abs(other["exact"] - row["exact"]) <= timedelta(minutes=2)
            ):
                used.add(position)
                row["internal"] = True
                break


def _mark_refunds(rows: list[dict]) -> None:
    """Mark a payment that was later reversed for the same amount."""
    for refund in rows:
        if not refund["credit"] or not REFUND.search(refund["description"]):
            continue
        matches = [
            row for row in rows
            if row["debit"] == refund["credit"]
            and not row["internal"]
            and not row.get("refunded")
            and row["sheet"] == refund["sheet"]
            and row["day"] <= refund["day"]
            and not (row["exact"] and refund["exact"] and row["exact"] > refund["exact"])
        ]
        if matches:
            max(matches, key=lambda row: (row["day"], row["exact"] or datetime.min))["refunded"] = True


def read_statement(content: bytes, today: date | None = None) -> dict:
    """Return the payments in a statement. Raise ValueError if unreadable."""
    today = today or datetime.now(NIGERIA_TIME).date()
    workbook = _open_workbook(content)

    rows, totals_agree, unread = [], True, 0
    try:
        for number, sheet in enumerate(workbook.worksheets):
            sheet_rows, agrees, sheet_unread = _read_sheet(sheet, number, today)
            rows += sheet_rows
            totals_agree = totals_agree and agrees
            unread += sheet_unread
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("FinanceAI could not read this Excel file.") from error
    finally:
        workbook.close()

    if not rows:
        raise ValueError(
            "FinanceAI could not find transactions in this file. It needs "
            "columns for the date, description and money out (debit)."
        )

    _mark_own_transfers(rows)
    _mark_refunds(rows)

    payments, seen = [], Counter()
    for row in rows:
        if not row["debit"] or row["internal"]:
            continue
        # A fingerprint of the row, so the same payment is never added
        # twice. The bank's own reference is not stored.
        identity = "|".join([
            row["reference"], row["when_text"], row["description"], f"{row['debit']:.2f}",
        ])
        seen[identity] += 1
        name = _name(row["description"])
        payments.append({
            "name": name,
            "amount": row["debit"],
            "date": row["day"].isoformat(),
            # A transfer to a POS agent is how many people withdraw cash.
            "category": "Cash Withdrawal" if name.startswith("POS - ") else suggest_category(name),
            "refunded": row.get("refunded", False),
            "own_name": row["own_name"],
            "source_key": hashlib.sha256(f"{identity}|{seen[identity]}".encode()).hexdigest(),
        })

    return {
        "payments": payments,
        "own_transfers_skipped": sum(1 for row in rows if row["debit"] and row["internal"]),
        "unread_rows": unread,
        "totals_agree": totals_agree and not unread,
    }
