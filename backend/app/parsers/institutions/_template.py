"""Only needed when a general reader cannot handle a statement. See fidelity.py for an example.

Copy this file, for example to my_bank_checking.py, then:

1. See the text your parser will receive, and how it is read now:
       uv run python -m app.inspect_pdf path/to/statement.pdf
2. Fill in matches() and parse() below. The general readers are no longer used for
   statements that match.
3. Restart the backend, then press Retry next to the statement in the dashboard.
"""

from app.parsers.base import ParsedStatement, StatementDocument, StatementParser


class TemplateParser(StatementParser):
    def matches(self, document: StatementDocument) -> bool:
        # Use text that appears only on this layout, such as a legal name plus a heading.
        raise NotImplementedError

    def parse(self, document: StatementDocument) -> list[ParsedStatement]:
        # Amounts: negative is money out. Many card statements print purchases as
        # positive numbers, so those need their sign flipped here.
        raise NotImplementedError
