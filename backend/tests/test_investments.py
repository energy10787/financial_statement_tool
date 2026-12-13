from dataclasses import replace
from datetime import date

import pytest

from app.demo import checking_pdf
from app.models import AccountType, AssetKind
from app.parsers.base import ParsedHolding, ParsedPerformance, ParsedTrade
from app.parsers.general import GeneralBankParser


@pytest.fixture
def upload_investments(upload, monkeypatch):
    """Upload a PDF that is read as an investment statement with the given holdings."""
    original = GeneralBankParser.parse

    def _upload(month, last4, holdings, trades=(), performance=()):
        def parse(self, document):
            [statement] = original(self, document)
            return [
                replace(
                    statement, account_type=AccountType.INVESTMENT, account_last4=last4,
                    transactions=[], opening_balance_cents=None, closing_balance_cents=None,
                    holdings=holdings, trades=list(trades), performance=list(performance),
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


def month_gain(month, opening, added, gain):
    start = date(2026, month, 1)
    return ParsedPerformance(
        start, start.replace(day=28), opening, added, gain, opening + added + gain
    )


def gains(client):
    """The gain of each account, for each month and for the year through that month."""
    return {
        period["month"]: [
            {item["account_id"]: item["gain_cents"] for item in period[view]}
            for view in ("in_month", "year_to_date")
        ]
        for period in client.get("/api/investments").json()["gains"]
    }


def test_printed_year_to_date_is_used_until_a_newer_statement(client, upload_investments):
    year = ParsedPerformance(date(2026, 1, 1), date(2026, 9, 28), 100, 500, 900, 1_500)
    [first] = upload_investments(
        9, "1001", [stock(1_500)], performance=[month_gain(9, 1_000, 0, 500), year]
    )["account_ids"]
    [second] = upload_investments(
        10, "2002", [stock(900)], performance=[month_gain(10, 1_000, 0, -100)]
    )["account_ids"]

    # The second account has no figures for the months before October.
    assert gains(client) == {
        "2026-10": [{second: -100}, {first: 900}],
        "2026-09": [{first: 500}, {first: 900}],
    }


def test_year_to_date_is_added_up_only_without_missing_months(client, upload_investments):
    [account] = upload_investments(
        1, "1001", [stock(1_100)], performance=[month_gain(1, 1_000, 0, 100)]
    )["account_ids"]
    upload_investments(2, "1001", [stock(1_350)], performance=[month_gain(2, 1_100, 200, 50)])
    upload_investments(4, "1001", [stock(1_400)], performance=[month_gain(4, 1_390, 0, 10)])

    by_month = gains(client)
    assert by_month["2026-02"] == [{account: 50}, {account: 150}]
    assert by_month["2026-04"] == [{account: 10}, {account: 150}]  # through February
    newest = client.get("/api/investments").json()["gains"][0]["year_to_date"][0]
    assert (newest["start"], newest["end"]) == ("2026-01-01", "2026-02-28")
    assert (newest["opening_cents"], newest["added_cents"]) == (1_000, 200)
