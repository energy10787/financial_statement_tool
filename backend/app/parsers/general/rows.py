"""Finds transaction rows: a date, a description, and one or more amounts."""

import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from app.parsers.base import StatementDocument
from app.parsers.text import (
    DATE,
    Amount,
    Line,
    PrintedDate,
    leading_date,
    read_date,
    trailing_amounts,
)

MONEY_IN = 1
MONEY_OUT = -1

_BALANCE_ROW = re.compile(
    r"^(?:beginning|opening|starting|previous|prior|ending|closing|new)\s+(?:\w+\s+)?balance"
    r"|^balance (?:brought )?forward",
    re.IGNORECASE,
)
_CHECKS = re.compile(rf"(\d{{3,6}})\*?\s+({DATE})\s+\$?([\d,]+\.\d{{2}})(?!\S)", re.IGNORECASE)
_AMOUNT_FIRST = re.compile(r"[-+(]?\$?[\d,]+\.\d{2}\b")
# Wider than what the reader understands, to notice rows in an unknown format.
_LOOSE_DATE = re.compile(
    rf"(?<![\w/-])(?:{DATE}|\d{{1,2}}\.\d{{1,2}}\.\d{{2,4}}|\d{{1,2}}-[a-z]{{3}}(?:-\d{{2,4}})?)(?!\w)",
    re.IGNORECASE,
)
_LOOSE_AMOUNT = re.compile(r"\d[.,]\d{2}(?!\d)")
_NOT_A_ROW = re.compile(r"\bbalance\b(?! transfer)|\btotal\b|\bdue\b", re.IGNORECASE)
_LONGEST_ROW = 20  # words; longer lines are sentences
_HEADER_STARTS = {"date", "trans", "transaction", "post", "posting", "posted"}
_LONGEST_HEADING = 7  # words
_MAX_EXTRA_LINES = 3  # description lines after the first
_ALIGNMENT = 4  # points


@dataclass(frozen=True)
class Vocabulary:
    """The plural words that headings and columns use for each direction of money."""

    money_in: frozenset[str]
    money_out: frozenset[str]

    def direction(self, words: list[str]) -> int | None:
        is_in = any(word in self.money_in for word in words)
        is_out = any(word in self.money_out for word in words)
        return None if is_in == is_out else (MONEY_IN if is_in else MONEY_OUT)

    def mentions_any(self, words: list[str]) -> bool:
        return any(word in self.money_in | self.money_out for word in words)


@dataclass
class Row:
    date: date
    description: str
    amount: Amount
    direction: int | None  # from the column or the section heading, if they tell
    column_decides: bool  # True if the amount is in a separate money in or out column
    balance: Amount | None  # the running balance, if the row shows one
    lines: list[Line] = field(default_factory=list)  # where it is printed


@dataclass(frozen=True)
class _Column:
    label: str  # "amount", "balance", "in" or "out"
    x0: float
    x1: float


@dataclass
class _OpenRow:
    """A dated line that may continue on the lines below it."""

    date: date
    description: str
    description_x0: float
    last_line: Line
    row: Row | None  # None until an amount is found
    extra_lines: int = 0
    lines: list[Line] = field(default_factory=list)

    def add_to(self, rows: list[Row]) -> None:
        self.row.lines = self.lines  # shared, so that later lines are included
        rows.append(self.row)


def read_rows(
    document: StatementDocument, vocabulary: Vocabulary, period_end: date
) -> list[Row]:
    rows: list[Row] = []
    columns: list[_Column] = []
    section: int | None = None
    open_row: _OpenRow | None = None
    amount_first = False

    for line in document.lines:
        if open_row and _continues(open_row, line):
            _extend(open_row, line, columns, section, rows)
            continue
        open_row = None

        if checks := _read_checks(line, period_end):
            rows.extend(checks)
        elif dated := leading_date(line.text):
            printed_line = line
            if amount_first:
                line, dated = _move_amount_last(line, dated)
            open_row = _start_row(line, *dated, columns, section, period_end)
            if open_row:
                open_row.lines.append(printed_line)
                if open_row.row:
                    open_row.add_to(rows)
        elif not trailing_amounts(line):
            words = _heading_words(line.text)
            if words[:3] == ["date", "amount", "description"]:
                amount_first = True
                columns = []
            elif found := _read_columns(line, vocabulary):
                amount_first = False
                columns = found
            elif len(words) <= _LONGEST_HEADING and vocabulary.mentions_any(words):
                section = vocabulary.direction(words)
    return rows


def find_skipped_lines(document: StatementDocument, rows: list[Row]) -> list[Line]:
    """Return the lines that look like a transaction, but were not read as one."""
    used = {id(line) for row in rows for line in row.lines}
    return [
        line for line in document.lines if id(line) not in used and _looks_like_a_row(line.text)
    ]


def _looks_like_a_row(text: str) -> bool:
    without_dates = _LOOSE_DATE.sub(" ", text)
    last_words = " ".join(without_dates.split()[-2:])  # the last can be a currency or CR
    return (
        without_dates != text
        and bool(_LOOSE_AMOUNT.search(without_dates))
        # Notices mention dates and amounts in the middle of a sentence.
        and bool(_LOOSE_DATE.match(text) or _LOOSE_AMOUNT.search(last_words))
        # Tables of daily balances have only dates and amounts.
        and bool(re.search(r"[A-Za-z]{2}", without_dates))
        and not _NOT_A_ROW.search(without_dates)
        and len(text.split()) <= _LONGEST_ROW
    )


