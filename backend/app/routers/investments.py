from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import select

from app.deps import SessionDep
from app.models import Holding, Trade

router = APIRouter(prefix="/api", tags=["investments"])


class AccountValue(BaseModel):
    account_id: int
    as_of: date
    value_cents: int


class Investments(BaseModel):
    accounts: list[AccountValue]  # every account with holdings, whatever the filter
    value_cents: int
    # The gain leaves out holdings whose cost is unknown, such as cash.
    cost_cents: int
    gain_cents: int
    holdings: list[Holding]
    trades: list[Trade]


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
    )


def _current_holdings(session: SessionDep) -> dict[int, list[Holding]]:
    """Use only each account's latest statement, because every statement lists everything."""
    newest_first = select(Holding).order_by(Holding.as_of.desc(), Holding.statement_id.desc())
    current: dict[int, list[Holding]] = {}
    for holding in session.exec(newest_first):
        items = current.setdefault(holding.account_id, [])
        if not items or items[0].statement_id == holding.statement_id:
            items.append(holding)
    return current
