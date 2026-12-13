"""The contract between the app and each institution's parser."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import cached_property

from app.models import AccountType
from app.parsers.text import Line


class ParseError(Exception):
    """A statement could not be read. The message is shown to the user."""


@dataclass(frozen=True)
class StatementDocument:
    """The text of a PDF as lines of words, with their positions on the page.

    Parsers receive this instead of the PDF, so they can be tested with plain text.
    """

    lines: list[Line]

    @cached_property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @classmethod
    def from_text(cls, text: str) -> "StatementDocument":
        """Build a one-page document, using the spacing of the text as its layout."""
        return cls(
            [
                Line.from_text(line, page=1, number=number)
                for number, line in enumerate(text.splitlines())
                if line.strip()
            ]
        )


@dataclass(frozen=True)
class ParsedTransaction:
    date: date
    description: str
    amount_cents: int  # negative is money out, positive is money in


@dataclass(frozen=True)
class ParsedStatement:
    institution: str
    account_type: AccountType
    account_last4: str  # empty if the statement does not show it
    period_start: date
    period_end: date
    transactions: list[ParsedTransaction] = field(default_factory=list)
    # Provide both balances when the statement prints them, so the app can verify
    # that no transaction was missed. Money owed on a credit card is negative.
    opening_balance_cents: int | None = None
    closing_balance_cents: int | None = None
    # Anything the user should check, shown next to the statement.
    warnings: list[str] = field(default_factory=list)

    @property
    def balance_difference_cents(self) -> int | None:
        """How far the transactions are from explaining the change in balance."""
        if self.opening_balance_cents is None or self.closing_balance_cents is None:
            return None
        change = self.closing_balance_cents - self.opening_balance_cents
        return change - sum(item.amount_cents for item in self.transactions)


class StatementParser(ABC):
    @abstractmethod
    def matches(self, document: StatementDocument) -> bool:
        """Return True only if this parser handles the document."""

    @abstractmethod
    def parse(self, document: StatementDocument) -> ParsedStatement:
        """Extract the statement, or raise ParseError."""


def to_cents(text: str) -> int:
    """Convert a printed amount to cents: "$1,234.56", "-12.00", "(12.00)", "12.00-"."""
    cleaned = text.strip().replace("$", "").replace(",", "").replace(" ", "")
    negative = (
        cleaned.startswith(("-", "("))
        or cleaned.endswith("-")
    )
    try:
        cents = Decimal(cleaned.strip("-()")) * 100
    except InvalidOperation:
        raise ParseError(f"Could not read the amount {text!r}") from None
    if cents != cents.to_integral_value():
        raise ParseError(f"The amount {text!r} has fractions of a cent")
    return -int(cents) if negative else int(cents)
