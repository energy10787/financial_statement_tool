"""Print the text of a PDF and how it is read: uv run python -m app.inspect_pdf file.pdf"""

import sys
from pathlib import Path

from app.parsers.base import ParsedStatement, ParseError
from app.parsers.registry import find_parser
from app.services.pdf import read_document


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        document = read_document(Path(sys.argv[1]).read_bytes())
        print(document.text)
        parser = find_parser(document)
        print(f"\nParser: {type(parser).__name__ if parser else 'none'}")
        if parser is None:
            return
        statements = parser.parse(document)
    except (ParseError, OSError) as error:
        sys.exit(str(error))
    for statement in statements:
        print_statement(statement)


def print_statement(statement: ParsedStatement) -> None:
    print(f"\nAccount: {statement.institution} {statement.account_type} {statement.account_last4}")
    print(f"Period: {statement.period_start} to {statement.period_end}")
    for item in statement.transactions:
        print(f"{item.date}  {item.amount_cents / 100:>12,.2f}  {item.description}")
    for item in statement.holdings:
        print(f"Holding {item.quantity:>12,.3f}  {item.value_cents / 100:>12,.2f}  {item.name}")
    for item in statement.trades:
        print(f"{item.date}  {item.amount_cents / 100:>12,.2f}  {item.action} {item.name}")
    for item in statement.performance:
        print(f"Gain {item.start} to {item.end}: {item.gain_cents / 100:,.2f}")
    print(f"Difference from the balances, in cents: {statement.balance_difference_cents}")
    for message in statement.warnings + statement.notes:
        print(message)


if __name__ == "__main__":
    main()
