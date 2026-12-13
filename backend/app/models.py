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
    account_id: int | None = Field(default=None, foreign_key="account.id", index=True)
    period_start: date | None = None
    period_end: date | None = None
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Transaction(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="statement.id", index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    date: date
    description: str
    amount_cents: int
    category: str
