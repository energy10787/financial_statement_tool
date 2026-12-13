"""Made-up statements with the layouts of the institutions that have their own parser."""

from app.models import AccountType, AssetKind
from app.parsers.base import StatementDocument
from app.parsers.registry import find_parser
from app.services.pdf import read_document
from fpdf import FPDF

FIDELITY_COVER = """
                                   INVESTMENT REPORT
                                   November 1, 2026 - November 30, 2026
Your Portfolio Value:              $9,000.00
Monthly reports are summarized in your Year-End Investment Report.
Brokerage services provided by Fidelity Brokerage Services LLC
\f
Accounts Included in This Report
4    FIDELITY ACCOUNT - INDIVIDUAL                      X11-111111    $5,000.00   $5,100.00
9    FIDELITY CASH MANAGEMENT ACCOUNT - INDIVIDUAL      X22-222222    $4,000.00   $3,900.00
"""
FIDELITY_BROKERAGE = """\f
                                   November 1, 2026 - November 30, 2026
                                   Account # X11-111111
Account Summary
                                     This Period      Year-to-Date
Beginning Account Value              $100.00          $50.00
Additions                            30.00            70.00
  Deposits                           30.00            70.00
Subtractions                         -                -8.00
Transfers Between Fidelity Accounts  -                10.00
Change in Investment Value *         {gain}           -5.00          Stocks $77 66%
Ending Account Value                 $117.00          $117.00
Holdings
Core Account
Description               Beginning Market Value   Quantity   Price Per Unit   Ending Market Value   Total Cost Basis   Unrealized Gain/Loss
FIDELITY MONEY MARKET     $68.00                   40.000     $1.0000          $40.00                not applicable     not applicable
(SPAXX)
Stocks
Description               Beginning Market Value   Quantity   Price Per Unit   Ending Market Value   Total Cost Basis   Unrealized Gain/Loss
ACME INC COMMON           unavailable              1.100      $70.0000         $77.00                $65.00             $12.00
STOCK (ACME)
Total Holdings                                                                 {holdings}                $65.00             $12.00
Activity
Securities Bought & Sold
Settlement                    Symbol/
Date    Security Name         CUSIP       Description         Quantity   Price       Cost   Amount
11/03   ACME INC              00000A101   You Bought          1.000      $60.00000   -      -$60.00
Total Securities Bought                                                              -      -$60.00
Net Securities Bought & Sold                                                         -      -$60.00
Dividends, Interest & Other Income
Date    Security Name         CUSIP       Description         Quantity   Price       Amount
11/05   ACME INC              00000A101   Reinvestment        0.100      $50.00000   -$5.00
        TRADE DATE 11-04-26
11/05   ACME INC              00000A101   Dividend Received   -          -           5.00
11/28   FIDELITY MONEY        00000B202   Dividend Received   -          -           2.00
        MARKET
Total Dividends, Interest & Other Income                                             $2.00
Deposits
Date    Reference    Description                                                     Amount
11/10                Deposit Card Rewards Redemption                                 $30.00
Total Deposits                                                                       $30.00
Core Fund Activity
Date    Type    Transaction   Description               Quantity   Price     Amount    Balance
11/03   CASH    You Sold      FIDELITY MONEY MARKET     -60.000    $1.0000   -$60.00   $40.00
Total Core Fund Activity                                                     {core}
Trades Pending Settlement
Trade   Settlement
Date    Date    Security Name   CUSIP      Description   Quantity   Price       Amount
11/30   12/01   ACME INC        00000A101  Bought        1.0000     $70.00000   -$70.00
Total Trades Pending Settlement                                                 -$70.00
"""
FIDELITY_CASH = """\f
                                   November 1, 2026 - November 30, 2026
                                   Account # X22-222222
Activity
Deposits
Date    Reference    Description                          Amount
11/13                Deposit Acme Payroll                 $500.00
Total Deposits                                            $500.00
Withdrawals
Date    Reference    Description                          Amount
11/20                DEBIT CITY ELECTRIC                  -$80.00
Total Withdrawals                                         -$80.00
Core Fund Activity
Total Core Fund Activity                                  $400.00
\f
                                   Account # X22-222222
Debit Card Summary          Debit Card Activity
Beginning Balance  $0.00    Trans. Date  Post Date   Reference/Description    Amount
Total Purchases   -20.00    11/08        11/09       NOODLE RESTAURANT        -$20.00
Ending Balance     $0.00    Total Debit Card Activity                         -$20.00
"""
VANGUARD = """
November 30, 2026, monthly transaction statement
Brokerage assets are held by Vanguard Brokerage Services
Account overview                                     $118.50
Activity summary for statement period
Value on October 31, 2026                            $1.00
Deposits and withdrawals*                            100.00         November short-term    -
Change in value**                                    -1.50
Dividends, interest, and capital gains               19.00
Value on November 30, 2026                           $118.50
Balances and holdings for Vanguard Brokerage Account-XXXX3333
Sweep program
Name                         Quantity    Price     Balance on 10/31    Balance on 11/30
VANGUARD FEDERAL MONEY       8.0000      $1.00     $1.00               $8.00
Total Sweep Balance                                                     $1.00      {closing}
Mutual funds
Symbol   Name         Unrealized gain   Total cost   Quantity   Price      Balance on 10/31   Balance on 11/30
ACMEX    ACME INDEX   $8.50             $102.00      1.1050     $100.0000  -                  $110.50
         ADMIRAL
Account activity for Vanguard Brokerage Account-XXXX3333
Completed transactions
Settlement Trade                                                                           Commissions
date       date    Symbol   Name                  Transaction type   Account type   Quantity   Price      & fees   Amount
11/02      11/02   -        ACH DIRECT DEPOSIT    Funds Received     -              -          -          -        100.00
                            EXAMPLE BANK
11/03      11/02   ACMEX    ACME INDEX            Buy                Cash           1.0000     $100.0000  $0.00    -$100.00
11/20      11/19   ACMEX    ACME INDEX            Dividend           -              -          -          -        12.00
11/20      11/19   ACMEX    ACME INDEX            Reinvestment       Cash           0.1200     100.0000   -        -12.00
11/24      11/24   BETAX    BETA INDEX            L-T capital gain   -              -          -          -        7.00
Unsettled activity (these are unsettled transactions)
date       date    Symbol   Name                  Transaction type   Account type   Quantity   Price      & fees   Amount
12/01      11/30   ACMEX    ACME INDEX            Buy                Cash           1.0000     $50.0000   $0.00    -$50.00
"""


