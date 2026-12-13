"""Reads checking and savings statements from any institution."""

from app.models import AccountType
from app.parsers.base import StatementDocument
from app.parsers.general.common import BANK_PHRASES, CARD_PHRASES, GeneralParser, lead_over
from app.parsers.general.rows import MONEY_IN, MONEY_OUT, Row, Vocabulary
from app.parsers.text import Amount


def _cents(amount: Amount) -> int:
    return -amount.cents if amount.mark in ("-", "DR") else amount.cents


def _as_printed(rows: list[Row], opening: int | None) -> list[int]:
    """Use the column, then the printed sign, then the section heading."""
    signed = []
    for row in rows:
        if row.column_decides:
            direction = row.direction
        elif row.amount.mark in ("-", "DR"):
            direction = MONEY_OUT
        elif row.amount.mark in ("+", "CR"):
            direction = MONEY_IN
        else:
            direction = row.direction or MONEY_IN
        signed.append(direction * row.amount.cents)
    return signed


def _without_headings(rows: list[Row], opening: int | None) -> list[int]:
    """Ignore the headings, in case one was misread as covering these rows."""
    return [
        row.direction * row.amount.cents if row.column_decides else _cents(row.amount)
        for row in rows
    ]


def _from_running_balance(rows: list[Row], opening: int | None) -> list[int]:
    """Use whether the running balance went up or down, where a row shows that."""
    signed = _as_printed(rows, opening)
    previous = opening
    for index, row in enumerate(rows):
        if row.balance is None:
            previous = None  # the next balance covers more than one row
            continue
        balance = _cents(row.balance)
        if previous is not None and abs(balance - previous) == row.amount.cents:
            signed[index] = balance - previous
        previous = balance
    return signed


class GeneralBankParser(GeneralParser):
    vocabulary = Vocabulary(
        money_in=frozenset({"deposits", "credits", "additions", "interest"}),
        money_out=frozenset(
            {"withdrawals", "debits", "checks", "subtractions", "fees", "payments",
             "purchases", "charges"}
        ),
    )
    opening_labels = (
        r"(?:beginning|opening|starting) balance", r"(?:previous|prior) balance",
        r"balance (?:brought )?forward",
    )
    closing_labels = (r"(?:ending|closing) balance", r"(?:new|current) balance")
    own_phrases = BANK_PHRASES
    other_phrases = CARD_PHRASES
    readings = (_as_printed, _from_running_balance, _without_headings)

    def matches(self, document: StatementDocument) -> bool:
        lead = lead_over(document, self.own_phrases, self.other_phrases)
        return lead is not None and lead >= 0

    def account_type(self, document: StatementDocument) -> AccountType:
        text = document.text.lower()
        if text.count("savings") > text.count("checking"):
            return AccountType.SAVINGS
        return AccountType.CHECKING

    def balance_cents(self, amount: Amount) -> int:
        return _cents(amount)
