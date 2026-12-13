"""Decides which transactions count toward the dashboard's totals."""

from app.models import Account, AccountType, Transaction
from app.services.categorize import TRANSFER


def counts_as_income(transaction: Transaction, account: Account) -> bool:
    return (
        transaction.amount_cents > 0
        and account.account_type != AccountType.CREDIT_CARD
        and transaction.category != TRANSFER
    )


def counts_as_spending(transaction: Transaction, account: Account) -> bool:
    # TODO(human): decide what counts as spending. This placeholder counts all money
    # out, so paying a credit card bill is counted on top of the purchases it pays for.
    # Totals are the sum of -amount_cents, so a refund you include here reduces spending.
    return transaction.amount_cents < 0
