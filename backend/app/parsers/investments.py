"""What parsers for investment accounts share.

Only money that enters, leaves or is earned by the account matters for a budget. Buying
and selling moves money within the account, so trades are kept apart from transactions.
"""

from app.parsers.base import ParsedTransaction


def without_reinvested(
    income: list[ParsedTransaction], reinvested_cents: list[int]
) -> list[ParsedTransaction]:
    """Leave out income that bought more shares at once, so never was money to spend."""
    remaining = list(income)
    for cents in reinvested_cents:
        match = next((item for item in remaining if item.amount_cents == abs(cents)), None)
        if match:
            remaining.remove(match)
    return remaining


def to_number(text: str) -> float | None:
    """Read a quantity or a price, or None for a dash."""
    cleaned = text.replace("$", "").replace(",", "")
    return None if cleaned == "-" else float(cleaned)
