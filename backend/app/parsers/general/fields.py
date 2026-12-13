"""Finds what a statement says about itself: the account, the bank and the balances."""

import re
from collections import Counter

from app.parsers.base import StatementDocument
from app.parsers.text import Amount, Line, find_amounts, leading_date

UNKNOWN_INSTITUTION = "Unknown institution"

# Only used to name the account. Statements from other institutions are read the same way.
_INSTITUTIONS = {
    "Ally": r"Ally Bank|ally\.com",
    "American Express": r"American Express|americanexpress\.com",
    "Apple Card": r"Apple Card",
    "Bank of America": r"Bank of America|bankofamerica\.com",
    "Barclays": r"Barclays",
    "Capital One": r"Capital One|capitalone\.com",
    "Charles Schwab": r"Charles Schwab|schwab\.com",
    "Chase": r"\bChase\b|\bCHASE\b|chase\.com",
    "Citi": r"Citibank|\bCiti\b|citi(?:cards)?\.com",
    "Citizens": r"Citizens Bank|citizensbank\.com",
    "Discover": r"Discover (?:Bank|Card|it)\b|discover\.com",
    "Fidelity": r"Fidelity",
    "Fifth Third": r"Fifth Third",
    "Huntington": r"Huntington (?:National )?Bank|huntington\.com",
    "KeyBank": r"KeyBank|key\.com",
    "Navy Federal": r"Navy Federal",
    "PNC": r"\bPNC\b",
    "Regions": r"Regions Bank|regions\.com",
    "SoFi": r"\bSoFi\b",
    "Synchrony": r"Synchrony",
    "TD Bank": r"TD Bank|tdbank\.com",
    "Truist": r"Truist",
    "U.S. Bank": r"U\.S\. Bank|\bUS Bank\b|usbank\.com",
    "USAA": r"\bUSAA\b",
    "Wells Fargo": r"Wells Fargo|wellsfargo\.com",
}
_NAMED_BANK = re.compile(r"\b((?:[A-Z][\w&']+ ){1,3}(?:Bank|Credit Union))\b")
_LAST4 = re.compile(
    r"(?:account|acct|card)\b[^\n\d]{0,30}?(?:ending(?: in| with)?|number|no\.|#)"
    r"[^\n\da-z*•.]{0,5}\s*((?:[\dx*•.][\dx*•. -]{0,30})?\d{4})\b",
    re.IGNORECASE,
)
_STACK_ALIGNMENT = 6  # points between the edges of two words that form one label
_FURTHEST_VALUE = 60  # points between a label and the amount printed below it


def find_institution(document: StatementDocument) -> str:
    # Transactions name other institutions, such as the card that a payment went to.
    text = "\n".join(line.text for line in document.lines if not leading_date(line.text))
    mentions = Counter(
        {name: len(re.findall(pattern, text)) for name, pattern in _INSTITUTIONS.items()}
    )
    name, count = mentions.most_common(1)[0]
    if count:
        return name
    match = _NAMED_BANK.search(text)
    return match[1] if match else UNKNOWN_INSTITUTION


def find_last4(document: StatementDocument) -> str:
    for match in _LAST4.finditer(document.text):
        digits = re.sub(r"\D", "", match[1])
        if len(digits) >= 4:
            return digits[-4:]
    return ""


def find_balances(document: StatementDocument, labels: tuple[str, ...]) -> list[Amount]:
    """Return every amount printed after or below one of the labels.

    Labels are patterns in order of preference; only the first one found is used.
    """
    lines = document.lines
    for label in labels:
        pattern = re.compile(label, re.IGNORECASE)
        found = [
            amount
            for index, line in enumerate(document.lines)
            for match in pattern.finditer(line.text)
            if (amount := _labeled_amount(document.lines, index, match))
        ]
        if found:
            return found
        found = [
            amount
            for above, below in zip(lines, lines[1:], strict=False)
            if (amount := _stacked_label_amount(lines, above, below, pattern))
        ]
        if found:
            return found
    return []


def _stacked_label_amount(
    lines: list[Line], above: Line, below: Line, pattern: re.Pattern
) -> Amount | None:
    """Find a label printed over two lines, as in the headings of a summary table."""
    if above.page != below.page or find_amounts(above) or find_amounts(below):
        return None
    for top in above.words:
        for bottom in below.words:
            aligned = min(abs(top.x0 - bottom.x0), abs(top.x1 - bottom.x1)) < _STACK_ALIGNMENT
            if aligned and pattern.fullmatch(f"{top.text} {bottom.text}"):
                x0, x1 = min(top.x0, bottom.x0), max(top.x1, bottom.x1)
                return _amount_below(lines, lines.index(below), x0, x1)
    return None


def _labeled_amount(lines: list[Line], index: int, match: re.Match) -> Amount | None:
    line = lines[index]
    same_line = [amount for amount in find_amounts(line) if amount.start >= match.end()]
    if same_line:
        return same_line[0]
    if find_amounts(line):
        return None
    return _amount_below(lines, index, *line.span(match.start(), match.end()))


def _amount_below(lines: list[Line], index: int, x0: float, x1: float) -> Amount | None:
    line = lines[index]
    for below in lines[index + 1 : index + 3]:
        amounts = find_amounts(below) if below.page == line.page else []
        if amounts:
            distance, nearest = min(
                ((min(abs(a.x0 - x0), abs(a.x1 - x1)), a) for a in amounts),
                key=lambda item: item[0],
            )
            return nearest if distance <= _FURTHEST_VALUE else None
    return None
