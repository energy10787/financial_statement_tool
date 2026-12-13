"""What the general bank and credit card readers share."""

from abc import abstractmethod
from collections.abc import Callable

from app.models import AccountType
from app.parsers.base import (
    ParsedStatement,
    ParsedTransaction,
    ParseError,
    StatementDocument,
    StatementParser,
)
from app.parsers.general.fields import find_balances, find_institution, find_last4
from app.parsers.general.rows import Row, Vocabulary, find_skipped_lines, read_rows
from app.parsers.general.totals import find_totals
from app.parsers.text import Amount, find_period

# Phrases that tell the two kinds of statement apart, and how strongly they do. Card
# statements also mention checking accounts, as a way to pay.
BANK_PHRASES = {
    "withdrawals": 3, "overdraft": 2, "checking": 2, "savings": 2, "money market": 2,
    "deposits": 1, "beginning balance": 1, "ending balance": 1,
}
CARD_PHRASES = {
    "credit card statement": 3, "credit limit": 3, "credit line": 2, "minimum payment": 3,
    "available credit": 2, "payment due date": 2, "cash advance": 2,
    "annual percentage rate": 1, "previous balance": 1, "new balance": 1,
}
_LOWEST_SCORE = 2
_CLEAR_LEAD = 2

# Turns the rows and the opening balance into one signed amount per row.
Reading = Callable[[list[Row], int | None], list[int]]


class GeneralParser(StatementParser):
    vocabulary: Vocabulary
    opening_labels: tuple[str, ...]
    closing_labels: tuple[str, ...]
    # Banks print signs differently, so each reading is tried against the balances.
    # The first is the most common one, and is used if none of them adds up.
    readings: tuple[Reading, ...]
    own_phrases: dict[str, int]
    other_phrases: dict[str, int]

    @abstractmethod
    def account_type(self, document: StatementDocument) -> AccountType: ...

    @abstractmethod
    def balance_cents(self, amount: Amount) -> int: ...

    def is_plausible(self, statement: ParsedStatement) -> bool:
        """Choose between readings that both add up, which happens if no balance changed."""
        return True

    def parse(self, document: StatementDocument) -> list[ParsedStatement]:
        period = find_period(document.text)
        if period is None:
            raise ParseError("Could not find the dates this statement covers.")
        rows = read_rows(document, self.vocabulary, period[1])
        openings = [self.balance_cents(a) for a in find_balances(document, self.opening_labels)]
        closings = [self.balance_cents(a) for a in find_balances(document, self.closing_labels)]
        opening = openings[0] if openings else None
        closing = closings[0] if closings else None

        def build(reading: Reading) -> ParsedStatement:
            return ParsedStatement(
                institution=find_institution(document),
                account_type=self.account_type(document),
                account_last4=find_last4(document),
                period_start=period[0],
                period_end=period[1],
                transactions=[
                    ParsedTransaction(row.date, row.description, cents)
                    for row, cents in zip(rows, reading(rows, opening), strict=True)
                ],
                opening_balance_cents=opening,
                closing_balance_cents=closing,
            )

        candidates = [build(reading) for reading in self.readings]
        balanced = [item for item in candidates if item.balance_difference_cents == 0]
        plausible = [item for item in balanced if self.is_plausible(item)]
        statement = (plausible or balanced or candidates)[0]
        cents = [item.amount_cents for item in statement.transactions]
        statement.row_lines.extend(line for row in rows for line in row.lines)
        statement.skipped_lines.extend(find_skipped_lines(document, rows))
        statement.totals.extend(
            find_totals(
                document, self.vocabulary, self.opening_labels, self.closing_labels,
                rows, cents, opening, closing,
            )
        )
        if statement.balance_difference_cents is None and not rows:
            statement.warnings.append("No transactions were found.")
        elif statement.balance_difference_cents is None:
            statement.warnings.append(
                "The opening and closing balances were not found, so this could not be "
                "checked. Compare the transactions with the PDF."
            )
        elif statement.balance_difference_cents and len(set(openings)) > 1:
            statement.warnings.append(
                "This PDF may contain more than one account, which is not supported yet."
            )
        # Banks count refunds differently, so a total that differs is only a clue to
        # why the balances do not add up, and not a problem by itself.
        if statement.balance_difference_cents != 0:
            statement.warnings.extend(_explain(statement))
        # A card read as a bank account has every sign reversed, and still adds up.
        lead = lead_over(document, self.own_phrases, self.other_phrases)
        if lead is not None and lead < _CLEAR_LEAD:
            statement.warnings.append(
                f"It was unclear if this is a bank or a credit card statement. It was read "
                f"as {statement.account_type.replace('_', ' ')}."
            )
        if not statement.account_last4:
            statement.warnings.append("The account number was not found.")
        return [statement]


def _explain(statement: ParsedStatement) -> list[str]:
    reasons = [
        f'"{total.label}" is printed as ${total.printed_cents / 100:,.2f}, but the '
        f"transactions found for it add up to ${total.read_cents / 100:,.2f}."
        for total in statement.totals
        if total.printed_cents != total.read_cents
    ]
    if statement.totals and not reasons:
        reasons.append("The totals the statement prints do match the transactions found.")
    if count := len(statement.skipped_lines):
        reasons.append(
            "1 line looks like a transaction, but could not be read."
            if count == 1
            else f"{count} lines look like transactions, but could not be read."
        )
    return reasons


def lead_over(
    document: StatementDocument, phrases: dict[str, int], others: dict[str, int]
) -> int | None:
    """Return how much better the first phrases fit, or None if they do not fit at all."""
    text = " ".join(document.text.lower().split())
    score, other_score = (
        sum(weight for phrase, weight in group.items() if phrase in text)
        for group in (phrases, others)
    )
    return score - other_score if score >= _LOWEST_SCORE else None
