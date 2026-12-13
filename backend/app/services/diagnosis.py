"""Explains how a statement was read, and writes a report that can be shared.

The report shows where everything is printed, without saying what: it replaces digits with
9, and the letters of every word that is not common on statements with x.
"""

import re
from dataclasses import dataclass, field

from app.parsers.base import ParsedStatement, ParseError, PrintedTotal, StatementDocument
from app.parsers.registry import find_parser
from app.parsers.text import Line
from app.services.pdf import read_document

# Words that stay readable. Leave out any that are likely in a name, a place or a
# merchant, such as "bill", "grant" and "chase".
_KNOWN_WORDS = frozenset(
    """
    account activity additions adjustments advances amount annual apr as atm available
    balance beginning by cash charged charges check checking checks closing continued cr
    credit credits daily date debit debits deposit deposits description dr due electronic
    ended ending fee fees for forward from in including interest last limit minimum money
    new number of on opening other out overview paid payment payments percentage period
    post posted posting previous prior purchase purchases rate reference refunds returns
    savings since starting statement subtractions summary the this through thru to total
    totals trans transaction transactions transfer transfers withdrawal withdrawals year
    """.split()
)
_MONTHS = frozenset(
    """
    jan january feb february mar march apr april may jun june jul july aug august sep sept
    september oct october nov november dec december
    """.split()
)
_WORD = re.compile(r"[^\W\d_]+")
_DIGIT = re.compile(r"\d")


@dataclass(frozen=True)
class SkippedLine:
    page: int
    text: str


@dataclass(frozen=True)
class Diagnosis:
    skipped_lines: list[SkippedLine] = field(default_factory=list)
    totals: list[PrintedTotal] = field(default_factory=list)
    opening_balance_cents: int | None = None
    closing_balance_cents: int | None = None
    transaction_count: int = 0
    report: str | None = None  # None if the PDF has no text to show


def diagnose(content: bytes) -> Diagnosis:
    """Read the PDF again and explain the result, without storing anything."""
    try:
        document = read_document(content)
    except ParseError:
        return Diagnosis()
    parser = None
    statements: list[ParsedStatement] = []
    failure = None
    try:
        parser = find_parser(document)
        statements = parser.parse(document) if parser else []
    except Exception as error:  # a report is most useful when a parser fails
        # Other messages can quote the statement.
        failure = type(error).__name__
    first = statements[0] if len(statements) == 1 else None
    return Diagnosis(
        skipped_lines=[
            SkippedLine(line.page, line.text) for item in statements for line in item.skipped_lines
        ],
        totals=[total for item in statements for total in item.totals],
        opening_balance_cents=first.opening_balance_cents if first else None,
        closing_balance_cents=first.closing_balance_cents if first else None,
        transaction_count=sum(len(item.transactions) for item in statements),
        report=_write_report(document, type(parser).__name__ if parser else None, statements, failure),
    )


def mask(text: str) -> str:
    """Hide everything but common statement words and punctuation."""
    tokens = text.split(" ")
    return " ".join(
        _mask_token(token, has_number_beside=_has_number_beside(tokens, index))
        for index, token in enumerate(tokens)
    )


def _has_number_beside(tokens: list[str], index: int) -> bool:
    """Tell the month in "May 14" from the name in "May Smith"."""
    beside = tokens[max(index - 1, 0) : index] + tokens[index + 1 : index + 2]
    return any(re.fullmatch(r"\d{1,2},?|\d{4}", token) for token in beside)


def _mask_token(token: str, has_number_beside: bool) -> str:
    def mask_word(match: re.Match) -> str:
        word = match[0].lower()
        if word in _KNOWN_WORDS or (word in _MONTHS and has_number_beside):
            return match[0]
        return "".join("X" if letter.isupper() else "x" for letter in match[0])

    return _DIGIT.sub("9", _WORD.sub(mask_word, token))


def _write_report(
    document: StatementDocument,
    parser: str | None,
    statements: list[ParsedStatement],
    failure: str | None,
) -> str:
    lines = [
        "Statement layout report",
        "Digits are replaced with 9, and letters with x except in common statement words.",
        "",
        f"Reader: {parser or 'none matched'}",
    ]
    if failure:
        lines.append(f"Stopped by: {failure}")
    for item in statements:
        difference = item.balance_difference_cents
        wrong_totals = sum(total.printed_cents != total.read_cents for total in item.totals)
        lines += [
            f"Read as: {item.account_type}",
            f"Account number found: {_yes_or_no(item.account_last4)}",
            f"Opening balance found: {_yes_or_no(item.opening_balance_cents is not None)}",
            f"Closing balance found: {_yes_or_no(item.closing_balance_cents is not None)}",
            f"Adds up: {'unknown' if difference is None else _yes_or_no(difference == 0)}",
            f"Transactions found: {len(item.transactions)}",
            f"Printed totals compared: {len(item.totals)}, different: {wrong_totals}",
            f"Lines skipped: {len(item.skipped_lines)}",
        ]
    read = {id(line) for item in statements for line in item.row_lines}
    skipped = {id(line) for item in statements for line in item.skipped_lines}
    lines += [
        "",
        "Each line starts with its distance from the top of the page. The number before a",
        "word is its distance from the left. + was read as a transaction, ! was skipped.",
    ]
    page = None
    for line in document.lines:
        if line.page != page:
            page = line.page
            lines += ["", f"Page {page}"]
        marker = "+" if id(line) in read else "!" if id(line) in skipped else " "
        lines.append(f"{marker} {line.top:4.0f}  {_layout(line)}")
    return "\n".join(lines) + "\n"


def _layout(line: Line) -> str:
    # Masked as a whole line, because months depend on the words beside them.
    masked = mask(line.text).split(" ")
    return "  ".join(
        f"{word.x0:.0f}:{text}" for word, text in zip(line.words, masked, strict=True)
    )


def _yes_or_no(value: object) -> str:
    return "yes" if value else "no"
