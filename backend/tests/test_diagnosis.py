"""Finding out why an unfamiliar statement was read wrong."""

from app.demo import draw_pdf
from app.services.diagnosis import mask
from tests.test_general_readers import BANK_HEADER, CARD_HEADER, read


def totals(statement):
    return [(t.label, t.printed_cents, t.read_cents) for t in statement.totals]


def test_unreadable_row_is_explained_by_the_section_total():
    statement, _ = read(BANK_HEADER + """
Deposits and other credits
11/14   ACME PAYROLL          500.00
Total deposits                500.00
Withdrawals and other debits
11/03   CITY ELECTRIC         100.00
11.20.2026   ATM WITHDRAWAL   150.00
Total withdrawals             250.00
""")
    assert totals(statement) == [
        ("Total deposits", 50000, 50000), ("Total withdrawals", 25000, 10000),
    ]
    assert [line.text for line in statement.skipped_lines] == ["11.20.2026 ATM WITHDRAWAL 150.00"]
    assert statement.warnings == [
        '"Total withdrawals" is printed as $250.00, but the transactions found for it add up '
        "to $100.00.",
        "1 line looks like a transaction, but could not be read.",
    ]


def test_summary_between_the_balances_is_used_without_section_totals():
    statement, _ = read("""
First Valley Credit Union            Checking account number: 0001234 5678
Statement period: November 1, 2026 through November 30, 2026
Beginning balance       $1,000.00
Deposits and other credits  500.00
Checks paid                 100.00
Withdrawals                 150.00
Ending balance          $1,250.00
Date    Description           Amount
11/14   ACME PAYROLL          500.00
11/03   CITY ELECTRIC        -150.00
""")
    assert totals(statement) == [("Money in", 50000, 50000), ("Money out", 25000, 15000)]


def test_summary_that_does_not_explain_the_balances_is_not_used():
    statement, _ = read(CARD_HEADER.replace("New Balance", "Purchases   $10.00\nNew Balance") + """
11/06   CORNER GROCERY           $60.25
""")
    assert statement.totals == []


def test_totals_of_something_else_are_ignored():
    statement, _ = read(BANK_HEADER + """
Withdrawals and other debits
11/03   CITY ELECTRIC         100.00
Total fees charged in 2026     75.00
Total fees year to date        75.00
Total withdrawals             100.00
""")
    assert totals(statement) == [("Total withdrawals", 10000, 10000)]


def test_nothing_is_flagged_if_the_balances_add_up():
    # Refunds can be counted as a negative purchase, so the total can differ.
    statement, _ = read(BANK_HEADER + """
Deposits
11/14   ACME PAYROLL          250.00
Total deposits                275.00
""")
    assert statement.balance_difference_cents == 0
    assert statement.warnings == []


def test_notices_and_daily_balances_are_not_skipped_rows():
    statement, _ = read(BANK_HEADER + """
Your payment of $45.00 was made from your account on 11/03/2026. Thanks
Payment due date 12/20/2026     25.00
Daily ending balance
11/03  900.00   11/14  1,400.00
""")
    assert statement.skipped_lines == []


def test_mask_keeps_only_common_words():
    assert mask("May 14, 2026 Deposit from Ana May -$1,234.56") == (
        "May 99, 9999 Deposit from Xxx Xxx -$9,999.99"
    )
    assert mask("Total fees: ana.b@example.com ٣ É") == "Total fees: xxx.x@xxxxxxx.xxx 9 X"


def upload_text(upload, text):
    return upload(draw_pdf([[(15, line)] for line in text.strip().splitlines()])).json()


def test_diagnosis_and_report(client, upload):
    statement = upload_text(upload, BANK_HEADER + """
11/03   CITY ELECTRIC        -100.00
11.20.2026   SECRET SHOP   150.00
""")
    assert statement["status"] == "needs_review"
    url = f"/api/statements/{statement['id']}"
    diagnosis = client.get(f"{url}/diagnosis").json()
    assert diagnosis["skipped_lines"] == [{"page": 1, "text": "11.20.2026 SECRET SHOP 150.00"}]
    assert (diagnosis["opening_balance_cents"], diagnosis["transaction_count"]) == (100000, 1)

    response = client.get(f"{url}/report")
    assert "attachment" in response.headers["content-disposition"]
    report = response.text
    assert report == diagnosis["report"]
    assert "Transactions found: 1" in report
    [skipped] = [line for line in report.splitlines() if line.startswith("!")]
    assert "99.99.9999" in skipped and "XXXXXX" in skipped
    for secret in ("SECRET", "ELECTRIC", "Valley", "5678", "150.00"):
        assert secret not in report


def test_report_for_a_layout_nothing_recognizes(client, upload):
    statement = upload_text(upload, "Hello Ana\n11/03 SHOP 45.00")
    assert statement["status"] == "unsupported"
    report = client.get(f"/api/statements/{statement['id']}/report").text
    assert "Reader: none matched" in report
    assert "Ana" not in report


def test_no_report_without_text(client, upload):
    statement = upload(b"%PDF-broken").json()
    url = f"/api/statements/{statement['id']}"
    assert client.get(f"{url}/diagnosis").json()["report"] is None
    assert client.get(f"{url}/report").status_code == 404
