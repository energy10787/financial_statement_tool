from collections import defaultdict

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import select

from app.deps import SessionDep
from app.models import Account, Transaction
from app.services.spending import counts_as_income, counts_as_spending

MONTHS_IN_TREND = 12

router = APIRouter(prefix="/api", tags=["dashboard"])


class MonthTotals(BaseModel):
    month: str  # YYYY-MM
    income_cents: int = 0
    spending_cents: int = 0


class CategoryTotal(BaseModel):
    category: str
    spending_cents: int


class Dashboard(BaseModel):
    month: str | None  # the month that totals, categories and transactions describe
    available_months: list[str]
    totals: MonthTotals | None
    trend: list[MonthTotals]
    categories: list[CategoryTotal]
    transactions: list[Transaction]


@router.get("/accounts")
def list_accounts(session: SessionDep) -> list[Account]:
    return list(session.exec(select(Account).order_by(Account.institution, Account.last4)))


@router.get("/dashboard")
def get_dashboard(
    session: SessionDep, month: str | None = None, account_id: int | None = None
) -> Dashboard:
    """Everything the dashboard shows, from one query so that the numbers always agree."""
    query = (
        select(Transaction, Account)
        .join(Account, Account.id == Transaction.account_id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
    )
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    rows = session.exec(query).all()

    by_month: dict[str, MonthTotals] = {}
    by_category: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for transaction, account in rows:
        key = f"{transaction.date:%Y-%m}"
        totals = by_month.setdefault(key, MonthTotals(month=key))
        if counts_as_income(transaction, account):
            totals.income_cents += transaction.amount_cents
        if counts_as_spending(transaction, account):
            totals.spending_cents -= transaction.amount_cents
            by_category[key][transaction.category] -= transaction.amount_cents

    available = sorted(by_month, reverse=True)
    selected = month if month in by_month else next(iter(available), None)
    categories = sorted(
        by_category.get(selected, {}).items(), key=lambda item: item[1], reverse=True
    )
    return Dashboard(
        month=selected,
        available_months=available,
        totals=by_month.get(selected),
        trend=[by_month[key] for key in sorted(by_month)[-MONTHS_IN_TREND:]],
        categories=[CategoryTotal(category=c, spending_cents=s) for c, s in categories],
        transactions=[t for t, _ in rows if f"{t.date:%Y-%m}" == selected],
    )
