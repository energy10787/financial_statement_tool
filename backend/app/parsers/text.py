"""The text of a PDF with its positions, and how dates and amounts are printed."""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property

CHARACTER_WIDTH = 6  # only used to give plain text a layout, for tests


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    x1: float


@dataclass(frozen=True)
class Line:
    words: tuple[Word, ...]
    page: int
    top: float
    bottom: float

    @cached_property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)

    def span(self, start: int, end: int) -> tuple[float, float]:
        """Return the left and right edges of the words behind text[start:end]."""
        covered = []
        offset = 0
        for word in self.words:
            if offset < end and offset + len(word.text) > start:
                covered.append(word)
            offset += len(word.text) + 1
        return covered[0].x0, covered[-1].x1

    @classmethod
    def from_text(cls, text: str, page: int, number: int) -> "Line":
        words = tuple(
            Word(match[0], match.start() * CHARACTER_WIDTH, match.end() * CHARACTER_WIDTH)
            for match in re.finditer(r"\S+", text)
        )
        return cls(words, page, top=number * 12, bottom=number * 12 + 10)


# --- Amounts ---------------------------------------------------------------------------

_AMOUNT = re.compile(
    r"""
    (?<![\w.,/$-])
    \(?
    (?:(?P<sign>[-+])\s?)?
    \$?\s?(?P<inner_minus>-)?
    (?P<number>(?:\d{1,3}(?:,\d{3})+|\d*)\.\d{2})
    (?P<close>\))?
    (?:(?P<trailing_minus>-)(?!\S)|\s?(?P<suffix>CR|DR)\b)?
    (?![\w%/]|[.,]\d)
    """,
    re.VERBOSE | re.IGNORECASE,
)
_WIDEST_SIGN_GAP = 8  # points; a dash further away belongs to the description


@dataclass(frozen=True)
class Amount:
    cents: int  # without its sign
    mark: str | None  # how the sign was printed: "-", "+", "CR", "DR" or nothing
    start: int  # position in the line's text
    end: int
    x0: float
    x1: float


def find_amounts(line: Line) -> list[Amount]:
    amounts = []
    for match in _AMOUNT.finditer(line.text):
        start = match.start()
        mark = match["sign"]
        if mark and match.end("sign") < len(line.text) and line.text[match.end("sign")] == " ":
            gap = line.span(match.end("sign") + 1, match.end())[0] - line.span(
                match.start("sign"), match.end("sign")
            )[1]
            if gap > _WIDEST_SIGN_GAP:
                mark = None
                start = match.end("sign") + 1
        if match["inner_minus"] or match["close"] or match["trailing_minus"]:
            mark = "-"
        if match["suffix"]:
            mark = match["suffix"].upper()
        x0, x1 = line.span(start, match.end())
        cents = int(match["number"].replace(",", "").replace(".", ""))
        amounts.append(Amount(cents, mark, start, match.end(), x0, x1))
    return amounts


def trailing_amounts(line: Line) -> list[Amount]:
    """Return the amounts at the end of the line, where the amount columns are."""
    trailing: list[Amount] = []
    end = len(line.text)
    for amount in reversed(find_amounts(line)):
        if line.text[amount.end : end].strip():
            break
        trailing.insert(0, amount)
        end = amount.start
    return trailing


# --- Dates -----------------------------------------------------------------------------

_MONTHS = (
    "Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
    "|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
_MONTH_NUMBERS = {
    name: number
    for number, name in enumerate(
        "jan feb mar apr may jun jul aug sep oct nov dec".split(), start=1
    )
}
# Numeric dates are read month first, as printed by US institutions.
DATE = (
    r"(?:\d{4}-\d{2}-\d{2}(?![\w/-])"
    r"|\d{1,2}/\d{1,2}(?:/(?:\d{4}|\d{2}))?(?![\w/])"
    r"|\d{2}-\d{2}(?:-(?:\d{4}|\d{2}))?(?![\w/-])"
    rf"|(?:{_MONTHS})\.?\s\d{{1,2}}(?:,?\s20\d{{2}})?(?!\w)"
    rf"|\d{{1,2}}\s(?:{_MONTHS})\.?(?:,?\s20\d{{2}})?(?!\w))"
)
_LEADING_DATE = re.compile(DATE, re.IGNORECASE)


@dataclass(frozen=True)
class PrintedDate:
    month: int
    day: int
    year: int | None

    def resolve(self, latest: date) -> date | None:
        """Return the date, choosing a missing year so it is not after latest."""
        years = [self.year] if self.year else [latest.year, latest.year - 1]
        for year in years:
            try:
                resolved = date(year, self.month, self.day)
            except ValueError:
                continue
            if resolved <= latest:
                return resolved
        return None


def read_date(text: str) -> PrintedDate | None:
    """Interpret text that matched DATE."""
    numbers = [int(number) for number in re.findall(r"\d+", text)]
    name = re.search(r"[a-z]{3}", text.lower())
    if name:
        month, day, *year = [_MONTH_NUMBERS[name[0]], *numbers]
    elif re.match(r"\d{4}-", text):
        years, month, day = numbers
        year = [years]
    else:
        month, day, *year = numbers
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    if not year:
        return PrintedDate(month, day, None)
    return PrintedDate(month, day, year[0] if year[0] > 99 else 2000 + year[0])


def leading_date(text: str) -> tuple[PrintedDate, str] | None:
    """Split text that starts with a date into the date and the rest."""
    match = _LEADING_DATE.match(text)
    printed = read_date(match[0]) if match else None
    return (printed, text[match.end() :].lstrip(" *").rstrip()) if printed else None


# --- Statement period ------------------------------------------------------------------

_RANGE = re.compile(rf"({DATE})\s*(?:-|to|through|thru)\s*({DATE})", re.IGNORECASE)
_ANY_DATE = re.compile(rf"(?<![\w/-]){DATE}", re.IGNORECASE)
_TOP_OF_STATEMENT = 600  # characters
_CLOSING_DATE = re.compile(
    rf"(?:closing|statement|ending|end)\s+date\s*:?\s*({DATE})", re.IGNORECASE
)


def is_date_range(text: str) -> bool:
    return bool(_RANGE.fullmatch(text))


def find_period(text: str, longest: int = 100) -> tuple[date, date] | None:
    """Find the dates a statement covers, ignoring ranges of more than longest days."""
    text = " ".join(text.split())
    ranges = []
    for match in _RANGE.finditer(text):
        first, last = read_date(match[1]), read_date(match[2])
        if not (first and last and last.year):
            continue
        end = last.resolve(date.max)
        start = first.resolve(end) if end else None
        if start and timedelta(days=1) <= end - start <= timedelta(days=longest):
            ranges.append((start, end))
    if ranges:
        # Prefer a monthly range, because others can be about fees or rewards.
        monthly = (item for item in ranges if item[1] - item[0] <= timedelta(days=45))
        return next(monthly, ranges[0])
    for match in _CLOSING_DATE.finditer(text):
        last = read_date(match[1])
        end = last.resolve(date.max) if last and last.year else None
        if end:
            return end - timedelta(days=30), end
    # Otherwise use the date at the top. The latest one, because an older date would put
    # transactions printed without a year in the wrong year.
    printed = (read_date(match[0]) for match in _ANY_DATE.finditer(text[:_TOP_OF_STATEMENT]))
    dates = [item.resolve(date.max) for item in printed if item and item.year]
    end = max((item for item in dates if item), default=None)
    return (end - timedelta(days=30), end) if end else None
