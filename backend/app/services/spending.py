"""Decides which transactions count toward the dashboard's totals."""

from app.models import Account, AccountType, Transaction
from app.services.categorize import CARD_PAYMENT, TRANSFER


def counts_as_income(transaction: Transaction, account: Account) -> bool:
    return (
        transaction.amount_cents > 0
        and account.account_type != AccountType.CREDIT_CARD
        and transaction.category != TRANSFER
    )


def counts_as_spending(transaction: Transaction, account: Account) -> bool:
    return transaction.amount_cents < 0 and transaction.category not in (CARD_PAYMENT, TRANSFER)