def read(text):
    document = StatementDocument.from_text(text)
    return find_parser(document).parse(document)


def brokerage_page(core="-$28.00", holdings="$117.00", gain="-13.00"):
    return FIDELITY_BROKERAGE.format(core=core, holdings=holdings, gain=gain)


def rows(statement):
    return [(f"{t.date:%m-%d}", t.description, t.amount_cents) for t in statement.transactions]


def test_fidelity_pdf_with_two_accounts():
    brokerage, cash = read(
        FIDELITY_COVER + brokerage_page() + FIDELITY_CASH
    )

    assert (brokerage.account_last4, brokerage.account_type) == ("1111", AccountType.INVESTMENT)
    assert rows(brokerage) == [
        ("11-10", "Deposit Card Rewards Redemption", 3000),
        ("11-28", "FIDELITY MONEY Dividend Received", 200),
    ]
    assert brokerage.warnings == []

    assert (cash.account_last4, cash.account_type) == ("2222", AccountType.CHECKING)
    assert rows(cash) == [
        ("11-13", "Deposit Acme Payroll", 50000),
        ("11-20", "DEBIT CITY ELECTRIC", -8000),
        ("11-08", "NOODLE RESTAURANT", -2000),
    ]
    assert cash.warnings == []


def test_fidelity_activity_that_does_not_match_the_core_fund_is_flagged():
    [brokerage] = read(FIDELITY_COVER + brokerage_page(core="-$38.00"))
    assert brokerage.warnings == ["The activity of account 1111 is off from its core fund by $10.00."]


def test_fidelity_year_end_report_has_no_transactions():
    [statement] = read("""
2025 YEAR-END INVESTMENT REPORT
January 1, 2025 - December 31, 2025
Account # X11-111111
Brokerage services provided by Fidelity Brokerage Services LLC
""")
    assert statement.transactions == []
    assert statement.warnings == []
    assert "year-end summary" in statement.notes[0]


def test_vanguard_imports_transfers_and_income_but_not_trades():
    [statement] = read(VANGUARD.format(closing="$8.00"))

    assert statement.account_last4 == "3333"
    assert rows(statement) == [
        ("11-02", "Funds Received ACH DIRECT DEPOSIT EXAMPLE BANK", 10000),
        ("11-24", "BETA INDEX L-T capital gain", 700),
    ]
    assert [t.category for t in statement.transactions] == ["Transfer", "Income"]
    assert statement.warnings == []


def test_vanguard_total_that_does_not_match_is_flagged():
    [statement] = read(VANGUARD.format(closing="$9.00"))
    assert "$1.00" in statement.warnings[0]


def held(statement):
    return [
        (h.kind, h.symbol, h.name, h.quantity, h.value_cents, h.cost_cents)
        for h in statement.holdings
    ]


def traded(statement):
    return [
        (f"{t.date:%m-%d}", t.action, t.symbol, t.quantity, t.amount_cents)
        for t in statement.trades
    ]


