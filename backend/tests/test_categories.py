import pytest

from app.demo import card_pdf, checking_pdf
from app.services.categorize import CATEGORIES, RULES, categorize, merchant_key


@pytest.mark.parametrize(
    ("description", "category"),
    [
        ("1234 UBER *EATS PENDING CA", "Dining"),
        ("UBER *TRIP HELP.UBER.COM CA", "Transport"),
        ("TST* THE CORNER PLACE NY", "Dining"),
        ("COSTCO GAS #0123 ANYTOWN NJ", "Transport"),
        ("COSTCO WHSE #0123 ANYTOWN NJ", "Groceries"),
        ("TRADER JOE'S #55 ANYTOWN NJ", "Groceries"),
        ("AMZN Mktp US*AB12C", "Shopping"),
        ("Amazon Prime*AB12C", "Subscriptions"),
        ("CORNER MARKET", "Groceries"),
        ("CITY ELECTRIC", "Utilities"),
        # Parts of words are not keywords: rent, bar, market, tea.
        ("CURRENT BARGAIN MARKETING STEAK", "Uncategorized"),
        # Sent to a person, so the purpose is unknown.
        ("ZELLE TRANSFER TO SAM", "Uncategorized"),
    ],
)
def test_guessed_category(description, category):
    assert categorize(description, -1_000) == category


def test_only_money_in_is_income():
    assert categorize("SMITH CO PAYROLL", 1_000) == "Income"
    assert categorize("SMITH CO PAYROLL", -1_000) == "Uncategorized"


def test_rules_use_known_categories():
    assert {category for category, _ in RULES} <= set(CATEGORIES)


def test_merchant_key_ignores_what_changes_between_purchases():
    assert merchant_key("1234 SQ *BLUE DOOR #12 ANYTOWN NJ") == "blue door anytown"
    assert merchant_key("9876 SQ *BLUE DOOR #34 ANYTOWN NJ") == "blue door anytown"
    assert merchant_key("CHECK 101") != merchant_key("CHECK 102")


def transactions(client, month="2026-11"):
    return client.get("/api/dashboard", params={"month": month}).json()["transactions"]


def test_chosen_category_is_remembered_for_the_merchant(client, upload):
    first = upload(card_pdf(2026, 11, 0, [(3, "BLUE DOOR #12", -2_000), (9, "BLUE DOOR #34", -500)]))
    chosen = transactions(client)[0]
    assert chosen["category"] == "Uncategorized"

    response = client.put(f"/api/transactions/{chosen['id']}/category", json={"category": "Pets"})
    assert response.json() == {"transactions_changed": 2}
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["categories"] == [{"category": "Pets", "spending_cents": 2_500}]

    upload(card_pdf(2026, 12, 2_500, [(4, "BLUE DOOR #56", -700)]))
    client.post(f"/api/statements/{first.json()['id']}/parse")
    assert {t["category"] for t in transactions(client) + transactions(client, "2026-12")} == {"Pets"}


def test_transfers_between_own_accounts_are_not_spending(client, upload):
    upload(checking_pdf(2026, 11, 90_000, [(3, "TRANSFER TO SAVINGS", -50_000), (4, "RENT", -10_000)]))
    assert client.get("/api/dashboard").json()["totals"]["spending_cents"] == 10_000


def test_invalid_choices_are_refused(client, upload):
    upload(card_pdf(2026, 11, 0, [(3, "BLUE DOOR", -2_000)]))
    [item] = transactions(client)
    path = f"/api/transactions/{item['id']}/category"
    assert client.put(path, json={"category": "Nonsense"}).status_code == 422
    assert client.put("/api/transactions/999/category", json={"category": "Pets"}).status_code == 404
