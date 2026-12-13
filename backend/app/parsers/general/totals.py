"""Compares the transactions with the totals a statement prints.

This shows which part of a statement was read wrong, which the balances alone cannot.
"""

import re

from app.parsers.base import PrintedTotal, StatementDocument
from app.parsers.general.rows import MONEY_IN, MONEY_OUT, Row, Vocabulary
from app.parsers.text import Line, leading_date, trailing_amounts

_TOTAL = re.compile(r"\btotals?\b", re.IGNORECASE)
# Totals of something other than the transactions of this statement.
_OTHER_TOTAL = re.compile(r"\b(?:20\d\d|year|ytd|balance|due|minimum|limit)\b", re.IGNORECASE)
_LONGEST_LABEL = 9  # words
_LONGEST_SUMMARY = 15  # lines between the opening and the closing balance


def find_totals(
    document: StatementDocument,
    vocabulary: Vocabulary,
    opening_labels: tuple[str, ...],
    closing_labels: tuple[str, ...],
    rows: list[Row],
    cents: list[int],  # the signed amount of each row
    opening: int | None,
    closing: int | None,
) -> list[PrintedTotal]:
    """Return the totals of each section, or those of the summary if there are none."""
    if sections := _section_totals(document, vocabulary, rows, cents):
        return sections
    if opening is None or closing is None:
        return []
    printed = _summary(document, vocabulary, opening_labels, closing_labels, closing - opening)
    return [
        PrintedTotal(label, printed[direction], _sum(cents, direction))
        for direction, label in ((MONEY_IN, "Money in"), (MONEY_OUT, "Money out"))
        if direction in printed
    ]


def _sum(cents: list[int], direction: int) -> int:
    return sum(abs(item) for item in cents if item * direction > 0)


def _section_totals(
    document: StatementDocument, vocabulary: Vocabulary, rows: list[Row], cents: list[int]
) -> list[PrintedTotal]:
    """Compare lines like "Total deposits 500.00" with the rows above them."""
    cents_by_line: dict[int, list[int]] = {}
    for row, amount in zip(rows, cents, strict=True):
        cents_by_line.setdefault(id(row.lines[0]), []).append(amount)

    totals = []
    above: list[int] = []  # since the previous total
    has_heading = False
    for line in document.lines:
        if id(line) in cents_by_line:
            above.extend(cents_by_line[id(line)])
            continue
        label, amount, direction = _labeled_total(line, vocabulary)
        if amount is None:
            has_heading = has_heading or direction is not None
            continue
        if direction is None or not _TOTAL.search(label) or _OTHER_TOTAL.search(line.text):
            continue
        # A total without a heading or rows above it belongs to a summary.
        if above or has_heading:
            matches = amount == 0 or any(
                amount in (abs(sum(above[start:])), sum(map(abs, above[start:])))
                for start in range(len(above))
            )
            read = amount if matches else _sum(above, direction)
            totals.append(PrintedTotal(label, amount, read))
        above = []
        has_heading = False
    return totals


def _summary(
    document: StatementDocument,
    vocabulary: Vocabulary,
    opening_labels: tuple[str, ...],
    closing_labels: tuple[str, ...],
    change: int,
) -> dict[int, int]:
    """Read the money in and out printed between the opening and the closing balance.

    Returns nothing unless they explain the change in balance, so that a summary that was
    misunderstood is not used.
    """
    opening_pattern = re.compile("|".join(opening_labels), re.IGNORECASE)
    closing_pattern = re.compile("|".join(closing_labels), re.IGNORECASE)
    lines = document.lines
    for index, line in enumerate(lines):
        if not opening_pattern.search(line.text):
            continue
        printed: dict[int, int] = {}
        for below in lines[index + 1 : index + 1 + _LONGEST_SUMMARY]:
            if closing_pattern.search(below.text):
                break
            _, amount, direction = _labeled_total(below, vocabulary)
            if amount is not None and direction is not None:
                printed[direction] = printed.get(direction, 0) + amount
        if printed and printed.get(MONEY_IN, 0) - printed.get(MONEY_OUT, 0) == change:
            return printed
    return {}


def _labeled_total(
    line: Line, vocabulary: Vocabulary
) -> tuple[str, int | None, int | None]:
    """Split a line into its label, its only amount, and the direction the label names."""
    amounts = trailing_amounts(line)
    label = line.text[: amounts[0].start if amounts else None].strip(" .:-+=")
    words = re.findall(r"[a-z]+", label.lower())
    if leading_date(line.text) or len(amounts) > 1 or len(words) > _LONGEST_LABEL:
        return label, None, None
    return label, amounts[0].cents if amounts else None, vocabulary.direction(words)
