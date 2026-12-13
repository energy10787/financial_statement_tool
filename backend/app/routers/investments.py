from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import func, select

from app.deps import SessionDep
from app.models import Holding, Performance, Trade

router = APIRouter(prefix="/api", tags=["investments"])


class AccountValue(BaseModel):
    account_id: int
    as_of: date
    value_cents: int


class BalancePoint(BaseModel):
    date: date
    balances: dict[int, int]  # cents by account, only for accounts with a statement that day
    # Uses the last known balance of accounts without a statement that day. None while the
    # balance of any account is still unknown, because adding it later would look like a gain.
    total_cents: int | None
    older_account_ids: list[int]  # the accounts whose last known balance was used


class AccountGain(BaseModel):
    account_id: int
    start: date
    end: date
    opening_cents: int
    added_cents: int
    gain_cents: int
    closing_cents: int


class GainPeriod(BaseModel):
    month: str  # YYYY-MM
    in_month: list[AccountGain]
    # Uses an account's last known figures in the same year, so check where each one ends.
    year_to_date: list[AccountGain]


class Investments(BaseModel):
    accounts: list[AccountValue]  # every account with holdings, whatever the filter
    value_cents: int
    # The gain leaves out holdings whose cost is unknown, such as cash.
    cost_cents: int
    gain_cents: int
    holdings: list[Holding]
    trades: list[Trade]
    # Every account, whatever the filter.
    history: list[BalancePoint]
    gains: list[GainPeriod]  # newest first


@router.get("/investments")
def get_investments(session: SessionDep, account_id: int | None = None) -> Investments:
    """The latest known holdings of each account, and all trades."""
    current = _current_holdings(session)
    accounts = [
        AccountValue(
            account_id=key,
            as_of=items[0].as_of,
            value_cents=sum(item.value_cents for item in items),
        )
        for key, items in sorted(current.items())
    ]
    holdings = [
        item
        for key, items in current.items()
        if account_id in (None, key)
        for item in items
    ]
    with_cost = [item for item in holdings if item.cost_cents is not None]
    trades = select(Trade).order_by(Trade.date.desc(), Trade.id.desc())
    if account_id is not None:
        trades = trades.where(Trade.account_id == account_id)
    cost_cents = sum(item.cost_cents for item in with_cost)
    return Investments(
        accounts=accounts,
        value_cents=sum(item.value_cents for item in holdings),
        cost_cents=cost_cents,
        gain_cents=sum(item.value_cents for item in with_cost) - cost_cents,
        holdings=sorted(holdings, key=lambda item: item.value_cents, reverse=True),
        trades=list(session.exec(trades)),
        history=_balance_history(session),
        gains=_gains(session),
    )


def _gains(session: SessionDep) -> list[GainPeriod]:
    monthly: dict[int, dict[str, AccountGain]] = {}
    yearly: dict[int, dict[str, AccountGain]] = {}
    for item in session.exec(select(Performance).order_by(Performance.end, Performance.statement_id)):
        gain = AccountGain(**item.model_dump(exclude={"id", "statement_id"}))
        key = f"{item.end:%Y-%m}"
        if (item.start.year, item.start.month) == (item.end.year, item.end.month):
            monthly.setdefault(item.account_id, {})[key] = gain
        if (item.start.month, item.start.day) == (1, 1) and item.start.year == item.end.year:
            yearly.setdefault(item.account_id, {})[key] = gain
    for account_id, months in monthly.items():
        for key, gain in _added_up(months).items():
            yearly.setdefault(account_id, {}).setdefault(key, gain)

    available = sorted({key for items in (monthly, yearly) for gains in items.values() for key in gains})
    return [
        GainPeriod(
            month=month,
            in_month=[gains[month] for _, gains in sorted(monthly.items()) if month in gains],
            year_to_date=[
                gains[max(keys)]
                for _, gains in sorted(yearly.items())
                if (keys := [key for key in gains if f"{month[:4]}-01" <= key <= month])
            ],
        )
        for month in reversed(available)
    ]


def _added_up(months: dict[str, AccountGain]) -> dict[str, AccountGain]:
    """Work out the year to date from monthly figures, as far as no month is missing."""
    totals: dict[str, AccountGain] = {}
    for key in sorted(months):
        year, month = key.split("-")
        item = months[key]
        if month == "01":
            totals[key] = item
        elif before := totals.get(f"{year}-{int(month) - 1:02}"):
            totals[key] = AccountGain(
                account_id=item.account_id,
                start=before.start,
                end=item.end,
                opening_cents=before.opening_cents,
                added_cents=before.added_cents + item.added_cents,
                gain_cents=before.gain_cents + item.gain_cents,
                closing_cents=item.closing_cents,
            )
    return totals


def _balance_history(session: SessionDep) -> list[BalancePoint]:
    per_statement = (
        select(Holding.as_of, Holding.account_id, func.sum(Holding.value_cents))
        .group_by(Holding.as_of, Holding.account_id, Holding.statement_id)
        .order_by(Holding.as_of, Holding.statement_id)
    )
    by_date: dict[date, dict[int, int]] = {}
    for as_of, account_id, cents in session.exec(per_statement):
        # A year-end and a monthly statement can end on the same day, so the newest wins.
        by_date.setdefault(as_of, {})[account_id] = cents

    account_ids = {account_id for balances in by_date.values() for account_id in balances}
    known: dict[int, int] = {}
    points = []
    for day, balances in by_date.items():
        known |= balances
        is_complete = known.keys() == account_ids
        points.append(
            BalancePoint(
                date=day,
                balances=balances,
                total_cents=sum(known.values()) if is_complete else None,
                older_account_ids=sorted(known.keys() - balances.keys()) if is_complete else [],
            )
        )
    return points


def _current_holdings(session: SessionDep) -> dict[int, list[Holding]]:
    """Use only each account's latest statement, because every statement lists everything."""
    newest_first = select(Holding).order_by(Holding.as_of.desc(), Holding.statement_id.desc())
    current: dict[int, list[Holding]] = {}
    for holding in session.exec(newest_first):
        items = current.setdefault(holding.account_id, [])
        if not items or items[0].statement_id == holding.statement_id:
            items.append(holding)
    return current
