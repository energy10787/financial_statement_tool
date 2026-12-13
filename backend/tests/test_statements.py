from dataclasses import replace

from app.demo import card_pdf, checking_pdf, draw_pdf
from app.parsers.general import GeneralBankParser

ITEMS = [(1, "RENT", -100_000), (15, "ACME PAYROLL", 300_000)]


def test_upload_parses_statement(client, upload):
    response = upload(checking_pdf(2026, 11, 50_000, ITEMS))

    assert response.status_code == 201
    assert response.json()["status"] == "parsed"
    assert response.json()["period_start"] == "2026-11-01"
    [account] = client.get("/api/accounts").json()
    assert (account["institution"], account["last4"]) == ("Example Bank", "1001")
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["totals"] == {
        "month": "2026-11", "income_cents": 300_000, "spending_cents": 100_000,
    }
    assert dashboard["categories"] == [{"category": "Housing", "spending_cents": 100_000}]


def test_card_purchases_are_stored_as_money_out(client, upload):
    upload(card_pdf(2026, 11, 0, [(3, "CORNER GROCERY", -2_500)]))

    [transaction] = client.get("/api/dashboard").json()["transactions"]
    assert transaction["amount_cents"] == -2_500


def test_months_of_one_account_share_the_account(client, upload):
    upload(checking_pdf(2026, 10, 0, ITEMS))
    upload(checking_pdf(2026, 11, 0, ITEMS))

    assert len(client.get("/api/accounts").json()) == 1
    dashboard = client.get("/api/dashboard", params={"month": "2026-10"}).json()
    assert dashboard["available_months"] == ["2026-11", "2026-10"]
    assert {t["date"][:7] for t in dashboard["transactions"]} == {"2026-10"}


def test_deleting_one_statement_keeps_an_account_that_has_others(client, upload):
    first = upload(checking_pdf(2026, 10, 0, ITEMS)).json()
    upload(checking_pdf(2026, 11, 0, ITEMS))
    client.delete(f"/api/statements/{first['id']}")

    assert len(client.get("/api/accounts").json()) == 1


def test_first_launch_is_empty(client):
    assert client.get("/api/statements").json() == []
    assert client.get("/api/accounts").json() == []
    assert client.get("/api/dashboard").json() == {
        "month": None, "available_months": [], "totals": None,
        "trend": [], "categories": [], "transactions": [],
    }


def test_same_file_is_rejected(upload):
    content = checking_pdf(2026, 11, 0, ITEMS)
    upload(content)

    assert upload(content).status_code == 409


def test_balances_that_do_not_add_up_need_review(upload):
    body = upload(checking_pdf(2026, 11, 0, ITEMS, closing=200_500)).json()

    assert body["status"] == "needs_review"
    assert "$5.00" in body["message"]


def test_unknown_layout_is_kept_and_can_be_retried(client, upload, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr("app.parsers.registry.GENERAL_PARSERS", ())
        statement = upload(checking_pdf(2026, 11, 0, ITEMS)).json()
    assert statement["status"] == "unsupported"

    retried = client.post(f"/api/statements/{statement['id']}/parse").json()
    assert retried["status"] == "parsed"


def test_other_documents_are_unsupported(upload):
    invoice = draw_pdf([[(15, "Invoice 11/03/2026")], [(15, "11/03 Desk repair"), (-180, "45.00")]])
    assert upload(invoice).json()["status"] == "unsupported"


def test_parser_bug_does_not_lose_the_upload(client, upload, monkeypatch):
    def broken(self, document):
        raise IndexError

    monkeypatch.setattr(GeneralBankParser, "parse", broken)
    body = upload(checking_pdf(2026, 11, 0, ITEMS)).json()

    assert body["status"] == "failed"
    assert len(client.get("/api/statements").json()) == 1


def test_damaged_and_non_pdf_files(upload):
    assert upload(b"%PDF-1.7 damaged").json()["status"] == "failed"
    assert upload(b"date,amount").status_code == 415


def test_delete_removes_transactions_and_file(client, upload, tmp_path):
    statement = upload(checking_pdf(2026, 11, 0, ITEMS)).json()

    assert client.delete(f"/api/statements/{statement['id']}").status_code == 204
    assert client.get("/api/dashboard").json()["transactions"] == []
    assert client.get("/api/accounts").json() == []
    assert list((tmp_path / "uploads").iterdir()) == []


def test_delete_all_keeps_only_the_chosen_categories(client, upload, tmp_path):
    november = checking_pdf(2026, 11, 0, ITEMS)
    upload(checking_pdf(2026, 10, 0, ITEMS))
    upload(november)
    [chosen, *_] = client.get("/api/dashboard").json()["transactions"]
    client.put(f"/api/transactions/{chosen['id']}/category", json={"category": "Pets"})

    assert client.delete("/api/statements").status_code == 204
    assert client.get("/api/statements").json() == []
    assert client.get("/api/accounts").json() == []
    assert client.get("/api/dashboard").json()["transactions"] == []
    assert client.get("/api/investments").json()["holdings"] == []
    assert list((tmp_path / "uploads").iterdir()) == []

    # The same file can be added again, and the choice still applies.
    assert upload(november).status_code == 201
    again = client.get("/api/dashboard").json()["transactions"]
    assert {t["category"] for t in again if t["description"] == chosen["description"]} == {"Pets"}


def test_requests_for_other_hosts_are_refused(client):
    assert client.get("/api/accounts", headers={"host": "evil.example"}).status_code == 400


def test_pdf_with_two_accounts(client, upload, monkeypatch):
    def two_accounts(self, document):
        [first] = original(self, document)
        return [first, replace(first, account_last4="2002")]

    original = GeneralBankParser.parse
    monkeypatch.setattr(GeneralBankParser, "parse", two_accounts)
    statement = upload(checking_pdf(2026, 11, 0, ITEMS)).json()

    accounts = client.get("/api/accounts").json()
    assert statement["account_ids"] == [account["id"] for account in accounts]
    assert [account["last4"] for account in accounts] == ["1001", "2002"]


def test_second_download_of_a_statement_is_not_counted_twice(client, upload):
    first = checking_pdf(2026, 11, 0, ITEMS)
    upload(first, "november.pdf")
    copy = upload(first + b"\n% another download", "november (1).pdf").json()

    assert copy["status"] == "needs_review"
    assert "another copy of november.pdf" in copy["message"]
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["totals"]["spending_cents"] == 100_000
    assert len(client.get("/api/accounts").json()) == 1


def test_same_period_with_other_transactions_is_not_a_copy(client, upload):
    upload(checking_pdf(2026, 11, 0, ITEMS))
    assert upload(checking_pdf(2026, 11, 0, ITEMS[:1])).json()["status"] == "parsed"
