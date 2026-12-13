"""Finds credit card payments, on the card and in the account that paid.

A payment only settles purchases that are already counted, so it is not spending.
"""

import re
from datetime import timedelta

from sqlmodel import Session, select

from app.models import Account, AccountType, Transaction
from app.services.categorize import CARD_PAYMENT

_PAYMENT = re.compile(r"payment|pymt|pmt|autopay|epay", re.IGNORECASE)
# Banks name the card in their own way, such as "CHASE CREDIT CRD AUTOPAY". Loans from the
# same companies are not included, so names that could be either need the word credit.
_CARD = re.compile(
    r"credit c(?:ar|r)?d?\b|\bcard payment|crcard|cardmember|\bciti\b|citi card|discover"
    r"|amex|american express|barclaycard|applecard|apple card|synchrony",
    re.IGNORECASE,
)
_LONGEST_DELAY = timedelta(days=5)  # between leaving the bank and reaching the card


def label_card_payments(session: Session) -> None:
    """Label payments across all statements, since the two sides arrive in separate PDFs."""
    rows = session.exec(
        select(Transaction, Account).join(Account, Account.id == Transaction.account_id)
    ).all()
    received = [
        transaction
        for transaction, account in rows
        if account.account_type == AccountType.CREDIT_CARD
        and transaction.amount_cents > 0
        and _PAYMENT.search(transaction.description)
    ]
    sent = [
        transaction
        for transaction, account in rows
        if account.account_type != AccountType.CREDIT_CARD and transaction.amount_cents < 0
    ]
    recognized = [
        item for item in sent if _PAYMENT.search(item.description) and _CARD.search(item.description)
    ]
    for transaction in received + recognized + _matching(received, sent):
        transaction.category = CARD_PAYMENT
        session.add(transaction)


def _matching(received: list[Transaction], sent: list[Transaction]) -> list[Transaction]:
    """Find payments by amount and date, for descriptions that do not name a card."""
    unmatched = list(sent)
    matches = []
    for payment in received:
        candidates = [
            item
            for item in unmatched
            if item.amount_cents == -payment.amount_cents
            and abs(item.date - payment.date) <= _LONGEST_DELAY
        ]
        if candidates:
            closest = min(candidates, key=lambda item: abs(item.date - payment.date))
            unmatched.remove(closest)
            matches.append(closest)
    return matches
