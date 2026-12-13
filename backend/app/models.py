"""Database tables.

Money is stored as integer cents, so sums are exact. The sign always describes
the account holder's position: negative is money out (a purchase, a fee) and
positive is money in (a paycheck, a refund, a payment received by a card).
"""

from datetime import date, datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel, UniqueConstraint


class AccountType(StrEnum):
    CHECKING = "checking"
    SAVINGS = "savings"
    CREDIT_CARD = "credit_card"
    INVESTMENT = "investment"


class StatementStatus(StrEnum):
    PARSED = "parsed"
    NEEDS_REVIEW = "needs_review"  # parsed, but the balances do not add up
    UNSUPPORTED = "unsupported"  # no parser recognizes this layout yet
    FAILED = "failed"  # unreadable PDF, or a parser raised an error


class Account(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("institution", "account_type", "last4"),)

    id: int | None = Field(default=None, primary_key=True)
    institution: str
    account_type: AccountType
    last4: str


class Statement(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    filename: str
    sha256: str = Field(unique=True, index=True)
    status: StatementStatus
    message: str | None = None
    # The first account, if the PDF covers several. Its transactions name their own.
    account_id: int | None = Field(default=None, foreign_key="account.id", index=True)
    period_start: date | None = None
    period_end: date | None = None
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MerchantCategory(SQLModel, table=True):
    """A category the user chose, for all past and future transactions of a merchant."""

    merchant: str = Field(primary_key=True)  # see categorize.merchant_key
    category: str


class Setting(SQLModel, table=True):
    """A preference of the user, such as the theme."""

    name: str = Field(primary_key=True)
    value: str


class AssetKind(StrEnum):
    CASH = "cash"
    FUND = "fund"
    ETF = "etf"
    STOCK = "stock"
    OTHER = "other"


class Holding(SQLModel, table=True):
    """What an account held at the end of a statement's period."""

    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="statement.id", index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    as_of: date
    kind: AssetKind
    name: str
    symbol: str | None = None
    # Quantities and prices are only displayed. Sums use the cents printed beside them.
    quantity: float
    price: float
    value_cents: int
    cost_cents: int | None = None  # None if the statement does not know it


class Trade(SQLModel, table=True):
    """Shares that were bought, sold or received. These are not spending or income."""

    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="statement.id", index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    date: date
    action: str  # "Buy", "Sell", "Reinvest", or as the statement names it
    name: str
    symbol: str | None = None
    quantity: float  # negative if shares left the account
    price: float | None = None
    amount_cents: int  # the cash side, so negative for a purchase


class Performance(SQLModel, table=True):
    """How an account's value changed over a month, or since the start of the year.

    The closing value is the opening value plus what was added and gained.
    """

    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="statement.id", index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    start: date
    end: date
    opening_cents: int
    added_cents: int  # deposits minus withdrawals, so not a gain
    gain_cents: int  # change in prices, plus dividends and interest, minus fees on trades
    closing_cents: int


class StatementRead(SQLModel):
    """A statement as the API returns it, with every account it covers."""

    id: int
    filename: str
    status: StatementStatus
    message: str | None
    account_ids: list[int]
    period_start: date | None
    period_end: date | None
    uploaded_at: datetime


class Transaction(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="statement.id", index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    date: date
    description: str
    amount_cents: int
    category: str
