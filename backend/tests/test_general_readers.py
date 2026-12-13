"""Varied made-up layouts, each using conventions that real statements use."""

from datetime import date

import pytest

from app.demo import draw_pdf
from app.parsers.base import StatementDocument
from app.parsers.registry import find_parser
from app.parsers.text import find_period
from app.services.pdf import read_document

BANK_HEADER = """
First Valley Credit Union            Checking account number: 0001234 5678
Statement period: November 1, 2026 through November 30, 2026
Beginning balance on November 1, 2026   $1,000.00
Ending balance on November 30, 2026     $1,250.00
"""
CARD_HEADER = """
Capital One    Account ending in 9876
Nov 05, 2026 - Dec 04, 2026
Previous Balance     $200.00
New Balance          $75.50
Minimum Payment      $25.00
Credit Limit         $5,000.00
"""


def read(text):
    document = StatementDocument.from_text(text)
    [statement] = find_parser(document).parse(document)
    rows = [(f"{t.date:%m-%d}", t.description, t.amount_cents) for t in statement.transactions]
    return statement, rows


def test_bank_sections_with_unsigned_amounts():
    statement, rows = read(BANK_HEADER + """
Deposits and other credits
11/14   ACME PAYROLL          500.00
Total deposits                500.00
Withdrawals and other debits
11/03   CITY ELECTRIC         100.00
11/20   ATM WITHDRAWAL         50.00
Total withdrawals             150.00
Checks paid
1024  11/06  60.00    1025*  11/09  40.00
Daily ending balance
11/03  900.00   11/14  1,400.00   11/20  1,250.00
""")
    assert rows == [
        ("11-14", "ACME PAYROLL", 50000),
        ("11-03", "CITY ELECTRIC", -10000),
        ("11-20", "ATM WITHDRAWAL", -5000),
        ("11-06", "Check 1024", -6000),
        ("11-09", "Check 1025", -4000),
    ]
    assert statement.balance_difference_cents == 0
    assert statement.warnings == []
    assert statement.institution == "First Valley Credit Union"
    assert statement.account_last4 == "5678"


def test_bank_single_signed_column():
    statement, rows = read(BANK_HEADER + """
Date    Description           Amount    Balance
11/01   Beginning balance             1,000.00
11/03   CITY ELECTRIC        -100.00    900.00
11/04   PHONE BILL            50.00-    850.00
11/05   WATER BILL           (50.00)    800.00
11/14   ACME PAYROLL          450.00  1,250.00
""")
    assert [cents for _, _, cents in rows] == [-10000, -5000, -5000, 45000]
    assert statement.balance_difference_cents == 0


def test_bank_unsigned_column_is_resolved_by_the_running_balance():
    statement, rows = read(BANK_HEADER + """
Date    Description           Amount    Balance
11/03   CITY ELECTRIC         200.00    800.00
11/14   ACME PAYROLL          450.00  1,250.00
""")
    assert [cents for _, _, cents in rows] == [-20000, 45000]
    assert statement.balance_difference_cents == 0


def test_bank_separate_columns_in_a_small_print_pdf():
    table = [
        ("11/03", "CORNER GROCERY #12 SPRINGFIELD", "", "200.00", "800.00"),
        ("11/14", "ACME PAYROLL", "450.00", "", "1,250.00"),
    ]
    content = draw_pdf(
        [[(15, line)] for line in BANK_HEADER.strip().splitlines()]
        + [[(15, "Date"), (30, "Description"), (-120, "Credits"), (-150, "Debits"), (-180, "Balance")]]
        + [
            [(15, day), (30, text), (-120, credit), (-150, debit), (-180, balance)]
            for day, text, credit, debit, balance in table
        ],
        font_size=6,
    )
    document = read_document(content)
    [statement] = find_parser(document).parse(document)

    assert [(t.description, t.amount_cents) for t in statement.transactions] == [
        ("CORNER GROCERY #12 SPRINGFIELD", -20000), ("ACME PAYROLL", 45000),
    ]
    assert statement.balance_difference_cents == 0


def test_descriptions_over_several_lines():
    _, rows = read(BANK_HEADER + """
Date    Description           Amount
11/03   CARD PURCHASE        -200.00
        CORNER GROCERY
        SPRINGFIELD
11/14   DIRECT DEPOSIT
        ACME PAYROLL          450.00
Page 1 of 2
""")
    assert rows == [
        ("11-03", "CARD PURCHASE CORNER GROCERY SPRINGFIELD", -20000),
        ("11-14", "DIRECT DEPOSIT ACME PAYROLL", 45000),
    ]


def test_card_sections_with_two_dates():
    statement, rows = read(CARD_HEADER + """
Trans Date   Post Date   Description              Amount
Payments, Credits and Adjustments
Nov 20       Nov 21      PAYMENT THANK YOU        - $200.00
Transactions
Nov 6        Nov 7       CORNER GROCERY           $60.25
Dec 1        Dec 2       NOODLE RESTAURANT        $15.25
""")
    assert rows == [
        ("11-20", "PAYMENT THANK YOU", 20000),
        ("11-06", "CORNER GROCERY", -6025),
        ("12-01", "NOODLE RESTAURANT", -1525),
    ]
    assert statement.balance_difference_cents == 0
    assert (statement.institution, statement.account_last4) == ("Capital One", "9876")


