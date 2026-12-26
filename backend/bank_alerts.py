"""Read a pasted Nigerian bank alert and suggest an expense.

The reader does not depend on one bank's layout. It looks for what
alerts have in common: an amount, debit or credit, a date and a
description. Alert text is never saved or logged.
"""

import re
from datetime import date, datetime, timedelta, timezone

# Nigeria is always one hour ahead of UTC.
NIGERIA_TIME = timezone(timedelta(hours=1))

NUMBER = r"\d{1,3}(?:,\d{3}){1,4}(?:\.\d{1,2})?|\d{1,12}(?:\.\d{1,2})?"
NAIRA = rf"(?:=N=|₦|NGN|(?<![A-Z])N)\s?({NUMBER})(?!\d)"
FOREIGN = r"(?:USD|GBP|EUR|CAD|[$£€])\s?\d"

# Labels end with ":" in alerts, for example "Amt:" or "Avail Bal:".
# Longer names come first so "Transaction Date" is not read as "Date".
LABELS = [
    ("balance", r"(?:avail(?:able)?|ledger|current|total|book|new|account|acct)?\.?\s?bal(?:ance)?"),
    ("fee", r"(?:transaction\s)?(?:fees?|charges?|vat|commission|stamp duty)"),
    ("amount", r"(?:(?P<sign>dr|cr|debit|credit)\s)?(?:(?:transaction|txn|trans)\s)?(?:amt|amount)"),
    ("date", r"(?:(?:transaction|txn|trans|value)\s)?(?:date\s?(?:/|&|and)\s?time|date|dt|time)(?:\sof\stransaction)?"),
    ("reference", r"(?:(?:transaction|txn|trans|session|payment)\s)?(?:reference|ref|id)(?:\s?(?:no|number))?"),
    ("type", r"(?:transaction|txn|trans)(?:\stype)?|type"),
    ("description", r"(?:(?:transaction|txn|trans)\s)?(?:description|desc|des|details?|narration|narrative|remarks?)"),
    ("recipient", r"(?:beneficiary|recipient|merchant)(?:\sname)?|(?:sent|paid|transfer)\sto|to"),
    ("account", r"(?:account|acct|acc|a/c|ac)(?:\s?(?:no|number|name))?\.?"),
    ("debit", r"debit"),
    ("credit", r"credit"),
]
LABEL = re.compile(
    r"(?<![A-Z0-9])(?:"
    + "|".join(f"(?P<{name}>{pattern})" for name, pattern in LABELS)
    + r")\s?(?::|#:?)",
    re.IGNORECASE,
)

FAILED = r"\b(?:declined|failed|unsuccessful|not successful|insufficient funds?)\b"
DEBIT = (
    r"\b(?:debit(?:ed)?|dr|charged|withdraw(?:al|n)|withdrew|purchased?|spent"
    r"|sent|paid|payment|transferred|transfer\s(?:of|to))\b"
)
CREDIT = r"\b(?:credit(?:ed)?|cr|received|deposit(?:ed)?|got|refund(?:ed)?|reversed|reversal)\b"

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"

# Checked in order. Category names must match frontend/src/categories.js.
CATEGORY_WORDS = [
    ("Bank Charges", ["charge", "charges", "stamp duty", "vat", "maintenance fee", "transfer fee"]),
    ("Loans & Cooperative", ["loan", "loans", "cooperative", "repayment"]),
    ("Cash Withdrawal", ["atm", "cash withdrawal"]),
    ("Airtime", ["airtime", "data", "recharge", "vtu", "mtn", "airtel", "glo", "9mobile"]),
    ("Transport", ["uber", "bolt", "indrive", "fuel", "petrol", "filling station", "transport", "bus", "taxi", "toll"]),
    ("Entertainment", ["netflix", "spotify", "dstv", "gotv", "showmax", "startimes", "cinema", "cinemas"]),
    ("Utilities", ["electricity", "ikedc", "ekedc", "aedc", "ibedc", "phed", "kedco", "nepa", "water bill", "internet"]),
    ("Healthcare", ["pharmacy", "hospital", "clinic", "medical", "laboratory", "health"]),
    ("Education", ["school", "tuition", "university", "waec", "jamb", "course"]),
    ("Housing", ["rent", "landlord", "caution fee"]),
    ("Giving", ["tithe", "offering", "church", "chapel", "christian centre", "christian center", "ministry", "ministries", "mosque", "donation", "charity"]),
    ("Personal Care", ["salon", "barber", "barbing", "spa", "cosmetics"]),
    ("Clothing", ["clothing", "boutique", "fashion", "shoes"]),
    ("Savings", ["savings", "targets deposit", "piggyvest", "cowrywise"]),
    ("Food", ["food", "foods", "foodstuff", "restaurant", "eatery", "kitchen", "bakery", "shoprite", "supermarket", "supermarke", "groceries", "chicken", "lunch"]),
]


