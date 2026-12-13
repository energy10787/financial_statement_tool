"""Reads credit card statements from any institution."""

from app.models import AccountType
from app.parsers.base import ParsedStatement, StatementDocument
from app.parsers.general.common import BANK_PHRASES, CARD_PHRASES, GeneralParser, lead_over
from app.parsers.general.rows import MONEY_IN, MONEY_OUT, Row, Vocabulary
from app.parsers.text import Amount


def _purchases_positive(rows: list[Row], opening: int | None) -> list[int]:
    """Most cards print what you owe, so a minus sign is a payment or a refund."""
    signed = []
    for row in rows:
        if row.column_decides:
            direction = row.direction
        elif row.amount.mark in ("-", "CR"):
            direction = MONEY_IN
        elif row.amount.mark == "DR":
            direction = MONEY_OUT
        else:
            direction = row.direction or MONEY_OUT
        signed.append(direction * row.amount.cents)
    return signed


def _without_headings(rows: list[Row], opening: int | None) -> list[int]:
    """Ignore the headings, in case one was misread as covering these rows."""
    return [
        (MONEY_IN if row.amount.mark in ("-", "CR") else MONEY_OUT) * row.amount.cents
        for row in rows
    ]


def _purchases_negative(rows: list[Row], opening: int | None) -> list[int]:
    """Some cards print purchases with a minus sign, like a bank account."""
    return [
        (MONEY_OUT if row.amount.mark in ("-", "DR") else MONEY_IN) * row.amount.cents
        for row in rows
    ]


class GeneralCreditCardParser(GeneralParser):
    vocabulary = Vocabulary(
        money_in=frozenset({"payments", "credits", "refunds", "returns"}),
        money_out=frozenset(
            {"purchases", "charges", "debits", "fees", "interest", "advances", "transactions"}
        ),
    )
    opening_labels = (
        r"(?:previous|prior|last)(?: statement| account| total)? balance",
        r"(?:opening|beginning) balance",
    )
    closing_labels = (
        r"new(?: statement| account| total)? balance", r"(?:closing|ending) balance",
        r"(?<!previous )(?<!last )(?<!prior )statement balance",
    )
    own_phrases = CARD_PHRASES
    other_phrases = BANK_PHRASES
    readings = (_purchases_positive, _purchases_negative, _without_headings)

    def matches(self, document: StatementDocument) -> bool:
        lead = lead_over(document, self.own_phrases, self.other_phrases)
        return lead is not None and lead > 0

    def is_plausible(self, statement: ParsedStatement) -> bool:
        return all(
            item.amount_cents >= 0
            for item in statement.transactions
            if "payment" in item.description.lower()
        )

    def account_type(self, document: StatementDocument) -> AccountType:
        return AccountType.CREDIT_CARD

    def balance_cents(self, amount: Amount) -> int:
        # Money owed is printed as a positive number, and stored as negative.
        return amount.cents if amount.mark in ("-", "CR") else -amount.cents
