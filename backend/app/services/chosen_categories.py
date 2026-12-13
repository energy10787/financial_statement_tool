"""Applies the categories the user chose, which always win over guessed ones."""

from sqlmodel import Session, select

from app.models import MerchantCategory, Transaction
from app.services.categorize import merchant_key


def choose_category(session: Session, transaction: Transaction, category: str) -> int:
    """Use the category for every transaction of the same merchant. Returns how many."""
    merchant = merchant_key(transaction.description)
    session.merge(MerchantCategory(merchant=merchant, category=category))
    session.flush()
    apply_chosen_categories(session)
    session.commit()
    descriptions = session.exec(select(Transaction.description))
    return sum(merchant_key(description) == merchant for description in descriptions)


def apply_chosen_categories(session: Session) -> None:
    chosen = {item.merchant: item.category for item in session.exec(select(MerchantCategory))}
    if not chosen:
        return
    for transaction in session.exec(select(Transaction)).all():
        if category := chosen.get(merchant_key(transaction.description)):
            transaction.category = category
            session.add(transaction)