def _find_amount(text: str) -> float | None:
    match = re.search(NAIRA, text, re.IGNORECASE)
    return float(match.group(1).replace(",", "")) if match else None


def _find_date(text: str, today: date) -> date | None:
    """Find a date, reading 05/12/2026 as 5 December as Nigerian banks do."""

    def build(day, month, year=None):
        try:
            if year is None:
                found = date(today.year, int(month), int(day))
                return found if found <= today else found.replace(year=today.year - 1)
            year = int(year)
            return date(year + 2000 if year < 100 else year, int(month), int(day))
        except ValueError:
            return None

    def month_number(name):
        return MONTHS.index(name[:3].lower()) + 1

    patterns = [
        (r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)",
         lambda m: build(m[3], m[2], m[1])),
        (r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)",
         lambda m: build(m[1], m[2], m[3]) or build(m[2], m[1], m[3])),
        (rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[-/,\s]*{MONTH}[-/,.\s]*(\d{{4}}|\d{{2}})(?![\d:])",
         lambda m: build(m[1], month_number(m[2]), m[3])),
        (rf"\b{MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})(?!\d)",
         lambda m: build(m[2], month_number(m[1]), m[3])),
        (rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[-/\s]*{MONTH}\b",
         lambda m: build(m[1], month_number(m[2]))),
    ]

    for pattern, reader in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            found = reader(match)
            if found and found <= today:
                return found

    return None


def _clean_name(text: str) -> str | None:
    """Tidy a description and drop account and reference numbers."""
    text = re.sub(r"\S*(?:\*{2,}|X{3,})\S*", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[A-Z]*\d{6,}[A-Z0-9]*", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"(?:\s*([/|\-])\s*){2,}", r"\1", text)
    text = text.strip(" -/|:;,.")[:100].strip()
    return text if re.search(r"[A-Z]", text, re.IGNORECASE) else None


def _name_from_sentence(text: str) -> str | None:
    """Find who was paid in wording such as "You sent ₦500 to ADA OBI"."""
    for word in ("to", "at", "for"):
        for match in re.finditer(
            rf"\b{word}\s+(?!your\b|you\b|N?\d)([A-Z].*?)"
            r"(?=\s(?:on|from|was|were|is|has|via|at|with|successful(?:ly)?)\b|[.,;!|\n]|$)",
            text,
            re.IGNORECASE,
        ):
            name = _clean_name(match.group(1))
            if name:
                return name
    return None


def suggest_category(text: str) -> str | None:
    text = text.lower()
    for category, words in CATEGORY_WORDS:
        for word in words:
            if re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text):
                return category
    return None


