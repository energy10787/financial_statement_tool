from dataclasses import replace
from datetime import date

import pytest

from app.demo import checking_pdf
from app.models import AccountType, AssetKind
from app.parsers.base import ParsedHolding, ParsedTrade
from app.parsers.general import GeneralBankParser


@pytest.fixture
def upload_investments(upload, monkeypatch):
    """Upload a PDF that is read as an investment statement with the given holdings."""
    original = GeneralBankParser.parse

    def _upload(month, last4, holdings, trades=()):
        def parse(self, document):
            [statement] = original(self, document)
            return [
                replace(
                    statement, account_type=AccountType.INVESTMENT, account_last4=last4,
                    transactions=[], opening_balance_cents=None, closing_balance_cents=None,
                    holdings=holdings, trades=list(trades),
                )
            ]

        monkeypatch.setattr(GeneralBankParser, "parse", parse)
        return upload(checking_pdf(2026, month, 0, [(1, f"ACCOUNT {last4}", 100 + len(holdings))])).json()

    return _upload


def stock(value_cents, cost_cents=None):
    return ParsedHolding(AssetKind.STOCK, "ACME INC", "ACME", 2, 50, value_cents, cost_cents)


def test_latest_holdings_count_whatever_the_upload_order(client, upload_investments):
    upload_investments(11, "1001", [stock(12_000, 9_000)])
    upload_investments(10, "1001", [stock(10_000, 9_000), stock(5_000)])
    upload_investments(10, "2002", [stock(7_000)])

    result = client.get("/api/investments").json()
    assert [(a["as_of"], a["value_cents"]) for a in result["accounts"]] == [
        ("2026-11-28", 12_000), ("2026-10-28", 7_000),
    ]
    assert result["value_cents"] == 19_000
    # The second account's cost is unknown, so it must not look like a gain.
    assert (result["cost_cents"], result["gain_cents"]) == (9_000, 3_000)


def test_filter_by_account(client, upload_investments):
    trade = ParsedTrade(date(2026, 11, 3), "Buy", "ACME INC", "ACME", 2, 50, -10_000)
    upload_investments(11, "1001", [stock(12_000)], [trade])
    [other] = upload_investments(11, "2002", [stock(7_000)])["account_ids"]

    result = client.get("/api/investments", params={"account_id": other}).json()
    assert (result["value_cents"], result["trades"]) == (7_000, [])
    assert len(result["accounts"]) == 2
    everything = client.get("/api/investments").json()
    assert [t["amount_cents"] for t in everything["trades"]] == [-10_000]


def test_trades_are_not_spending_and_are_deleted_with_the_statement(client, upload_investments):
    trade = ParsedTrade(date(2026, 11, 3), "Buy", "ACME INC", "ACME", 2, 50, -10_000)
    statement = upload_investments(11, "1001", [stock(12_000)], [trade])

    assert client.get("/api/dashboard").json()["transactions"] == []
    client.delete(f"/api/statements/{statement['id']}")
    result = client.get("/api/investments").json()
    assert (result["holdings"], result["trades"]) == ([], [])
    assert client.get("/api/accounts").json() == []


def test_balance_history(client, upload_investments):
    upload_investments(11, "1001", [stock(12_000), stock(1_000)])
    upload_investments(10, "2002", [stock(7_000)])
    upload_investments(9, "1001", [stock(10_000)])

    result = client.get("/api/investments").json()
    first, second = [str(account["account_id"]) for account in result["accounts"]]
    assert result["history"] == [
        # The second account is still unknown, so there is no total yet.
        {"date": "2026-09-28", "balances": {first: 10_000}, "total_cents": None,
         "older_account_ids": []},
        {"date": "2026-10-28", "balances": {second: 7_000}, "total_cents": 17_000,
         "older_account_ids": [int(first)]},
        {"date": "2026-11-28", "balances": {first: 13_000}, "total_cents": 20_000,
         "older_account_ids": [int(second)]},
    ]
    assert result["history"][-1]["total_cents"] == result["value_cents"]


def test_two_statements_that_end_on_the_same_day_count_once(client, upload_investments):
    upload_investments(11, "1001", [stock(12_000)])
    upload_investments(11, "1001", [stock(12_000), stock(500)])
    [point] = client.get("/api/investments").json()["history"]
    assert point["total_cents"] == 12_500