@pytest.mark.parametrize(
    ("payment", "purchase"),
    [("200.00 CR", "75.50"), ("200.00-", "75.50"), ("200.00", "-75.50")],
    ids=["credit suffix", "trailing minus", "purchases negative"],
)
def test_card_sign_conventions(payment, purchase):
    statement, rows = read(CARD_HEADER + f"""
11/20   PAYMENT THANK YOU     {payment}
11/22   CORNER GROCERY        {purchase}
""")
    assert [cents for _, _, cents in rows] == [20000, -7550]
    assert statement.balance_difference_cents == 0


def test_january_statement_puts_december_in_the_previous_year():
    _, rows = read("""
Checking account number 12345678
12/15/26 - 01/14/27
Beginning balance  0.00
Ending balance   -30.00
12/20   CITY FUEL    -10.00
01/03   CITY FUEL    -20.00
""")
    document = StatementDocument.from_text("12/15/26 - 01/14/27")
    assert find_period(document.text) == (date(2026, 12, 15), date(2027, 1, 14))
    assert [day for day, _, _ in rows] == ["12-20", "01-03"]


def test_summary_with_values_below_the_labels():
    statement, _ = read("""
Savings account number 12345678
Period 2026-11-01 to 2026-11-30
Beginning balance    Deposits    Withdrawals    Ending balance
$100.00              $50.00      $0.00          $150.00
Deposits
11/05   TRANSFER FROM CHECKING    50.00
""")
    assert statement.opening_balance_cents == 10000
    assert statement.balance_difference_cents == 0


def test_statement_without_balances_is_flagged():
    statement, rows = read("""
Savings withdrawals and deposits
Account number 12345678
11/01/2026 to 11/30/2026
11/05   INTEREST    1.50
""")
    assert len(rows) == 1
    assert "could not be checked" in statement.warnings[0]


def test_dash_in_description_is_not_a_sign():
    _, rows = read(BANK_HEADER + "\n11/05   DEPOSIT -        250.00")
    assert rows == [("11-05", "DEPOSIT", 25000)]


def test_card_with_unchanged_balance_uses_payments_to_decide_the_signs():
    _, rows = read("""
Account ending in 9876     Nov 05, 2026 - Dec 04, 2026
Previous Balance $60.00    New Balance $60.00    Credit Limit $500.00
11/20   PAYMENT THANK YOU      60.00
11/22   CORNER GROCERY        -60.00
""")
    assert [cents for _, _, cents in rows] == [6000, -6000]


def test_unclear_kind_of_statement_is_flagged():
    statement, _ = read("""
Account ending in 9876     Nov 05, 2026 - Dec 04, 2026
Opening balance $0.00      Closing balance -$60.00
Savings    Available credit
11/22   CORNER GROCERY        -60.00
""")
    assert "unclear" in statement.warnings[0]


def test_period_from_the_date_at_the_top():
    _, rows = read("""
Everyday Checking     November 30, 2026
Account number 12345678
Beginning balance on 11/1     $100.00
Ending balance on 11/30        $80.00
11/9     ATM WITHDRAWAL        -20.00
""")
    assert rows == [("11-09", "ATM WITHDRAWAL", -2000)]


def test_bank_table_with_check_numbers_and_end_of_day_balances():
    statement, rows = read("""
Everyday Checking     November 30, 2026     Account number: 1234567890
Beginning balance on 11/1                 $1,000.00
Deposits/Additions                           500.00
Withdrawals/Subtractions                   - 180.00
Ending balance on 11/30                   $1,320.00
           Check                                          Deposits/     Withdrawals/     Ending daily
Date       Number    Description                         Additions     Subtractions          balance
11/3                 Purchase authorized on 11/02 Corner                      60.00           940.00
                     Grocery Springfield IL
11/9                 ATM Withdrawal                                           20.00
11/9       1024      Check                                                   100.00           820.00
11/14                Acme Payroll                           500.00                          1,320.00
""")
    assert [cents for _, _, cents in rows] == [-6000, -2000, -10000, 50000]
    assert rows[0][1] == "Purchase authorized on 11/02 Corner Grocery Springfield IL"
    assert statement.balance_difference_cents == 0


def test_stacked_summary_headings_with_no_activity():
    statement, rows = read("""
Virtual Wallet Spend Statement     For the period 10/27/2026 to 11/23/2026
Checking account number: XX-XXXX-1234
Balance Summary
         Beginning     Deposits and      Checks and other     Ending
           balance  other additions            deductions    balance
            250.00              .00                   .00     250.00
""")
    assert rows == []
    assert (statement.opening_balance_cents, statement.balance_difference_cents) == (25000, 0)
    assert statement.warnings == []


def test_amount_printed_before_the_description():
    statement, rows = read(BANK_HEADER + """
Deposits and Other Additions
Date     Amount      Description
11/14    450.00      Direct Deposit - Payroll Acme
Checks and Other Deductions
Date     Amount      Description
11/03    200.00      City Electric
""")
    assert rows == [
        ("11-14", "Direct Deposit - Payroll Acme", 45000), ("11-03", "City Electric", -20000),
    ]
    assert statement.balance_difference_cents == 0