def test_fidelity_holdings_and_trades():
    [brokerage] = read(FIDELITY_COVER + brokerage_page())

    assert held(brokerage) == [
        (AssetKind.CASH, "SPAXX", "FIDELITY MONEY MARKET", 40, 4000, None),
        (AssetKind.STOCK, "ACME", "ACME INC COMMON STOCK", 1.1, 7700, 6500),
    ]
    # The pending purchase is not a trade until it settles.
    assert traded(brokerage) == [
        ("11-03", "Buy", "ACME", 1, -6000), ("11-05", "Reinvest", "ACME", 0.1, -500),
    ]


def test_fidelity_holdings_that_do_not_match_the_total_are_flagged():
    [brokerage] = read(FIDELITY_COVER + brokerage_page(holdings="$200.00"))
    assert brokerage.warnings == ["The holdings do not add up to the printed total."]


def test_vanguard_holdings_and_trades():
    [statement] = read(VANGUARD.format(closing="$8.00"))

    assert held(statement) == [
        (AssetKind.CASH, None, "VANGUARD FEDERAL MONEY", 8, 800, None),
        (AssetKind.FUND, "ACMEX", "ACME INDEX ADMIRAL", 1.105, 11050, 10200),
    ]
    assert traded(statement) == [
        ("11-03", "Buy", "ACMEX", 1, -10000), ("11-20", "Reinvest", "ACMEX", 0.12, -1200),
    ]


def gains(statement):
    return [
        (str(p.start), str(p.end), p.opening_cents, p.added_cents, p.gain_cents, p.closing_cents)
        for p in statement.performance
    ]


def test_fidelity_gain_for_the_month_and_the_year():
    [brokerage] = read(FIDELITY_COVER + brokerage_page())
    assert gains(brokerage) == [
        ("2026-11-01", "2026-11-30", 10000, 3000, -1300, 11700),
        ("2026-01-01", "2026-11-30", 5000, 7200, -500, 11700),
    ]


def test_fidelity_summary_that_does_not_add_up_is_flagged():
    [brokerage] = read(FIDELITY_COVER + brokerage_page(gain="-14.00"))
    assert brokerage.performance == []
    assert "does not add up" in brokerage.warnings[0]


def test_fidelity_year_end_gain():
    [statement] = read("""
2025 YEAR-END INVESTMENT REPORT
January 1, 2025 - December 31, 2025
Account # X11-111111
Brokerage services provided by Fidelity Brokerage Services LLC
Beginning Account Value as of Jan 1, 2025     $50.00
Additions                                     20.00      66% Stocks
Change in Investment Value *                  5.00
Ending Account Value as of Dec 31, 2025       $75.00
""")
    assert gains(statement) == [("2025-01-01", "2025-12-31", 5000, 2000, 500, 7500)]


def test_vanguard_gain():
    [statement] = read(VANGUARD.format(closing="$8.00"))
    assert gains(statement) == [("2026-11-01", "2026-11-30", 100, 10000, 1750, 11850)]


def test_sideways_text_in_the_margin_is_ignored():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=9)
    pdf.text(15, 50, "11/03 CITY FUEL 45.00")
    with pdf.rotation(90, x=150, y=50):
        pdf.text(150, 50, "PRINT CODE 123")
    assert read_document(bytes(pdf.output())).text == "11/03 CITY FUEL 45.00"


def test_fidelity_sale():
    page = brokerage_page(core="$37.00").replace(
        "Total Securities Bought ",
        "11/04   ACME INC              00000A101   You Sold            -1.000     $65.00000   $60.00  $65.00\n"
        "Total Securities Bought ",
    ).replace(
        "Net Securities Bought & Sold                                                         -      -$60.00",
        "Net Securities Bought & Sold                                                         -      $5.00",
    )
    [brokerage] = read(FIDELITY_COVER + page)
    assert ("11-04", "Sell", "ACME", -1, 6500) in traded(brokerage)
    assert brokerage.warnings == []


def test_fidelity_shares_moved_from_another_account_are_not_money():
    page = brokerage_page(core="$72.00").replace(
        "Core Fund Activity\n",
        """Exchanges In
Date    Security Name   CUSIP       Description                                       Amount
11/12                   Transferred From X22-222222                                   $100.00
Total Exchanges In                                                                    $100.00
Transfers Between Fidelity Accounts
Settlement              Symbol/     Transaction
Date    Security Name   CUSIP       Description        Quantity   Price       Cost    Amount
11/12   ACME INC        00000A101   Transferred From   3.000      $70.0000    -       -
        VALUE OF TRANSACTION $210.00
Total Transfers Between Fidelity Accounts                                             -
Core Fund Activity
""",
        1,
    )
    [brokerage] = read(FIDELITY_COVER + page)

    assert brokerage.warnings == []
    assert ("11-12", "Transfer in", "ACME", 3, 0) in traded(brokerage)
    moved = [(t.amount_cents, t.category) for t in brokerage.transactions if t.date.day == 12]
    assert moved == [(10000, "Transfer")]