def _find_type(fields: dict, sign: str, rest: str) -> str:
    """Return "debit", "credit", "failed" or "unknown"."""
    if re.search(FAILED, rest, re.IGNORECASE):
        return "failed"

    # The clearest places first: beside the amount, then the type label.
    amount_mark = re.search(r"(?<![A-Z])(dr|cr|debit|credit)\b", fields.get("amount", ""), re.IGNORECASE)
    if amount_mark or sign:
        mark = amount_mark.group(1) if amount_mark else sign
        return "debit" if mark.lower().startswith("d") else "credit"

    for text in (
        fields.get("type", ""),
        "debit" if "debit" in fields else "credit" if "credit" in fields else "",
        rest,
        fields.get("description", ""),
    ):
        debit = re.search(DEBIT, text, re.IGNORECASE)
        credit = re.search(CREDIT, text, re.IGNORECASE)
        if debit or credit:
            if debit and credit:
                return "debit" if debit.start() < credit.start() else "credit"
            return "debit" if debit else "credit"

    return "unknown"


def read_bank_alert(text: str, today: date | None = None) -> dict:
    """Read one alert. Raise ValueError if it cannot be understood."""
    today = today or datetime.now(NIGERIA_TIME).date()
    text = text.replace("\r", "").replace("\u00a0", " ").strip()

    labels = list(LABEL.finditer(text))
    names = [label.lastgroup if label.lastgroup != "sign" else "amount" for label in labels]

    if names.count("amount") > 1:
        raise ValueError("Please paste one alert at a time.")

    # Split the alert into labelled fields. "rest" collects all wording
    # that is not a balance, fee, reference or description.
    fields: dict[str, str] = {}
    loose_lines: list[str] = []
    rest = [text[: labels[0].start()] if labels else text]
    sign = ""

    for index, (label, name) in enumerate(zip(labels, names)):
        end = labels[index + 1].start() if index + 1 < len(labels) else len(text)
        value = text[label.end() : end].strip(" |\n\t")

        if name == "amount":
            sign = label.group("sign") or ""

        if name not in ("description", "recipient"):
            # These fields are one line. Some banks put the description
            # on the next line without a label.
            value, _, extra = value.partition("\n")
            loose_lines.append(extra)
            if name in ("balance", "fee"):
                # Keep any sentence that follows the figure itself.
                rest.append(
                    re.sub(
                        rf"^(?:{NAIRA}|{NUMBER})\s?(?:cr|dr)?\b",
                        "",
                        value,
                        flags=re.IGNORECASE,
                    )
                )
            elif name not in ("account", "reference", "date"):
                rest.append(value)

        if value and name not in fields:
            fields[name] = value.strip()

    rest_text = "\n".join(rest + loose_lines)

    # Remove balances and fees written inside sentences.
    without_extras = re.sub(
        rf"\b(?:bal(?:ance)?|fee|charge|vat)\b[^\d\n]{{0,20}}?{NAIRA}(?:\s?(?:cr|dr)\b)?",
        " ",
        rest_text,
        flags=re.IGNORECASE,
    )

    amount_field = fields.get("amount", "")
    if re.search(FOREIGN, amount_field or without_extras, re.IGNORECASE) and not re.search(
        NAIRA, amount_field or without_extras, re.IGNORECASE
    ):
        raise ValueError("This alert is not in naira. Please add the expense yourself.")

    amount = _find_amount(amount_field)
    if amount is None and amount_field:
        plain = re.match(rf"[^\d]{{0,5}}({NUMBER})(?!\d)", amount_field)
        amount = float(plain.group(1).replace(",", "")) if plain else None
    if amount is None:
        amount = (
            _find_amount(fields.get("debit", "") or fields.get("credit", ""))
            or _find_amount(without_extras)
            or _find_amount(rest_text)
        )
    if not amount:
        raise ValueError("FinanceAI could not find an amount in this alert.")

    loose = " ".join(line.strip() for line in "\n".join(loose_lines).splitlines() if line.strip())
    name = (
        _clean_name(fields.get("description", "").replace("\n", " "))
        or _clean_name(fields.get("recipient", "").split("\n")[0])
        or _name_from_sentence(without_extras)
        or _clean_name(loose)
    )
    found_date = _find_date(fields.get("date", ""), today) or _find_date(text, today)

    return {
        "type": _find_type(fields, sign, without_extras),
        "name": name,
        "amount": amount,
        "date": found_date.isoformat() if found_date else None,
        "category": suggest_category(name or ""),
    }
