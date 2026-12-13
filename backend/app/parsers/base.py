"""The contract between the app and each institution's parser."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import cached_property

from app.models import AccountType, AssetKind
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
        """Build a document, using the spacing of the text as its layout.

        A form feed character starts a new page.
        """
        return cls(
            [
                Line.from_text(line, page, number)
                for page, page_text in enumerate(text.split("\f"), start=1)
                for number, line in enumerate(page_text.split("\n"))
                if line.strip()
            ]
        )


@dataclass(frozen=True)
class ParsedTransaction:
    date: date
    description: str
    amount_cents: int  # negative is money out, positive is money in
    category: str | None = None  # only if the statement itself tells; otherwise guessed


@dataclass(frozen=True)
class ParsedHolding:
    kind: AssetKind
    name: str
    symbol: str | None
    quantity: float
    price: float
    value_cents: int
    cost_cents: int | None = None


@dataclass(frozen=True)
class ParsedTrade:
    date: date
    action: str
    name: str
    symbol: str | None
    quantity: float  # negative if shares left the account
    price: float | None
    amount_cents: int  # the cash side, so negative for a purchase


@dataclass(frozen=True)
class ParsedPerformance:
    """The statement's own summary of how the account's value changed. See Performance."""

    start: date
    end: date
    opening_cents: int
    added_cents: int
    gain_cents: int
    closing_cents: int


@dataclass(frozen=True)
class PrintedTotal:
    """A total the statement prints, and what the transactions found add up to."""

    label: str
    printed_cents: int  # totals have no sign
    read_cents: int


@dataclass(frozen=True)
class ParsedStatement:
    """What a PDF says about one account."""

    institution: str
    account_type: AccountType
    account_last4: str  # empty if the statement does not show it
    period_start: date
    period_end: date
    transactions: list[ParsedTransaction] = field(default_factory=list)
    holdings: list[ParsedHolding] = field(default_factory=list)  # at period_end
    trades: list[ParsedTrade] = field(default_factory=list)
    performance: list[ParsedPerformance] = field(default_factory=list)
    # Provide both balances when the statement prints them, so the app can verify
    # that no transaction was missed. Money owed on a credit card is negative.
    opening_balance_cents: int | None = None
    closing_balance_cents: int | None = None
    # Anything the user should check, shown next to the statement.
    warnings: list[str] = field(default_factory=list)
    # Information that needs no action.
    notes: list[str] = field(default_factory=list)
    # What helps to find out why a statement does not add up. See services/diagnosis.py.
    totals: list[PrintedTotal] = field(default_factory=list)
    row_lines: list[Line] = field(default_factory=list)  # lines read as transactions
    skipped_lines: list[Line] = field(default_factory=list)  # lines that look like one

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
    def parse(self, document: StatementDocument) -> list[ParsedStatement]:
        """Extract one statement for each account in the PDF, or raise ParseError."""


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
