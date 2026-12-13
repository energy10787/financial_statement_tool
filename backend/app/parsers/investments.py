"""What parsers for investment accounts share.

Only money that enters, leaves or is earned by the account matters for a budget. Buying
and selling moves money within the account, so trades are kept apart from transactions.
"""

import re

from app.parsers.base import ParsedPerformance, ParsedTransaction, to_cents

_VALUE = re.compile(r"(?<!\S)(?:-|-?\$?[\d,]*\.\d{2})(?!\S)")

UNBALANCED = "The statement's summary of the account's value does not add up."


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


def read_values(text: str, count: int) -> list[int]:
    """Read the first amounts in the text. A dash is zero."""
    values = [0 if value == "-" else to_cents(value) for value in _VALUE.findall(text)[:count]]
    return values + [0] * (count - len(values))


def is_balanced(period: ParsedPerformance) -> bool:
    return (
        period.opening_cents + period.added_cents + period.gain_cents == period.closing_cents
    )
