import pytest

from app.demo import card_pdf, checking_pdf

CARD = card_pdf(2026, 11, 0, [(3, "CORNER GROCERY", -5_000), (20, "PAYMENT THANK YOU", 5_000)])


def november(client):
    dashboard = client.get("/api/dashboard", params={"month": "2026-11"}).json()
    categories = {t["description"]: t["category"] for t in dashboard["transactions"]}
    return dashboard["totals"]["spending_cents"], categories


@pytest.mark.parametrize("card_first", [True, False])
def test_payment_is_matched_to_the_card_by_amount_and_date(client, upload, card_first):
    checking = checking_pdf(2026, 11, 10_000, [(18, "DEBIT WEB PYMT 123", -5_000)])
    for content in (CARD, checking) if card_first else (checking, CARD):
        upload(content)

    spending, categories = november(client)
    assert spending == 5_000  # the groceries, once
    assert categories["DEBIT WEB PYMT 123"] == "Card payment"
    assert categories["PAYMENT THANK YOU"] == "Card payment"


def test_payment_to_a_card_without_a_statement_is_recognized_by_name(client, upload):
    upload(checking_pdf(2026, 11, 10_000, [(2, "DEBIT CHASE CREDIT C AUTOPAY", -5_000)]))
    assert november(client)[0] == 0


def test_other_spending_still_counts(client, upload):
    items = [
        (18, "CITY ELECTRIC AUTOPAY", -4_000),  # a payment, but not to a card
        (28, "FURNITURE SHOP", -5_000),  # the card payment's amount, but too late
        (29, "CHASE AUTO LOAN PAYMENT", -1_000),
    ]
    upload(CARD)
    upload(checking_pdf(2026, 11, 20_000, items))
    assert november(client)[0] == 5_000 + 4_000 + 5_000 + 1_000
