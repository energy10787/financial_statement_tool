from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.deps import SessionDep
from app.models import Transaction
from app.services.categorize import CATEGORIES
from app.services.chosen_categories import choose_category

router = APIRouter(prefix="/api", tags=["categories"])


class CategoryChoice(BaseModel):
    category: str


class CategoryChange(BaseModel):
    transactions_changed: int


@router.get("/categories")
def list_categories() -> list[str]:
    return CATEGORIES


@router.put("/transactions/{transaction_id}/category")
def set_category(transaction_id: int, choice: CategoryChoice, session: SessionDep) -> CategoryChange:
    transaction = session.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(404, "Transaction not found.")
    if choice.category not in CATEGORIES:
        raise HTTPException(422, "Unknown category.")
    return CategoryChange(transactions_changed=choose_category(session, transaction, choice.category))