def _move_amount_last(
    line: Line, dated: tuple[PrintedDate, str]
) -> tuple[Line, tuple[PrintedDate, str]]:
    """Reorder "11/03 45.00 CITY FUEL" so that it reads like the other layouts."""
    printed, rest = dated
    if not _AMOUNT_FIRST.match(rest) or trailing_amounts(line):
        return line, dated
    date_words = len(line.words) - len(rest.split())
    amount = line.words[date_words]
    words = (*line.words[:date_words], *line.words[date_words + 1 :], amount)
    return replace(line, words=words), (printed, " ".join(rest.split()[1:] + [amount.text]))


def _heading_words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def _read_columns(line: Line, vocabulary: Vocabulary) -> list[_Column]:
    """Return the amount columns if the line is the header of a transaction table."""
    words = _heading_words(line.text)
    if not words or (words[0] not in _HEADER_STARTS and "description" not in words):
        return []
    columns = []
    for word in line.words:
        for part in _heading_words(word.text):
            if part == "description":
                columns = []  # the amounts come after it
            elif part == "transaction":
                continue
            elif part in ("amount", "balance"):
                columns.append(_Column(part, word.x0, word.x1))
            elif direction := vocabulary.direction([part, part + "s"]):
                label = "in" if direction == MONEY_IN else "out"
                columns.append(_Column(label, word.x0, word.x1))
    return columns


def _start_row(
    line: Line,
    printed: PrintedDate,
    rest: str,
    columns: list[_Column],
    section: int | None,
    period_end: date,
) -> _OpenRow | None:
    # Purchases can be posted just after the period they are listed in.
    row_date = printed.resolve(period_end + timedelta(days=7))
    if row_date is None:
        return None
    if posted := leading_date(rest):  # a second date is the posting date
        rest = posted[1]
    start = len(line.text) - len(rest)
    amounts = trailing_amounts(line)
    description = line.text[start : amounts[0].start if amounts else None]
    description = _clean(description)
    if re.fullmatch(r"\d{3,6}\*?", description) and section == MONEY_OUT:
        description = f"Check {description.rstrip('*')}"
    # Daily balance tables are dates followed directly by amounts.
    if _AMOUNT_FIRST.match(description) or not re.search(r"[A-Za-z]", description):
        return None
    if _BALANCE_ROW.match(description):
        return None
    open_row = _OpenRow(row_date, description, line.span(start, start + 1)[0], line, None)
    if amounts:
        open_row.row = _make_row(open_row, amounts, columns, section)
        if open_row.row is None:
            return None
    return open_row


def _continues(open_row: _OpenRow, line: Line) -> bool:
    previous = open_row.last_line
    height = previous.bottom - previous.top
    return (
        line.page == previous.page
        and line.top - previous.bottom < height
        and abs(line.words[0].x0 - open_row.description_x0) < _ALIGNMENT
        and open_row.extra_lines < _MAX_EXTRA_LINES
        and not (open_row.row and trailing_amounts(line))
    )


def _extend(
    open_row: _OpenRow,
    line: Line,
    columns: list[_Column],
    section: int | None,
    rows: list[Row],
) -> None:
    amounts = trailing_amounts(line)
    extra = _clean(line.text[: amounts[0].start if amounts else None])
    open_row.description = f"{open_row.description} {extra}".strip()
    open_row.extra_lines += 1
    open_row.last_line = line
    open_row.lines.append(line)
    if open_row.row:
        open_row.row.description = open_row.description
    elif amounts:
        open_row.row = _make_row(open_row, amounts, columns, section)
        if open_row.row:
            open_row.add_to(rows)


def _make_row(
    open_row: _OpenRow, amounts: list[Amount], columns: list[_Column], section: int | None
) -> Row | None:
    if columns:
        placed = [(_nearest(columns, amount).label, amount) for amount in amounts]
    elif len(amounts) == 1:
        placed = [("amount", amounts[0])]
    else:  # without a header, the last of several amounts is the running balance
        placed = [("amount", amounts[-2]), ("balance", amounts[-1])]
    balance = next((amount for label, amount in placed if label == "balance"), None)
    moved = [(label, amount) for label, amount in placed if label != "balance"]
    if not moved:
        return None
    # Some tables print 0.00 in the column that does not apply.
    label, amount = next((item for item in moved if item[1].cents), moved[0])
    return Row(
        date=open_row.date,
        description=open_row.description,
        amount=amount,
        direction={"in": MONEY_IN, "out": MONEY_OUT}.get(label, section),
        column_decides=label in ("in", "out"),
        balance=balance,
    )


def _nearest(columns: list[_Column], amount: Amount) -> _Column:
    # Headers are aligned with either edge of their column.
    return min(
        columns,
        key=lambda column: min(abs(column.x1 - amount.x1), abs(column.x0 - amount.x0)),
    )


def _read_checks(line: Line, period_end: date) -> list[Row]:
    """Read "1024 11/03 150.00", which lists of paid checks repeat across the line."""
    if _CHECKS.sub("", line.text).strip():
        return []
    rows = []
    for number, printed, amount_text in _CHECKS.findall(line.text):
        printed_date = read_date(printed)
        check_date = printed_date and printed_date.resolve(period_end + timedelta(days=7))
        if check_date:
            cents = int(amount_text.replace(",", "").replace(".", ""))
            amount = Amount(cents, None, 0, 0, 0, 0)
            rows.append(Row(check_date, f"Check {number}", amount, MONEY_OUT, True, None, [line]))
    return rows


def _clean(description: str) -> str:
    return re.sub(r"[\s.]*(?:\.{3,}|\s-)?\s*$", "", description).strip()
