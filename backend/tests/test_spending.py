from datetime import date

from ai_service import calculate_spending_patterns, generate_spending_insights
from tests.test_api import auth_headers, login_user, register_user

TODAY = date(2026, 12, 26)


def expense(day, amount, category="Food"):
    return {"name": "x", "amount": amount, "category": category, "date": day}


def patterns(*expenses, today=TODAY, budget=None):
    return calculate_spending_patterns(list(expenses), budget=budget, today=today)


def test_savings_and_own_transfers_are_not_spending():
    result = patterns(
        expense("2026-12-02", 1000),
        expense("2026-12-03", 300, "Savings"),
        expense("2026-11-03", 50, "Savings"),
        expense("2026-12-04", 50000, "Not spending"),
        budget=2000,
    )
    assert result["total"] == result["current_month_total"] == 1000
    assert result["expense_count"] == 1
    assert result["saved_this_month"] == 300
    assert result["budget_remaining"] == 1000
    assert [c["category"] for c in result["category_distribution"]] == ["Food"]


def test_part_month_is_not_compared():
    result = patterns(expense("2026-11-26", 100), expense("2026-12-02", 5000))
    assert result["comparison_available"] is False
    assert result["monthly_change"] is None
    assert result["category_changes"] == result["unusual_spending"] == []
    assert result["previous_month_same_days_total"] is None


def test_same_days_of_each_month_are_compared():
    records = [
        expense("2026-11-02", 1000),
        expense("2026-11-28", 9000),
        expense("2026-12-02", 1500),
    ]
    assert patterns(*records)["previous_month_same_days_total"] == 1000
    assert patterns(*records)["monthly_change"]["percentage"] == 50
    end = patterns(*records, today=date(2026, 12, 31))
    assert end["previous_month_same_days_total"] == 10000


def test_only_savings_does_not_call_ai(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    text = generate_spending_insights([expense("2026-12-02", 5, "Savings")])
    assert "no recorded expenses" in text


def test_category_changes_for_every_expense_with_the_name(client):
    def signed_in(email):
        register_user(client, email=email)
        return auth_headers(login_user(client, email=email).json()["access_token"])

    owner, other = signed_in("a@example.com"), signed_in("b@example.com")
    for headers, name in ((owner, "ADA OBI"), (owner, "Ada Obi"), (owner, "Musa"), (other, "ADA OBI")):
        client.post("/expenses", headers=headers, json={
            "name": name, "amount": 5, "category": "Others", "date": "2026-12-01",
        })

    change = {"name": "ada obi", "category": "Family & Friends"}
    assert client.patch("/expenses/category", json=change).status_code == 401
    assert client.patch("/expenses/category", headers=owner, json=change).json() == {"updated": 2}

    def categories(headers):
        return sorted(e["category"] for e in client.get("/expenses", headers=headers).json())

    assert categories(owner) == ["Family & Friends", "Family & Friends", "Others"]
    assert categories(other) == ["Others"]
    missing = {"name": "nobody", "category": "Food"}
    assert client.patch("/expenses/category", headers=owner, json=missing).status_code == 404
